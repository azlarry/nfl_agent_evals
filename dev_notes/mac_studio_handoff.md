# Mac Studio continuation: issue #3

Repository: https://github.com/azlarry/nfl_agent_evals
Work item: https://github.com/azlarry/nfl_agent_evals/issues/3
Work branch: `fix/3-poc-acceptance`. The `studio` branch is an identical bootstrap
alias, not a separate implementation. No issue #3 candidate has been merged.

## Current state

Issue #1 / PR #2 are complete. The historical four-config matrix is preserved
under `reports/matrix-2026-12-08`; the later forecast-schema experiment improved
GPT-OSS direct multi-hop accuracy from 0/30 to 18/30. That result belongs to
`2ecbb1a`, not to the newer candidate. The latest live issue #3 acceptance/matrix
run has not been collected. Do not describe issue #3 as complete.

Issue #3 candidate changes are committed: separate safety-policy/unsafe metrics,
historical audit, shorter grounded citations, bounded phase repair, clarified
data semantics, eight generated design examples, and a gated full-matrix/judge
workflow. Before the Studio handoff, 157 tests and candidate CI passed.
The Studio setup adds provisioning/validation tests: 168 local tests pass.
Consult the latest CI for verification of the published candidate. Primary questions/configs/scoring remain unchanged except for
the separate design-acceptance examples and documented agent improvements.

Read `AGENTS.md`, `DESIGN_SPEC.md`, `dev_notes/poc_acceptance.md` and the issue
before continuing. Git identity is `larry.stallman` with GitHub's private
`62353121+azlarry@users.noreply.github.com` address. Never use Gmail/work email.
Hosted models and OpenTelemetry/OTLP are excluded.

## Setup files

`scripts/studio-start.sh` can run from a temporary bootstrap checkout. It derives
the destination as the executing user's home plus `Code/personal/nfl_agent_evals`.
An absolute `--path` selects an existing checkout elsewhere. Dry-run is default;
`--apply` clones or fast-forwards the work branch, preserving dirty/divergent
checkouts rather than resetting them. Apple Command Line Tools installation may
need the owner to finish Apple's installer and rerun the same script.

`scripts/studio.sh` checks native Apple Silicon and macOS 14+, then finds the
existing Ollama CLI (including the app bundle). It installs only missing uv,
GitHub CLI and Ollama through Homebrew; if needed, it runs Homebrew's official
installer, which may require interactive owner input. Existing tool versions
are not automatically upgraded. Homebrew is documented by
[uv](https://docs.astral.sh/uv/getting-started/installation/) and the
[Ollama formula](https://formulae.brew.sh/formula/ollama); macOS requirements are
in [Ollama's documentation](https://docs.ollama.com/macos).

It backs up local identity fields before changing them, verifies private commit
identity, runs locked Python 3.12/data setup and tests, and reuses a running
Ollama server or starts a temporary loopback server. Only a server started by the
script is stopped afterward. Existing models are never replaced just to update
their tags. Missing models are pulled from the configured tags:

- `llama3-groq-tool-use:8b`
- `gpt-oss:20b`

Platform validation requires at least 32 GiB RAM, estimates free space needed for
missing model downloads plus a reserve, checks context capacity for the configured
8,192-token context and advertised tool capability, and performs one bounded
16-token load probe per model. Models are unloaded after each probe. These are
transport/load checks, not NFL accuracy tests; GPT-OSS may spend the small token
budget on thinking. Remote/cloud model artifacts are rejected.

The local report is `reports/local/platform/validation.json`, backed up on
reruns. It records hardware, Python/Ollama versions, actual model digests and
comparison with the historical laptop artifacts. If a tag resolves to different
weights, it reports that fact; it does not silently call the experiments
identical or replace the installed artifact. New reports retain actual digests.
Dependencies and models may require substantial initial downloads.

## Continue after platform validation

Use `scripts/poc.sh` from the persistent checkout. The bootstrap's optional
`--run` starts it after setup; default setup does not start the long experiment.
The POC driver creates its own clean validation clone, validates the instrument,
then requires 8/8 design examples on GPT-OSS direct before the 648-trial matrix.
After the matrix it judges one full first repeat and prepares ten blind human
reviews. Failed acceptance attempts and low-quality configurations stay saved.

Locate POC output through `reports/local/poc/checkout.txt`; the validation clone
contains `reports/local/poc/ledger.json`, full reports and `human-review.md`.
These ignored local files are machine-local. The Studio starts a new run; it
does not assume laptop caches, virtual environments or uncommitted files exist.

Remaining work: run/inspect/freeze Studio evidence, obtain ten owner ratings,
compute judge agreement, verify repo description/topics/profile pin, refresh
README results, review final code/evidence and verify tested-tree equality on
main. Update issue #3 accurately; do not close it while any evidence is missing.
Record that hardware/runtime changed. Do not claim a speed improvement from
uncontrolled cross-machine latency comparisons.
