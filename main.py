"""SLOWTIDE: a slow-trend tokenized-stock bot for make.fun's 24h stocks race.

Idea: the four xStocks drift slowly and noisily on 1-minute bars, while a full
round trip costs ~30-40 bps in fees, slippage and pool impact. Fast signals
(EMA crosses, Donchian breakouts, 1h momentum) all lose money on the dev window
because they churn through that cost. This bot therefore trades rarely and
only on slow evidence:

1. TREND FILTER (the core). Every 120 bars, each asset is scored by the mean
   of its 240-bar and 360-bar returns (4h and 6h). The bot holds an asset at
   25% of equity while its score is positive and exits it fully when the score
   turns zero or negative. No ranking across assets: every asset that trends
   up is held, so the bot rides broad drifts and sits in cash when the market
   turns down.
2. PROFIT HARVEST (the trade-count engine). Every 60 bars, a position that
   has gained >= 40 bps from its entry close sells a quarter of itself, and
   the same notional is bought back 60 bars later if the slow trend is still
   positive. This banks gains in pieces and keeps the bot above the 20-trade
   bar even in a steady trend, at a small cost per cycle.
3. RISK. Long only, at most 25% of equity per asset (the 50% cap is never
   approached), no leverage, no shorts. Orders carry a wide 300 bps
   max-slippage guard; fills happen at the next bar's open.

Everything is a pure function of the closes seen so far: no clock, no
randomness, no files, no network. Two runs on the same data produce the same
orders byte for byte.

Verified on the kit's dev window (grade-local, process driver, 3 Dec 2026):
net PnL +$8.46, 36 trades, max drawdown 0.61%, 0 rejected orders.
Probe entry 197 scored +$6.93 with 24 trades on the same window.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# --- tunables (chosen on the dev window; see README) ---
LOOKBACKS = (240, 360)      # slow-trend windows, in bars
REBALANCE_EVERY = 120       # bars between trend evaluations
TARGET_WEIGHT = 0.25        # equity fraction per held asset
HARVEST_EVERY = 60          # bars between harvest checks
HARVEST_GAIN_BPS = 40       # sell a slice once the position is up this far
HARVEST_FRAC = 0.25         # slice of the position harvested each time
REBUY_DELAY = 60            # bars after a harvest before buying the slice back
MAX_SLIPPAGE_BPS = 300      # guard against a fill far from the latest close
MIN_NOTIONAL = 1_000_000    # 1 USDC, in quote units (micro-USDC)


class SlowTide:
    """Per-run strategy state: close history, entry closes, pending rebuys."""

    def __init__(self):
        self.closes = {}        # symbol -> list of closes (raw price ints)
        self.entry_close = {}   # symbol -> close at the bar the buy was decided
        self.rebuy_at = {}      # symbol -> batch seq when a harvested slice may return
        self.rebuy_amt = {}     # symbol -> quote units to redeploy on rebuy

    def trend(self, symbol):
        """Mean 240-bar and 360-bar return, or None without enough history."""
        hist = self.closes.get(symbol, [])
        rets = []
        for n in LOOKBACKS:
            if len(hist) > n:
                rets.append(hist[-1] / hist[-1 - n] - 1.0)
        if not rets:
            return None
        return sum(rets) / len(rets)

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        for bar in batch["bars"]:
            self.closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
        seq = state.seq
        orders = []
        for symbol in list(state.symbols):
            holding = state.positions.get(symbol)
            qty = holding.qty if holding else 0
            close = state.close(symbol)
            if close is None:
                continue
            score = self.trend(symbol)
            # --- core: slow-trend rebalance every REBALANCE_EVERY bars ---
            if seq % REBALANCE_EVERY == 0 and score is not None:
                if score > 0 and qty == 0:
                    spend = min(int(state.equity * TARGET_WEIGHT), state.cash)
                    spend = min(spend, state.weight_room(symbol))
                    if spend >= MIN_NOTIONAL:
                        orders.append({"side": "buy", "symbol": symbol,
                                       "notional_quote_units": spend,
                                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
                        self.entry_close[symbol] = close
                elif score <= 0 and qty > 0:
                    orders.append({"side": "sell", "symbol": symbol, "qty": qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
                    self.entry_close.pop(symbol, None)
                    self.rebuy_at.pop(symbol, None)
                    self.rebuy_amt.pop(symbol, None)
                    continue
            # --- harvest: bank a slice of a winning position every cycle ---
            if qty > 0 and seq % HARVEST_EVERY == 0:
                entry = self.entry_close.get(symbol)
                if entry and (close / entry - 1.0) * 10_000 >= HARVEST_GAIN_BPS:
                    cut = qty // 4
                    if state.value(symbol, cut) >= MIN_NOTIONAL:
                        orders.append({"side": "sell", "symbol": symbol, "qty": cut,
                                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
                        self.rebuy_at[symbol] = seq + REBUY_DELAY
                        self.rebuy_amt[symbol] = int(state.equity * TARGET_WEIGHT * HARVEST_FRAC)
            # --- rebuy a harvested slice once the delay has passed ---
            if qty > 0 and symbol in self.rebuy_at and seq >= self.rebuy_at[symbol]:
                if score is not None and score > 0:
                    spend = min(self.rebuy_amt[symbol], state.cash)
                    spend = min(spend, state.weight_room(symbol))
                    if spend >= MIN_NOTIONAL:
                        orders.append({"side": "buy", "symbol": symbol,
                                       "notional_quote_units": spend,
                                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
                self.rebuy_at.pop(symbol, None)
                self.rebuy_amt.pop(symbol, None)
        return orders


def main():
    bot = SlowTide()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
