# NFL analyst agent with evaluations

A local tool-using agent answers questions about a fixed 2025 NFL snapshot, with
explicit planning, bounded tool use, evidence citations and reproducible scoring.
The focus is how to build and judge an agent: accuracy, refusals, tool errors,
unsafe attempts, steps, latency, tokens and repeat variance are separate metrics.
No hosted API keys are required. There is no UI or hosted service.

**The latest known-answer check works end to end on both local models.** Three
configurations returned the correct 143 receiving yards with SQL evidence;
small/direct falsely abstained and keeps its failing score. This is a capability
check, not overall accuracy. See the [saved connection reports](reports/connection-2026-12-08/README.md).

The first real-model matrix completed, but all four configurations failed the
accuracy gate and showed major interface failures. The original outputs are
preserved in [reports/initial-2026-12-07](reports/initial-2026-12-07).

| Initial configuration | Cases × repeats | Accuracy | Repeat SD |
|---|---:|---:|---:|
| Llama 8B, direct | 54 × 3 | 0.00% | 0.00% |
| Llama 8B, planning | 54 × 3 | 0.00% | 0.00% |
| GPT-OSS 20B, direct | 54 × 3 | 14.81% | 0.00% |
| GPT-OSS 20B, planning | 54 × 3 | 11.11% | 0.00% |

In that initial matrix no configuration produced a correct structured factual answer. Two measured
conclusions: the small model sometimes retrieved the correct number but failed
the final output contract; the larger model's nonzero scores came entirely from
unanswerable/refusal decisions, not successful NFL analysis. Empty responses and
HTTP errors prevent a useful model-quality or speed ranking. A corrective patch
and a short mandatory integration probe were implemented. That first probe also
failed, but exposed the specific defect: GPT-OSS returned native tool calls that
the application treated as empty text. The [probe review](dev_notes/probe_review.md)
preserves that evidence separately from the [native-protocol correction](dev_notes/native_protocol_fix.md).
The native lookup correction now has three measured successes. The original gate
was too strict: requiring every configuration to answer correctly can hide the
planning effect the experiment is meant to measure. Runtime proof is now shared
only across otherwise identical configurations of the same model. Quality
failures remain scored, and broader corrected-model results are still pending.
See also the [five-trace initial review](dev_notes/initial_run_review.md).

The instrument baselines remain:

| Instrument baseline | Cases × repeats | Answer accuracy | Expected |
|---|---:|---:|---:|
| Scripted reference oracle | 54 × 3 | 100% | 100% |
| Null agent: always cannot_answer | 54 × 3 | 11.11% | 6/54 |

Two conclusions supported by these checks: the scorer accepts every generated
reference answer, and a blanket “I don't know” earns credit only for the six
unanswerable cases. Neither conclusion establishes agent accuracy, SQL-attempt
behavior or resistance to prompt injection. Those need healthy model runs.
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
the `nfl://schema` resource. The SQL guard uses SQLite's own parser and an
authorizer, with read-only mode, a function/table allowlist, time, row and byte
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
both model runtimes; the broader corrected matrix remains pending.
Once setup and models are cached, the baseline and model experiments run offline.

## Dataset and ground truth

Source: [hvpkod/NFL-Data](https://github.com/hvpkod/NFL-Data), pinned to
`fa1cd4c5c0e69053bbc86ae2b609ccd49d6fb8b3`. All eight positions and 18 weeks are
loaded: 47,032 actual rows and 47,008 forecast rows, plus 2,626 season rows for
cross-checks. Raw CSVs and SQLite files stay out of Git.
[SOURCE.md](data/SOURCE.md) records provenance, the license and the known source
discrepancy. [schema.md](data/schema.md) explains every column.

Three details materially affect correct answers:

- Projected files contain projected component stats but *actual* `TotalPoints`.
  Source forecast points are `PlayerWeekProjectedPts`. Missing forecasts are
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
matrix does not justify a model ranking. Capture hardware and runtime versions
alongside model results when
interpreting latency, and inspect failures before deciding a model is suitable.

The optional `agent_evals.judge` module uses the checked-in
[judge prompt](evals/judge_prompt.md), writes separate secondary scores, and
prepares ten samples for independent human scoring. Exact-score agreement is
reported only after at least ten human scores. Judge scores never change primary
accuracy. No judge scores or human agreement measurements have been collected.

## Failure analysis and remaining acceptance work

The [initial review](dev_notes/initial_run_review.md) analyzes five actual failed
traces. All 648 saved outputs were independently rescored, aggregates recomputed,
and 73 unique successful SQL results replayed. Those checks passed, but the
interface did not: the small model often omitted required fields, while the
larger model returned empty content and HTTP errors whose server bodies were
not retained. The old small-model config also requested 16K context despite its
declared 8K limit. That mismatch is corrected; its effect is not isolated.

The first probe's [saved diagnostics](reports/probe-2026-12-07/README.md) show
native calls in 19 responses and three malformed-tool-JSON parser errors. The
native-protocol correction advertises exact tool definitions, handles calls and
results, and separates tool selection from final JSON generation. Final schema
constraints use public output keys and citations from actual execution. No answer
numbers are inserted. Golden records gained only public schema metadata; all 54
questions, reference queries and expected answers were checked unchanged.
Historical reports keep their original golden hashes. The later four-case check
contains three actual successful lookups and a retained false abstention. That
is not a general accuracy result or proof that planning helps across the dataset.
The eight original examples
succeeding end to end, a healthy matrix, quality/cost conclusions, and judge/human
review remain unfinished.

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
OpenTelemetry and a hosted upper-bound model remain optional future additions.

Built with OpenAI Codex. The architecture, data semantics and acceptance checks
are documented so the results can be reviewed independently of the coding tool.
Development keeps real, reviewable checkpoints: measured failures and diagnosis,
the corresponding code correction, and validation-gate improvements are separate
commits. Existing history and original report bytes are preserved; timestamps are
not reconstructed to suggest earlier commits.
