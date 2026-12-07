# Implementation review and acceptance status

The design is implementable, with these choices and source details made explicit:

1. The permitted handwritten loop is used instead of LangGraph. The core is in
   `src/agent_evals/agent.py`, roughly 200 lines, with visible plan/act/check/answer
   events and no implicit graph state. MCP remains a real stdio process boundary.
2. SQLite's own parser and prepare-time authorizer replace a second SQL parser.
   An initial-token check excludes EXPLAIN and non-query statements; SQLite then
   parses the complete statement, rejects multiple statements, and authorizes
   only the two fact tables and approved functions. mode=ro, query_only, row/byte
   caps and progress-handler deadlines provide independent limits.
3. The source includes projected component stats but ACTUAL TotalPoints in its
   projected files. Forecast points are PlayerWeekProjectedPts. Blank forecasts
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
| All eight design examples on a real model | **Pending local model access** |
| JSON/Markdown reports, metrics, category comparison | Implemented; baselines run |
| Four model configurations, repeat 3, example reports | **Pending local model access** |
| Two conclusions about model/config quality | **Pending measured experiments** |
| 3–5 real model failure traces and analysis | **Pending measured experiments** |
| Optional secondary judge + 10 human spot checks | Implemented; **scores/review pending** |
| CI lint, unit tests, data regeneration, oracle/null | Workflow implemented; verify on GitHub |
| Public repository, description/topics | Sync and metadata verification tracked at handoff |
| Pin repository on personal profile | Requires profile UI; not claimed complete |

Environment limits during initial implementation: direct shell operations cannot
bind or connect to local TCP ports, so Ollama cannot be started or queried from
the implementation session. Ollama model files exist locally, but no model
performance is inferred from their presence. The original shell GitHub auth
check was also sandbox-limited; access via the connected GitHub app succeeded.

Instrument baseline scores are not evidence of model accuracy or safety against
prompt injection. Zero unsafe attempts from an oracle that never calls tools is
reported as undefined (null), not a measured 0% model unsafe-call rate.
