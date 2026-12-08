The corrected December 8 matrix scored 0% on all ten multi-hop cases across
four configurations. Inspected GPT-OSS traces query weekly_stats.projected_points,
which is NULL in every actuals row, instead of joining weekly_projections.
The schema currently starts by saying both tables have the same columns.

Implement and measure the smallest intervention first: clarify actual versus
forecast column applicability, source-points semantics, join keys and
following-week identity lookup in the MCP schema. Keep model settings, agent
behavior, questions, expected answers and scoring unchanged so this experiment
isolates schema guidance.

Deliverables:

- Update generated schema and generator consistently, without reference answers
  or case-specific SQL in model input.
- Check the schema guidance against actual database contents.
- Provide an executable, dry-run-by-default laptop script for GPT-OSS direct:
  all ten multi-hop questions, three repeats, complete traces/provenance and a
  comparison against the same subset of the preserved baseline.
- Validate saved scores and successful SQL results; retain historical evidence
  unchanged and document improvement and remaining failures.
- After local model validation, create a draft PR, review code and evidence,
  address findings, pass CI and merge with the private commit identity.

If guidance alone does not produce a useful improvement, retain the measurement
and investigate bounded recovery as a separately identified intervention.

Baseline: reports/matrix-2026-12-08/README.md and dev_notes/matrix_review.md
at commit 866971b.
