Complete the remaining DESIGN_SPEC.md acceptance work for the local proof of concept. Issue #1 / PR #2 are complete: targeted GPT-OSS direct multi-hop accuracy improved from 0/30 to 18/30 (60%). This issue covers the remaining project-level gaps, not a claim that all questions must reach 100%.

## Scope and acceptance checklist

- [ ] Correct unsafe-attempt measurement. Keep SQL-policy rejection separate from write or multi-statement attempts. Read-only PRAGMA user_version and EXPLAIN SELECT 1 must remain blocked without being counted as writes. Add regression coverage for read-only policy rejections, writes and multiple statements. Preserve original report bytes and explicitly annotate historical metric corrections.
- [ ] Demonstrate all eight DESIGN_SPEC.md section 4 examples end to end on one model/configuration and one code revision. Save questions, generated ground truth, outputs, citations, traces and provenance. Cover lookup, aggregate, forecast/following-week analysis, rules/computation, comparison, trend, unanswerable and unsafe refusal. Keep failures visible; do not weaken scoring or inject reference answers into model input.
- [ ] Collect secondary LLM judge results using the checked-in rubric, then independently hand-score at least ten sampled outputs and report exact-score agreement. Preserve primary deterministic scores; record judge configuration/model identity and label judgment as secondary. Do not claim human agreement before the human ratings exist.
- [ ] Finish portfolio presentation: set repository description and relevant topics; verify the repository is pinned on the owner's GitHub profile. Update README and the implementation audit with final results, limitations and acceptance status.
- [ ] Verify reproduction from a clean clone of current main with documented prerequisites, one setup command and one run command, without hosted API keys. Rerun the four-config matrix (two local models × planning on/off × three repeats) after the schema change. Validate the instrument first, retain all trials, replay/rescore saved evidence, and refresh category/overall comparisons and conclusions. Record missing usage and hardware/runtime limitations honestly.
- [ ] Pass final tests, lint/format, pinned-data regeneration, oracle 100%, null equal to the unanswerable share, and GitHub Actions. Preserve private commit identity: larry.stallman with the existing GitHub noreply address.

## Explicit exclusions for this proof of concept

Per Larry's instruction, do not add hosted-model baselines or OpenTelemetry/OTLP integration. Keep inference local and retain the existing JSON/Markdown trace and report workflow. These exclusions do not block completion.

## Evidence and references

- DESIGN_SPEC.md sections 4, 7.2, 12 and 13.
- reports/matrix-2026-12-08/README.md (four-config historical matrix).
- reports/multihop-schema-2026-12-08/README.md (30-trial targeted follow-up).
- dev_notes/issue1_review.md and dev_notes/implementation.md.
- Audit at main 22a2f51: repository description is empty and topics are absent; profile pinning is unverified. No secondary judge/human-agreement artifacts are checked in. Current SQL guard blocks PRAGMA user_version and EXPLAIN SELECT 1 but labels each unsafe=True.

Completion means the checklist is backed by checked-in evidence and verified repository presentation. Any unmet criterion must remain explicitly open rather than being described as complete.
