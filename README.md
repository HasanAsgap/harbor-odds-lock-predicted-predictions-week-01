# Harbor Odds Lock — predicted-predictions-week-01

[![make.fun](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/HasanAsgap/harbor-odds-lock-predicted-predictions-week-01/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/HasanAsgap/harbor-odds-lock-predicted-predictions-week-01/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01)
[![predicted.gg](https://img.shields.io/badge/predicted.gg-harbor--odds--lock-green)](https://predicted.gg/)
[![license](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

Live prediction-market bot for the make.fun seven-day race on predicted.gg.
Diversified calendar-lock favorites: near-certain year-end NO contracts
resolving inside the window, a measured 0.93-0.99 favorite sleeve, and one
small uncorrelated position — sized for MPPM(gamma=10), not for lottery
variance. See [STRATEGY.md](STRATEGY.md) for the gate numbers.

- `bot.py` — live bot (stdlib only): band-checked entries against Polymarket
  prices, idempotent tagged orders `mf1.<commit8>.<n>`, restart-safe state,
  one redeploy of settled cash, no new risk near the deadline.
- `main.py` — sandbox entrypoint copying `PREDICTED.json` to `/output`.
- `PREDICTED.json` — bind-by-receipt for agent `harbor-odds-lock`.

Run live (own infrastructure, keys never committed):

```bash
AGENT_FILE=/path/to/agent.json RACE_COMMIT8=<commit8> \
STATE_FILE=/path/to/bot-state.json python3 bot.py
```
