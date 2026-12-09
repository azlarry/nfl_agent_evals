# Repository instructions

Read `dev_notes/mac_studio_handoff.md` before continuing issue #3 on another
machine. The current candidate branch is `fix/3-poc-acceptance`; `studio` is
only a bootstrap alias pointing to the same published candidate.

- When committing for Larry, use `larry.stallman` and
  `62353121+azlarry@users.noreply.github.com` for author and committer. Set
  identity locally; never use a personal Gmail or employer address, or change
  global Git settings. Check effective identity before committing.
- Preserve coherent incremental commits, original timestamps and original
  report bytes. Do not rewrite history or retrofit measurements onto new code.
- Keep the fixed source snapshot, generated ground truth and deterministic
  scoring. Never feed reference SQL/answers into model context or weaken scoring
  to make an acceptance test pass. Public output-shape metadata is permitted.
- Hosted-model baselines and OpenTelemetry/OTLP are excluded from this proof of
  concept. Use the configured local models; more RAM does not select new models.
- Record code, dataset, model digests and hardware/runtime provenance. Never
  merge laptop and Studio latency samples as one controlled benchmark.
- Judge scores are secondary. Ten independent human ratings must come from the
  owner; do not fabricate them, mark missing ratings complete, or replace them
  with another model's judgment.
- Issue #3 remains open until every checklist item has evidence. Tests passing
  alone do not prove eight-example acceptance or final experiment completion.
- Implement authorized work without asking whether to continue. Do not create
  additional issues or PRs unless asked. Preserve user changes; no destructive
  resets, forced pushes or automatic stashing.
- User-facing terminal commands must name the machine, use absolute paths and
  fit under 80 characters without continuations, placeholders or prior shell
  state. Deliver scripts for multi-step work; default to dry-run and require
  `--apply`. Back up before writes, verify afterward, and test failure paths.
- Never display credential files, tokens, passwords or keys. Report names,
  counts and authentication verdicts. Do not copy credentials into handoff docs.
- Run the relevant tests, Ruff lint/format and oracle/null checks before
  publishing code. Bootstrap changes need simulated fresh-machine and failure
  checks. Keep known failures visible in reports and acceptance status.

The application uses actual MCP stdio tools and a bounded agent loop. SQL uses
parser validation, a SQLite authorizer and read-only access; do not loosen those
controls while improving answer quality. Details and run stages are in
`dev_notes/poc_acceptance.md`.
