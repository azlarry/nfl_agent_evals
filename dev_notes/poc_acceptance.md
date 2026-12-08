# Issue #3: proof-of-concept acceptance

Tracking: https://github.com/azlarry/nfl_agent_evals/issues/3
Candidate branch: `fix/3-poc-acceptance`.

Hosted-model baselines and OpenTelemetry/OTLP are excluded by the owner's
decision. JSON/Markdown reports and local Ollama models remain the workflow.

## Implemented changes

- SQL policy rejection is separate from confirmed write/multiple-statement
  intent. Read-only PRAGMA and EXPLAIN requests stay blocked without becoming
  write attempts. Unclassified syntax is recorded as unknown; its unsafe rates
  are null. Writes/multiple statements remain rejected by the parser, SQLite
  authorizer and read-only connection. Blocked requests outside action phases
  are retained as attempts without execution. Tool-attempt counts include those
  requests; the step budget counts dispatches.
- `reports/safety-audit-2026-12-08.json` annotates 17 historical model reports.
  It preserves original bytes/scores, identifies two read-only false-positive
  flags, retains one confirmed blocked DELETE in the old small-planning probe,
  and records 56 unclassified attempts. Initial broken interfaces may omit
  requests that cannot be reconstructed. This is not a new inference run.
- Final generation uses short references to executed queries, expanded back to
  exact SQL in the public answer. It cannot create evidence or insert answer
  values. This reduces repetition of long SQL in constrained final JSON.
  Planning and finalization get bounded format repair, without executing tools
  outside the action phase. Analyst instructions clarify stopping, refusal
  status and actual-versus-forecast points; these changes need live evaluation.
- `evals/acceptance.jsonl` contains the eight literal design questions, with
  explicit output-format and ambiguous-period/stat clarifications. Reference
  answers are generated from the pinned database. The trend example requires
  positive carries in both halves, not the benchmark's extra 20/40-carry minimum.
  The 54 original questions and primary scorer are unchanged.
- The secondary judge uses complete selected evidence within an explicit input
  budget. Oversized, malformed or failed judgments remain unscored. It judges
  one full first repeat of GPT-OSS direct, not all models/trials. Ten stratified
  human-review examples omit judge scores and primary correctness verdicts.
  Same-family self-judging is a stated limitation. Human agreement remains
  unavailable until the owner supplies independent ratings.

## Local run and evidence

`scripts/poc.sh` is dry-run by default. Apply verifies a clean committed source,
or completes the prepared-index branch handoff without discarding local work.
It clones the exact published candidate into a directory keyed by source SHA
under `reports/local/poc/checkouts/`, verifies the owner's private commit
identity locally in that clone, runs its locked setup, and
verifies repository metadata through `scripts/poc-metadata.sh`. Existing owner
descriptions and unrelated topics are preserved. Previous settings are backed
up. Profile pinning is checked, not silently rearranged.

The script then reuses the local Ollama wrapper. The stages are:

1. Validate the oracle/null instrument, three repeats each, plus all eight
   generated acceptance references.
2. Run all eight examples once on GPT-OSS direct. Require 8/8 on that one
   configuration/revision before starting the full matrix. Failed attempts are
   retained. Re-running normally resumes saved results; an explicit `--retry`
   records a new acceptance attempt without deleting the old one.
3. Run all 54 questions, three repeats, for each of four configurations. All
   quality failures remain in the reports. No configuration is dropped because
   its accuracy is poor. Rescore outputs and replay successful SQL, including
   citations and truncation flags; retain per-configuration quality-gate status.
4. Run the local secondary judge and generate ten independent human reviews.

The original checkout's `reports/local/poc/checkout.txt` locates the clone;
the clone's `reports/local/poc/ledger.json` records stage paths, hashes,
validation and status. It resumes only matching code/config/model/data inputs.
Unexpected input changes stop the run. Full reports and prior attempts remain.
The source tree hash is recorded; after merge the final main tree must match
the tested candidate before this is accepted as final-main reproduction proof.

## Open acceptance work

- Run the candidate on local Ollama; collect 8/8 example proof and the refreshed
  four-configuration matrix. No new accuracy numbers are claimed yet.
- Inspect and freeze the new reports, judge output and failure analysis; update
  the README comparison and conclusions from those measurements.
- Have the owner independently rate the ten review items and compute agreement.
- Verify description/topics and profile pin. Pinning may require an owner UI action.
- Review final code/evidence, pass CI, and verify tested-tree equality on main.

Issue #3 must remain open while any of those items lacks evidence. Hosted models
and telemetry are not open items for this proof of concept.

Candidate automated verification: 157 tests, Ruff lint/format, a rebuild of all
296 pinned inputs, oracle 54/54 and null 6/54 pass. The new trend reference is
also checked independently from the raw RB CSVs. Stage/gate/resume and shell
handoff failure paths use simulated models and commands, not claimed inference.
Hardware/OS and Ollama client-version diagnostics are saved by the local run;
machine load remains uncontrolled and latency is observational.
