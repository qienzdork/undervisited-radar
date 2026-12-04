![competition](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/qienzdork/undervisited-radar/rank.svg)
![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/qienzdork/undervisited-radar/reward.svg)

# Undervisited Radar

A Roblox breakout forecaster. It reads one snapshot of game records from
`/input/<id>.in` and writes a ranked shortlist of the games under 25,000
visits most likely to pass 100,000 visits within the next 30 days to
`/output/<id>.out`.

How it ranks: for each game it fits a log-linear trend to the 14 daily visit
counts, iteratively dropping one-day spikes that fade, then projects the next
30 days geometrically from the fitted level and growth rate (capped at
10%/day), nudged by a staying-power multiplier from the favorites share and
average session length. Games are ranked by projected visits divided by the
visits still needed to reach 100k; only games projected at least 1.3x the
need are listed. A snapshot-wide climate gate (median and 90th percentile of
all games' growth rates) detects weeks where nothing breaks out and answers
with an empty list.

Calibrated on the 12 public practice snapshots: passes all 12 at the 0.4 bar
in local grading (scores 0.41–0.70 on breakout weeks, 1.0 on the three
no-breakout weeks). Python 3.13, standard library only, deterministic.
