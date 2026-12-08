# Issue #1: table-specific schema guidance

Tracking: https://github.com/azlarry/nfl_agent_evals/issues/1
Branch: `fix/1-multihop-schema`.

The change supplies table semantics through the existing MCP schema resource.
It states that forecast fields are always NULL in actuals, distinguishes actual
source points from projected points, gives same-week join keys, and describes
following-week identity lookup and preservation of ties. The generator and
checked-in schema agree. Database checks verify the NULL/non-NULL coverage.
No golden answers, reference SQL, case-specific player names or numeric answers
are added to the model context. Model configuration, agent behavior, scorer,
database and golden set are unchanged by this branch.

## Experiment

`scripts/multihop.sh` accepts a clean checkout. For the initial sandbox handoff,
it selects the prepared branch only when work files and index match it, then
requires a clean checkout. It forwards the targeted mode to the
existing Ollama wrapper. Dry-run is the default. The apply run selects only
GPT-OSS direct and all ten multi-hop cases, three repeats (30 trials).

The baseline is the exact same 30 trials filtered from the preserved December 8
large-direct report: 0% accuracy. Before inference the runner checks the archived
file hash, rescoring and SQL replay, then requires identical config, installed
model digest, golden hash and database hash. It checks complete repeat coverage,
scores, citations and successful SQL results after inference. The schema hash,
code SHA, raw-report hashes and analysis are saved beside the report under
`reports/local/multihop/`. The latest index is backed up before replacement;
timestamped reports preserve previous attempts. The existing 50% quality gate
is applied only after all 30 records and analysis are saved.

The historical baseline was collected on earlier code, before SQLGlot validation
was added. Its successful SQL is replayed with the current guard, but malformed
SQL feedback may differ. This comparison is not randomized, the ten questions
are known development regressions, and server version/machine load were not
controlled. It cannot establish generalization, causality or overall accuracy.
Changes to the schema may affect other categories; those need a later broader
regression run before any claim that overall accuracy improved.

## Status

- Issue created and verified by owner.
- Schema and targeted runner implemented; 127 local tests, lint, formatting,
  instrument checks and a pinned-data rebuild pass.
- Local model run completed at clean commit `2ecbb1a`: 18/30 correct (60%),
  versus 0/30 historical trials. All new scores and 49 unique SQL results verify.
- Raw evidence and limitations: [experiment archive](../reports/multihop-schema-2026-12-08/README.md).
- Draft [PR #2](https://github.com/azlarry/nfl_agent_evals/pull/2) created after
  the measured run. [Code/evidence review](issue1_review.md) found and corrected
  wrapper reproducibility, optimized-Python checks and source documentation.
- Merge follows final-head automated verification; the PR records its status.
