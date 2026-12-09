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
  Same-family self-judging is a stated limitation. The owner supplied ten
  ratings and agreed exactly on eight.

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

- Review final code/evidence, pass CI, and verify tested-tree equality on main.

Issue #3 must remain open while any of those items lacks evidence. Hosted models
and telemetry are not open items for this proof of concept.

Candidate automated verification: 157 tests, Ruff lint/format, a rebuild of all
296 pinned inputs, oracle 54/54 and null 6/54 pass. The new trend reference is
also checked independently from the raw RB CSVs. Stage/gate/resume and shell
handoff failure paths use simulated models and commands, not claimed inference.
Hardware/OS and Ollama client-version diagnostics are saved by the local run;
machine load remains uncontrolled and latency is observational.

## Mac Studio verification

The Studio rebuilt and verified all 296 pinned inputs and regenerated both
checked-in case sets without a diff. Oracle scored 54/54 and null scored 6/54.
On the Studio, the rebuilt SQLite file consistently differed in byte hash from
the historical matrix file hash, even though the historical multi-hop replay
passed. The simulated issue #1 workflow tests now build a temporary baseline
for the local database bytes and still exercise rejection of changed database
and model digests. Production hash checks and archived reports are unchanged.
With that test-only fix, 169 tests and Ruff lint/format passed locally. GitHub
Actions run 48150772715 passed for the published `5951c11` candidate, not for
the local test-only fix.

Platform load probes passed on Apple M4 Max with 128 GiB, macOS 27.2.1,
Python 3.12.12 and Ollama 0.32.1. The Llama artifact matches the historical
digest. The GPT-OSS artifact does not, so the Studio run is separate evidence,
not a controlled comparison with the historical laptop run. Full identities
are in `reports/local/platform/validation.json`.

The public repository description and all seven intended topics were applied
and verified. GitHub returned three pinned repositories, none of which was
`azlarry/nfl_agent_evals`. After the owner pinned it, a new GitHub query
confirmed the repository is on the profile.

The first clean Studio run on published `5951c11` accepted 5/8 examples. It
rescored all eight trials and replayed eight unique successful SQL queries.
The matrix and judge did not start. See the
[frozen Studio attempt](../reports/studio-acceptance-2026-12-08/README.md) for
the failures and the original reports.

The clean local rerun at `19ff3a6` passed all eight examples and completed the
four-configuration matrix. Its original design report and provenance are
archived alongside the failed attempt. The pinned data, acceptance questions,
deterministic scoring and SQL controls were unchanged by the repair. The
local fix passed 171 tests, Ruff lint/format and the instrument checks.

The [Studio matrix](../reports/studio-matrix-2026-12-08/README.md) scored all
648 trials and replayed 238 successful SQL results after deduplicating within
each configuration. Llama direct scored 48/162 and planning 36/162. GPT-OSS
direct scored 141/162 and planning 150/162. The five transport failures in
GPT-OSS direct remain scored. The Ollama process changed during the run, even
though the version and configured model digests matched. Candidate CI passed
on published `56d7dcd`. Final-main verification remains open.

The secondary judge attempted 54 first-repeat GPT-OSS direct outputs and scored
51. Three exceeded its evidence budget and remain unscored. The
[blind review packet](../reports/studio-matrix-2026-12-08/human-review.md) has ten
items. The owner returned ten scores of 4. The frozen judge agreed exactly
on eight, or 80%. The [agreement record](../reports/studio-matrix-2026-12-08/human-agreement.json)
preserves the ratings and the sample and judge hashes. This is descriptive
agreement for the sample, not agreement across all score levels.
