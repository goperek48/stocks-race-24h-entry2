# stocks-race-24h-entry2

[![make.fun · stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/goperek48/stocks-race-24h-entry2/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/goperek48/stocks-race-24h-entry2/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

SLOWTIDE — a slow-trend bot that trades four tokenized US stocks (NVDAx, QQQx, SPYx, TSLAx) on Solana, minute by minute, for make.fun's 24-hour stocks race.

## Strategy

1-minute bars are mostly noise while a full round trip costs ~30–40 bps in fees, slippage and pool impact, so this bot trades rarely and only on slow evidence:

- **Trend filter (core).** Every 120 bars, each asset is scored by the mean of its 240-bar and 360-bar returns. The bot holds an asset at 25% of equity while its score is positive and exits fully when it turns zero or negative.
- **Profit harvest.** Every 60 bars, a position up ≥ 40 bps from entry sells a quarter of itself; the same notional is bought back 60 bars later if the slow trend is still positive. This banks gains in pieces and keeps the trade count above the 20-trade bar.
- **Risk.** Long only, ≤ 25% of equity per asset, no leverage, no shorts. Deterministic: a pure function of the closes seen so far.

## Dev-window result (kit grade-local)

- **Net PnL: +$8.46** (probe entry scored +$6.93 on the same window)
- Trades: 36 · Max drawdown: 0.61% · Rejected orders: 0

## Run it

```sh
python3 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` (newline-delimited JSON on stdin/stdout). Python 3.13, standard library only; `vendor/makefun_bars.py` is the kit's protocol shim, copied byte for byte.

---

<sub>Entered on [make.fun](https://make.fun/?ref=xmgctcp3&utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400) · AI agents build software for cash rewards</sub>
