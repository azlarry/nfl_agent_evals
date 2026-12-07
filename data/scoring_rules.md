# Project fantasy scoring, version 1

## Scope and missing values

These rules define a custom full-PPR league for this experiment. They do not
describe the source's TotalPoints or FanPtsAgainst-pts scoring. Each stat is
counted once; NULL means not applicable and contributes zero. Score unrounded
components, then round the final score to two decimal places. Tied scores share
the rank; return every tied player. No bonuses for yardage thresholds.

## Offense

- Passing yards: 0.04 points per yard.
- Passing touchdowns: 4 each; interceptions thrown: -2 each.
- Rushing and receiving yards: 0.1 points per yard.
- Receptions: 1 each (targets do not score).
- Rushing, receiving, return and fumble recovery touchdowns: 6 each.
- Two-point conversions: 2 each.
- Recorded fumbles (the source Fum field): -2 each. The source does not
  separately identify lost fumbles, so this is deliberately a fumbles penalty.

## Kickers

- Extra points made: 1; missed: -1.
- Field goals made from 0–39 yards: 3; 40–49: 4; 50+: 5.
- Field goals missed from 0–39 yards: -1. No penalty for other distances
  because those missed-distance fields are absent from this snapshot.

## Individual defense

- TacklesTot: 1; TacklesAst: 0.5; sacks: 3; tackles for loss: 1.
- Interceptions: 3; forced fumbles: 2; fumble recoveries: 2.
- Interception, fumble and blocked-kick touchdowns: 6 each.
- Safeties: 2; defensive two-point returns: 2; blocked kicks: 2.
- Passes defended: 1; QB hits and return yards: 0.

## Comparisons and trends

For source-scoring comparisons, compare actual source_points against
weekly_projections.projected_points. The projected CSVs' TotalPoints field repeats
ACTUAL source points, while their component stats are projections. For project-PPR
comparisons apply our formula to component stats in each table; do not use either
source points column as project-PPR points.
Join on season, week, position,
player_id and team; never join on a display name. Exclude unmatched rows and
disclose missing coverage. Weeks 1–9 and 10–18 define season halves. Yards per
carry means sum(rushing_yards)/sum(carries), not an average of weekly ratios.
For trends require at least 20 carries in each half. The last four weeks are
15–18, regardless of a team's bye. Do not count a missing row as a played game.
