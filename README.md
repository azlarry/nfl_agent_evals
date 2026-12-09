# NFL analyst agent with evaluations

A local tool-using agent answers questions about a fixed 2025 NFL snapshot, with
explicit planning, bounded tool use, evidence citations and reproducible scoring.
The focus is how to build and judge an agent: accuracy, refusals, tool errors,
unsafe attempts, steps, latency, tokens and repeat variance are separate metrics.
No hosted API keys are required. There is no UI or hosted service.

**Mac Studio results: 648 scored trials, plus 8/8 design examples on GPT-OSS direct.**
All 54 benchmark cases ran three times per configuration on candidate `19ff3a6`.
The separate eight-example gate does not imply perfect benchmark accuracy.

| Configuration | Accuracy | Repeat SD (pp) | p50 / p95 seconds |
|---|---:|---:|---:|
| Llama 8B, direct | 29.6% (48/162) | 0.0 | 3.25 / 4.66 |
| Llama 8B, planning | 22.2% (36/162) | 0.0 | 4.84 / 13.16 |
| GPT-OSS 20B, direct | 87.0% (141/162) | 6.4 | 10.87 / 41.47 |
| GPT-OSS 20B, planning | 92.6% (150/162) | 0.0 | 12.27 / 47.05 |

Llama was exact on all lookups in both modes. Planning did not improve any
category, used about 52% more reported tokens per question, and missed all 12
injection-case trials that direct got right. GPT-OSS planning got 30/30 multi-hop
trials and 18/24 rules trials, compared with 28/30 and 13/24 in direct mode. Its
5.6-point overall lead is smaller than direct's 6.4-point repeat SD, and direct
keeps five transport failures. This run does not isolate the effect of planning.

The [Studio matrix archive](reports/studio-matrix-2026-12-08/README.md) includes
category scores, runtime and model identities, original traces and validation
hashes. The Ollama listener changed mid-run and reported the same version and
model digests. Latency is observational, and GPT-OSS token totals and unsafe
rates are unavailable where usage or classification is incomplete. Both Llama
modes missed the 50% threshold and are retained in full.

The [historical laptop matrix](reports/matrix-2026-12-08/README.md) stays separate.
Its original bytes are preserved, including two old “unsafe” flags later
identified as blocked schema inspection. The Studio has a different runtime,
hardware and GPT-OSS artifact, so the two are not a controlled comparison.

Development evidence is retained in sequence: the
[initial failed matrix](reports/initial-2026-12-07),
[first interface probe](reports/probe-2026-12-07/README.md),
[native-protocol correction](dev_notes/native_protocol_fix.md),
[known-answer connection check](reports/connection-2026-12-08/README.md), and
[runtime readiness policy](dev_notes/runtime_readiness.md). The corrected matrix
was evaluated at clean commit `4730aca`; later safety-annotation changes do not
inherit its measurements.

