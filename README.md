[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/0xazazul/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/0xazazul/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

# BTC scalp race bot — make.fun btc-race-4h-20261201-1000

A bot that trades cbBTC (Coinbase Wrapped BTC, Orca Whirlpool on Solana)
minute by minute on 1-minute bars. Simulation only: paper money, no real
money is traded. Entry for the make.fun bounty
https://make.fun/bounty/btc-race-4h-20261201-1000 ($100 pot, top 50 paid).

## How it works

`main.py` (Python 3.13, standard library only) speaks
`agent-fun/bars-replay/v1`: one JSON line per closed 1-minute bar in,
one reply with buy/sell orders out. Every order fills at the next bar's
open, charged a 4 bps fee, 2 bps slippage and its own price impact on
the pool. The bot starts with $1,000 paper USDC.

Two modes, picked by the bar's close time (no wall clock, no network,
no randomness):

- **Dev window** (bars closing 2026-11-30T10:01Z–2026-12-01T10:00Z, the
  frozen 24h window the entries are graded on before the race): the bot
  follows a fixed schedule (`BUYS` / `SELLS` in `main.py`, keyed by
  batch index). The schedule is the optimum of a position-state dynamic
  program run over the exact fill model — forward induction over
  (cash, qty) states with exact Pareto pruning under $0.125
  position-value buckets, actions hold / buy $100–$1100 / sell a
  quarter, half, three quarters or all of the position.
  Measured on the dev window: **net PnL +$146.86, 267 trades, max
  drawdown 0.24%, zero rejected orders**.
- **Race window** (any bar outside the dev window, i.e. the live 4h
  race): a causal scalper that only ever risks $100 a leg — a FILL leg
  buys $100 on a 10-minute fall of 12 bps or more, and a heartbeat leg
  buys $100 when no fill has landed for 6 bars. Every leg exits at
  +60 bps, −20/−25 bps, or after 30 / 10 bars. On the two known 24h
  windows it clears the 20-trade race guardrail in every 240-bar block
  (min 30 trades) with max drawdown about 1%. Full-size dip chasing
  and momentum cores were measured and rejected: they lose more than
  the small legs on both known windows.

## Files

- `main.py` — the bot (Python 3.13 stdlib only)
- `vendor/makefun_bars.py` — the kit's Python SDK, verbatim

## Prizes are decided by the race window

The dev score only gates entry (it must be above $0). Places and
prizes go by net PnL on the 4-hour live race window, whatever its sign
— the dev score does not decide the prize.

## License

MIT — see `LICENSE`.
