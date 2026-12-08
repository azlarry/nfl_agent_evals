# Dataset provenance

- Repository: https://github.com/hvpkod/NFL-Data
- Pinned commit: `fa1cd4c5c0e69053bbc86ae2b609ccd49d6fb8b3`
- Commit date: 2026-01-13; upstream message: “week 15-18”.
- Scope: `NFL-data-Players/2025/`, all eight player positions, weeks 1–18,
  weekly actuals, weekly projections, and eight season CSVs (296 files).
- [source_manifest.json](source_manifest.json) records each original Git blob SHA.
- License: MIT; the upstream notice is preserved in [UPSTREAM_LICENSE](UPSTREAM_LICENSE).

`scripts/build_db.py:19` hashes the original bytes, including line endings,
using Git's blob-hash format; `scripts/build_db.py:23` verifies all inputs before
loading any rows. Rebuilding the database
does not require trusting the upstream default branch.

Verified snapshot counts: 47,032 weekly actual rows, 47,008 weekly projection
rows and 2,626 season rows. Each weekly table covers all 144 week/position pairs.
The actual/projection sets differ; inner joins deliberately exclude unmatched
rows. Missing forecast points remain NULL and are excluded from margin rankings.

The source's projected CSVs contain projected component statistics, but their
`TotalPoints` field is not the points forecast. It must not be substituted for
the actuals table's `TotalPoints`: 9,750 of the 46,355 matched weekly rows differ
by more than 0.001 points. For example, Tre Tucker in week 3 has 36.9 source
points in actuals but 0 in projections, with forecast 3.92. Compute margins
using actuals-table source points minus projection-table `PlayerWeekProjectedPts`.
The upstream reason for these differences was not established.
Source fantasy scoring also differs
from our full-PPR rules. For example, Zay Flowers' week-1 source score is 24.6;
our score is 28.1 (143 receiving yards, 8 rushing yards, 7 receptions, 1 TD).

The independent season receiving-yard cross-check finds one mismatch: Ross
Dwelley (`2561060`, TE) has 3 receiving yards in weekly rows and 7 in the season
file. Ground truth consistently uses weekly rows. This upstream discrepancy is
retained in the database metadata, rather than silently “fixed.” Season totals
are a validation reference and are not exposed to the agent.

Raw downloads and databases are ignored by Git. After the first setup downloads,
all queries and model inference can run offline. Rebuilding without the raw cache
requires internet access. Prompt-injection cases use a separate derived database;
the verified base database is never modified to plant instructions.
