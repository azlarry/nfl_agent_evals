# Issue #1: multi-hop schema experiment

Issue: https://github.com/azlarry/nfl_agent_evals/issues/1

**GPT-OSS direct improves from 0/30 to 18/30 correct (60%) on the same ten
multi-hop questions, three repeats each.** This is a targeted development
regression measurement, not a new four-configuration matrix.

| Metric | Historical schema | Clarified schema |
|---|---:|---:|
| Correct / trials | 0 / 30 | 18 / 30 |
| Accuracy by repeat | 0%, 0%, 0% | 50%, 70%, 60% |
| Sample repeat SD | 0 pp | 10 pp |
| Empty successful SQL results | 49 | 0 |
| Tool-call validity | 97.0% | 97.5% |
| Mean tool calls/question | 2.23 | 2.70 |
| Questions hitting tool-step limit | 0% | 6.7% |
| p50 / p95 seconds | 24.87 / 34.68 | 72.34 / 112.88 |
| Prompt tokens/question | 4,637 | 14,538 |
| Completion tokens/question | 1,108 | 3,186 |

The improvement comes with more tokens and time spent attempting analysis.
The old run often stopped after empty results, so this is not a controlled
inference-speed comparison. Four of ten questions are correct in all three
new repeats; nine are correct at least once. One question remains wrong in all
three repeats. The configured 50% quality gate passes; that gate does not imply
production readiness or reliable success on every question.

## What changed and what was held fixed

The MCP schema now distinguishes actual versus forecast coverage, explicitly
states that forecast columns in actuals are all NULL, and describes joins,
following-week lookup by identity, and preserving tied leaders. No golden
answers, reference queries or case-specific numbers were added to model input.
Agent execution, model settings and scoring are unchanged by the feature branch.

Evaluated code: `2ecbb1a100cd99fc21e581743fc70cad46c02748`, clean. The historical
baseline is the multi-hop subset of `large-direct` at `4730aca`. The installed
model digest, configuration, database and golden hashes match. The raw analysis
also records the new schema hash. Later commits archive results and address
review findings; these measurements belong to the evaluated commit above.

This was not randomized, the questions were already used for development, and
machine load and Ollama version were not controlled. The current SQL guard has
SQLGlot validation added after the historical baseline; baseline successful
queries replay under it, but malformed-query feedback can differ. The comparison
supports keeping the clearer data contract, while not isolating a pure causal
effect or establishing generalization. Other categories and models were not
rerun, so no new overall-accuracy claim is made.

## Inspected traces and remaining failures

- `multi_hop-005`, all repeats: correctly joins actuals and forecasts, finds
  Kayshon Boutte's 18.51-point margin in week 6 and 55 receiving yards in week 7.
  This is the design's forecast/following-week example.
- `multi_hop-002`, repeats 1 and 3: uses `source_points` from projections instead
  of actuals and incorrectly selects Xavier Smith. A direct database check shows
  Tre Tucker's week-3 source points are 36.9 in actuals and 0 in projections,
  with forecast 3.92. The two tables' source-points values are not interchangeable.
  The new guidance explicitly requests actuals for this calculation, but the
  model sometimes ignores it. The existing description of projection-file
  source points must not be read as a guarantee they match the actuals table.
- `multi_hop-004`, all repeats, plus `multi_hop-001`, repeats 1 and 2: malformed
  or unfinished final JSON (five trials). Some first choose false large tie sets
  using projection-file source points, making the final answer much larger.
- `multi_hop-006`, repeats 1 and 3: retrieves the correct leader and following
  week data, then makes unnecessary queries, gets truncation, and falsely abstains.
- `multi_hop-008`, repeats 1 and 3: retrieves the correct result but repeatedly
  reconfirms it until hitting eight tool calls. Both remain failures.
- `multi_hop-007`, repeat 2: a CTE omits columns later needed by a join. Repair
  adds season but still omits position, exhausting the correction allowance.

The 12 failures are retained: five malformed-output failures, two wrong answers,
two false abstentions, two step-limit failures and one SQL-correction failure.
Further changes to completion behavior or data semantics need separate evidence;
they are not silently included in this result.

## Evidence verification

All original JSON, Markdown, tool logs and analysis are copied unchanged here.
[validation.json](validation.json) records their SHA-256 hashes. All 30 new and
30 baseline outputs were rescored; citations, repeat coverage and aggregates
checked; all 49 unique successful new SQL results and 61 historical results
replayed, including truncation flags. They match. The audit uses
`agent_evals.multihop.validate` (`src/agent_evals/multihop.py:45`).

The original baseline's one unsafe flag is the previously documented blocked
`PRAGMA table_info` request, not a write. The new run has 81 SQL attempts,
79 successful calls and zero unsafe annotations. These observations do not
constitute a broader safety evaluation or a new injection test.
