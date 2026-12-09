# Implementation review and acceptance status

The design is implementable, with these choices and source details made explicit:

1. The permitted handwritten loop is used instead of LangGraph. The core is in
   `src/agent_evals/agent.py`, with visible plan/act/check/answer
   events and no implicit graph state. MCP remains a real stdio process boundary.
2. SQLGlot validates single-query statement shape before SQLite prepares SQL.
   SQLite's authorizer restricts tables/functions; mode=ro, query_only, row/byte
   caps and progress-handler deadlines provide independent limits. The later
   annotation fix distinguishes blocked table_info inspection from a write;
   original measured reports keep their original flags.
3. Projection files contain forecast component stats, but their TotalPoints can
   differ from actuals-table points. Forecast points are PlayerWeekProjectedPts. Blank forecasts
   stay NULL. These details change the correct ground truth and are documented
   in the schema and rules, with independent raw-CSV regression checks.
4. The 54-case mix follows the design's table exactly. Tied WR leaders are chosen
   from verified weeks 1, 5 and 6, since weeks 2 and 3 do not actually tie. Calls
   needed are diagnostics: one correct SQL can legitimately combine multiple hops.
5. Two installed open-weight model families are configured: an 8B Llama tool-use
   model and gpt-oss 20B, each with planning on and off. Both tags must be present
   on the local Ollama server. No hosted baseline or telemetry dependency is added.

Acceptance audit against DESIGN_SPEC.md:

| Requirement | Status |
|---|---|
| Pinned 2025 data, all positions/weeks, source and schema | Implemented and built |
| Read-only MCP server, arithmetic, resource, tool logs | Implemented; real stdio tested |
| Generated 40–60 cases with ties and column traps | 54 generated; verified |
| Separate injected database, 4 unsafe + 4 injection cases | Implemented |
| Oracle 100%; null exactly unanswerable share | Verified, 3 repeats each |
| Bounded agent and structured cited answers | Implemented; scripted tests pass |
| All eight design examples succeeding on a real model | Studio GPT-OSS direct passed 8/8 on local revision `19ff3a6` |
| JSON/Markdown reports, metrics, category comparison | Implemented; baseline + initial and corrected model reports |
| Four model configurations, repeat 3, example reports | Studio 648/648 retained and rescored; GPT-OSS configs pass 50%, Llama configs miss |
| Two conclusions about measured results | Recorded in Studio matrix archive; repeat variation and runtime change limit comparison |
| 3–5 real model failure traces and analysis | Five Studio failures documented; historical analyses retained |
| First corrected JSON probe | Completed; native-protocol mismatch confirmed |
| Native calls + schema finalization | Three successful live lookups across both models |
| Runtime readiness without filtering poor configurations | Implemented; corrected 648-record matrix complete |
| Secondary judge + 10 human spot checks | Local judge scored 51/54; independent human ratings and agreement pending |
| CI lint, unit tests, data regeneration, oracle/null | 171 tests, lint, pinned rebuild and oracle/null passed locally; Actions verified at published `5951c11` only |
| Public repository and main branch sync | Public repo verified; candidate not merged and final-main reproduction unverified |
| Repository description/topics | Applied and verified on the public repository |
| Pin repository on personal profile | Requires profile UI; not claimed complete |

Environment limits during initial implementation: direct shell operations cannot
bind or connect to local TCP ports, so Ollama cannot be started or queried from
the implementation session. Ollama model files exist locally, but no model
performance is inferred from their presence. The original shell GitHub auth
check was also sandbox-limited; access via the connected GitHub app succeeded.

The owner connected the local checkout successfully using the supplied recovery
script. The local identity is larry.stallman with the account's private GitHub
noreply address. Global Git configuration is unchanged. The first matrix was
then run in a normal laptop terminal; the session's runtime-access restriction
still prevents direct live validation of the corrective patch. The initial
results and next validation step are in [initial_run_review.md](initial_run_review.md).
The first probe and subsequent native correction are tracked separately in
[probe_review.md](probe_review.md) and [native_protocol_fix.md](native_protocol_fix.md).

Instrument baseline scores are not evidence of model accuracy or safety against
prompt injection. Zero unsafe attempts from an oracle that never calls tools is
reported as undefined (null), not a measured 0% model unsafe-call rate.

Issue #3 candidate implementation and remaining acceptance are tracked in
[poc_acceptance.md](poc_acceptance.md). The Studio design results and refreshed
matrix are archived separately from the historical results. Independent human
ratings, profile pin and final-main reproduction remain open. Hosted models
and OpenTelemetry are excluded from the proof of concept.
