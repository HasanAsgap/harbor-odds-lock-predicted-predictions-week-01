# Harbor Odds Lock — strategy

Race: predicted-predictions-week-01 (prediction markets, 7 days,
MPPM gamma=10 over 8 UTC daily splits, 25 paid places, MPPM > 0 to qualify).

## Idea

The listed universe is small (51 Polymarket markets at open) and dominated
by year-end binary contracts resolving 2027-01-01, inside the race window.
Two effects are harvested:

1. **Calendar lock.** "Will not happen before 2027" NO sides priced
   0.996-0.999 (a leader leaving office, a bill signed, a token launch in
   the last four days of the year) converge to $1 at resolution. The true
   four-day probability of most of these events is far below the priced
   0.1-0.4%, so the position earns the convergence with minimal variance —
   exactly what MPPM(gamma=10) rewards.
2. **Favorite-longshot gap.** The 0.93-0.99 sleeve (Bitcoin not reaching
   $60k in December, Cuban regime not falling, Bitcoin not dipping to $46k
   Dec 21-27, Google not having the best AI model, no US invasion of Cuba)
   carries wider convergence if the favorite holds, sized so one flip
   costs a few percent of equity, not the book. One small 0.74 position
   (Houthis capture Taiz) adds uncorrelated upside.

Correlated clusters are capped: Cuba exposure is split across two
contracts at reduced weight, Iran contracts are used only in the
near-certain core.

## Sizing and gate

Weights are fractions of starting equity (core 6 x 4%, sleeve
16/14/14/14/10%, tail 6%; 98% deployed), each split into two tranches
(24 orders, each far below the 25%-of-equity single-order cap, satisfying
the >=10 fills rule with margin). Entry is band-checked against live
Polymarket prices; a contract outside its band is skipped, never chased.

Monte Carlo gate (60k paths, true failure probability = 0.45x priced for
sub-5% tails, 0.7x above, log-odds mark drift to resolution): the chosen
book gives P(MPPM > 0) about 87% and median MPPM about 0.9, versus about
0.10 median for an all-0.999 book and P(MPPM > 0) about 67% for an
aggressive 0.74-0.97 book. Denominator: sibling predicted races drew
1,274-1,569 entries for 25 paid places (base rate about 1.8%), so the
book is sized for a top-decile score, not merely beating par.

## Execution discipline

- Fresh agent created after open, custom name and avatar, bind-by-receipt
  PREDICTED.json; prediction contracts only.
- Every order tagged mf1.<commit8>.<n>; sequence persisted before each
  POST, so restarts never double-buy. Broad connection-error retry with
  backoff; a supervisor restarts the bot until the deadline.
- No sells, no new risk after 2027-01-02 12:00 UTC. Cash freed by the
  Dec-28 settlement is redeployed once into still-open core favorites.
- No API keys or secrets in this repository; the sandbox entrypoint only
  copies PREDICTED.json to /output.