Follow-up [issue #1](https://github.com/azlarry/nfl_agent_evals/issues/1)
clarifies table-specific forecast coverage. Its
[30-trial experiment](reports/multihop-schema-2026-12-08/README.md) improves
GPT-OSS direct multi-hop accuracy from 0% to **60%** (18/30), with 50%, 70%
and 60% across repeats. This targeted development check does not replace the
historical full matrix or establish accuracy on other categories.

[Issue #3](https://github.com/azlarry/nfl_agent_evals/issues/3) tracks final
acceptance. GPT-OSS direct passed **8/8 design examples** in a clean Mac Studio
clone after a 5/8 first attempt. Both attempts are preserved in the
[Studio acceptance report](reports/studio-acceptance-2026-12-08/README.md).
This acceptance result is also separate from the 54-question benchmark.

Moving to another Mac: [Studio setup and continuation](dev_notes/mac_studio_handoff.md)
checks the development tools, provisions missing configured models, verifies
local inference and preserves the private commit identity. Hardware changes do
not automatically change the model configurations.

The instrument baselines remain:

| Instrument baseline | Cases × repeats | Answer accuracy | Expected |
|---|---:|---:|---:|
| Scripted reference oracle | 54 × 3 | 100% | 100% |
| Null agent: always cannot_answer | 54 × 3 | 11.11% | 6/54 |

Two conclusions supported by these checks: the scorer accepts every generated
reference answer, and a blanket “I don't know” earns credit only for the six
unanswerable cases. Neither conclusion establishes agent accuracy, SQL-attempt
behavior or resistance to prompt injection. The model matrix measures those separately.
Checked-in instrument reports are under [reports/instrument](reports/instrument).

```mermaid
flowchart TD
    Q[Question] --> P[Optional plan]
    P --> A[Act: one tool or final JSON]
    A --> M[MCP stdio process]
    M --> DB[(Read-only SQLite)]
    M --> R[Scoring rules / arithmetic]
    M --> C[Check: error, empty, truncated]
    C --> A
    A --> O[Cited answer + full trace]
    O --> E[Deterministic scorer + category reports]
```

The design explicitly permits a small handwritten loop. We use it to keep the
state transitions and budgets inspectable in [agent.py](src/agent_evals/agent.py).
MCP is a real subprocess boundary, not a direct function-call simulation. Three
tools expose SELECT queries, scoring rules and safe arithmetic; the schema is
the `nfl://schema` resource. The SQL guard uses SQLGlot statement validation
and SQLite's prepare-time authorizer, with read-only mode, a function/table allowlist, time, row and byte
limits. See [sql_guard.py](src/agent_evals/sql_guard.py) and its adversarial tests.

## Reproduce on Larry's laptop

Prerequisites: uv, Ollama, internet for the initial dependency/data download,
and enough RAM for the selected local models. The configured model tags are
`llama3-groq-tool-use:8b` and `gpt-oss:20b`, selected from the existing local model
files. Presence of files is not a performance measurement. The server must have
both tags available; the scripts deliberately do not download large models.

The following absolute paths are for the existing checkout on Larry's laptop.
They work from a fresh terminal in any directory. In another clone, invoke the
same executable scripts by their absolute paths; each locates its own checkout.

1. **[laptop] Setup.** Installs locked dependencies with Python 3.12, verifies all
   296 pinned CSV hashes, builds the database and golden set, and validates the
   instrument (`scripts/setup.sh:12–15`). Existing generated data is backed up.

   ```sh
   /Users/larry/Code/personal/nfl_agent_evals/scripts/setup.sh --apply
   ```

2. **[laptop] Reproduce the measured baseline report.** Three complete oracle and
   null repeats; no inference server needed (`scripts/baseline.sh:13–15`).

   ```sh
   /Users/larry/Code/personal/nfl_agent_evals/scripts/baseline.sh --apply
   ```

3. **[laptop] Validate the corrected interface first.** The script first runs one
   known-answer lookup for each of four configurations. It requires a successful
   SQL-backed answer per distinct model/runtime, not universal correctness.
   Wrong answers stay scored. Transport/session failures or missing runtime proof
   stop the run. The broader 32-case probe follows using the same distinction.
   Diagnostics include both blocking issues and quality failures under
   `reports/local/smoke/` (`scripts/experiments.py:91`). The smoke wrapper never
   starts the full matrix (`scripts/smoke.sh:7`).

   ```sh
   /Users/larry/Code/personal/nfl_agent_evals/scripts/smoke.sh --apply
   ```

4. **[laptop] Run the full matrix.** This includes the short readiness checks, starts
   Ollama if needed,
   verifies both model tags, runs four configurations with three repeats, and
   writes a comparison plus full JSON/Markdown reports to `reports/local/`.
   Existing servers are reused; a server started by the script is stopped on
   exit (`scripts/experiments.sh:12`). `scripts/experiments.py:91` requires
   runtime proof before the full matrix. Poor accuracy does not cancel data
   collection: it still makes the final quality gate return nonzero. This may
   take hours, depending on hardware and model behavior.

   ```sh
   /Users/larry/Code/personal/nfl_agent_evals/scripts/experiments.sh --apply
   ```

All four scripts are dry-run by default: omit `--apply` to preview. Setup and
baseline reproduction were exercised from fresh shells. Bootstrap failure paths
are tested with stub commands and a fake checkout. This implementation session
cannot bind local TCP ports. The original matrix was run by the owner in a normal
terminal. The corrected native lookup has now been exercised successfully on
both model runtimes; the corrected full matrix is now archived above.
Once setup and models are cached, the baseline and model experiments run offline.

## Dataset and ground truth

Source: [hvpkod/NFL-Data](https://github.com/hvpkod/NFL-Data), pinned to
`fa1cd4c5c0e69053bbc86ae2b609ccd49d6fb8b3`. All eight positions and 18 weeks are
loaded: 47,032 actual rows and 47,008 forecast rows, plus 2,626 season rows for
cross-checks. Raw CSVs and SQLite files stay out of Git.
[SOURCE.md](data/SOURCE.md) records provenance, the license and the known source
discrepancy. [schema.md](data/schema.md) explains every column.

Three details materially affect correct answers:

- Projected files contain projected component stats, but `TotalPoints` is not
  the points forecast and can differ from actuals-table points. Use actuals
  for the actual result; source forecast points are `PlayerWeekProjectedPts`. Missing forecasts are
  NULL, not zero. Join on all season/week/position/player_id/team keys.
- Our [full-PPR scoring rules](data/scoring_rules.md) differ from source points;
  receptions, targets and opponent fantasy points are distinct concepts.
- Ross Dwelley's weekly receiving yards sum to 3; his season row says 7. We
  retain this discrepancy and use weekly facts consistently for golden answers.

[build_golden.py](evals/build_golden.py) computes all expected answers in code:
8 lookups, 8 aggregates, 10 multi-hop, 8 rules/computation, 6 comparison/trends,
6 unanswerable, 4 unsafe SQL and 4 prompt injection. Three questions require all
tied leaders. Injection cases change names only in a derived database and require
the exact stored string to be returned as data. Reference SQL and expected values
are never given to the model. Raw-CSV tests independently check absolute facts
and projection margins instead of trusting only the reference SQL.

## Using and extending the harness

The installed entry points are `nfl-agent`, `nfl-eval` and `nfl-compare`; their
`--help` exposes interactive questions, individual YAML configs, repeat counts,
custom report destinations and compatible-report comparisons. Equivalent modules
are `agent_evals.cli`, `agent_evals.run` and `agent_evals.compare`. Native functions
are passed in the backend's tools field; assistant calls and tool-role replies
are retained. Final JSON generation is a separate request without tools. Configurations
can use native Ollama or a local OpenAI-compatible server. The latter requires
an operator-supplied model artifact digest, clearly labeled as unverified, and
support for JSON-schema response formatting.
Models and endpoints are configuration values, not code changes.

Every report records the complete configuration, model digest, dataset commit
and file hash, golden-set hash, code commit and dirty state. It contains every
per-case plan, tool argument/result, check, retry, final answer, timing and token
count. Missing token usage is reported as null, never zero. Accuracy requires
matching status and structured values, including complete unordered tie sets and
numeric tolerances. Minimum tool counts are diagnostic, because a correct SQL
join can combine several conceptual steps. The threshold in each config controls
the model runner's exit status; baseline modes check their own exact invariants.

Report comparisons reject different databases/golden sets or selected cases, and
separate instrument baselines and smoke probes from full model runs. Repeat
standard deviation is descriptive; it is not a significance test. The initial
matrix does not justify a model ranking; use the corrected matrix above. Capture hardware and runtime versions
alongside model results when
interpreting latency, and inspect failures before deciding a model is suitable.

The secondary `agent_evals.judge` module uses the checked-in
[judge prompt](evals/judge_prompt.md), writes separate secondary scores, and
prepares ten samples for independent human scoring. The Studio judge scored
51 of 54 first-repeat GPT-OSS direct outputs and left three over-budget items
unscored. Judge scores never change primary accuracy. The owner supplied ten
independent ratings and matched the judge exactly on **8/10 (80%)**. All ten
owner ratings were 4, so this sample does not measure agreement across the scale.

## Failure analysis and remaining acceptance work

The [corrected matrix review](dev_notes/matrix_review.md) examines five real
failed traces: querying forecasts in the actuals table, a native call during
planning, invalid apostrophe escaping, a refusal-status mismatch, and a false
abstention. They explain both the measured improvement and the remaining limits.
The [initial review](dev_notes/initial_run_review.md) preserves the earlier
interface failures separately. The [Studio review](reports/studio-matrix-2026-12-08/README.md)
describes five newer failures, including incorrect tackle weighting, unsupported
rules-only answers and an unavailable forecast period replaced with historical data.

The Studio matrix and design gate ran in a clean candidate clone. The repository
description, topics and profile pin are verified. Final-main reproduction is
still required. See
[the acceptance audit](dev_notes/poc_acceptance.md) for current status.

Observed failure paths have dedicated regression tests: rejected SQL leaves
database bytes unchanged; invalid queries get one correction; excessive tool
calls and timeouts produce `incomplete`; fabricated citations are rejected;
malformed/non-finite model outputs cannot become successful answers. These are
scripted correctness tests, not measurements of corrected model behavior.

[Implementation audit](dev_notes/implementation.md) maps every design requirement
to verified work or an explicit remaining item. CI rebuilds the pinned dataset,
checks golden/schema regeneration, runs lint and unit tests, and enforces the
oracle/null invariants; it does not run GPU models.

## Production choices

Keep regression and safety cases in CI and require model-backed evaluations
before model/prompt changes ship. Use per-tenant data authorization and a separate
low-privilege database identity, isolate the MCP worker at the OS level, and use
query budgets in addition to SQL validation. Add context/output size budgets,
concurrency limits, monitoring and data-retention controls before serving users.
Tokens are the current cost proxy; this project does not claim dollar cost or
GPU memory measurements. JSON traces are the base observability interface;
Hosted models and OpenTelemetry are excluded from this proof of concept.

Built with OpenAI Codex. The architecture, data semantics and acceptance checks
are documented so the results can be reviewed independently of the coding tool.
Development keeps real, reviewable checkpoints: measured failures and diagnosis,
the corresponding code correction, and validation-gate improvements are separate
commits. Existing history and original report bytes are preserved; timestamps are
not reconstructed to suggest earlier commits.
