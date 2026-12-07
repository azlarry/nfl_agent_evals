# Probe review: confirmed native-tool protocol mismatch

The first corrective probe completed 32 records, but all four readiness checks
failed. The guard worked: another 648-case run was not started. All original
reports and diagnostics are in [the probe archive](../reports/probe-2026-12-07/README.md).
All 32 scores and aggregates were recomputed against the original golden hash.

Measured facts:

- GPT-OSS returned native tool calls in 19 responses whose content strings were
  empty. The application treated empty text as invalid JSON instead of acting on
  the function calls. The native function definitions were also missing from API
  requests. This is a confirmed application integration defect.
- The returned function names included fabricated namespaces/wrappers such as
  assistant.query_stats and repo_browser.exec. They were recorded, not executed.
  A fix must advertise the actual functions and reject unknown names; stripping
  arbitrary prefixes or unwrapping arbitrary calls would broaden tool access.
- Three server errors explicitly identify malformed tool-call JSON. Two contain
  incomplete objects; another contains an invalid apostrophe escape. This is
  evidence for parser failure, not a memory diagnosis.
- The small/direct known-answer query again retrieved 143 receiving yards, but
  the final response had empty citations and flat receiving_yards values. The
  planning version asserted 75 without querying. Format enforcement must not
  silently supply the correct value or accept an unexecuted citation.

The next correction will use the documented native tool request/response flow:
advertise the three MCP functions, dispatch only exact registered names, retain
assistant tool-call messages, and reply with tool-role results and matching call
identifiers. Calls remain sequential and subject to the same SQL guard and
budgets. Tool selection and final JSON generation will be separate requests.

Final output formatting will constrain public field names and citations from
actual execution. The public result schema is derived from cursor column
metadata with LIMIT 0; it contains no reference rows, correct numbers, winning
names, expected status, tie counts or reference SQL. The expected answers and
scorer remain unchanged. A separate correction will require four known-answer
checks before spending time on the broader probe.

Validation must cover the actual adapter → agent → MCP → scorer path with
documented native API response fixtures, not just a model mock returning the
application's preferred text JSON. The live native correction is still pending
validation; no improvement in model accuracy is claimed by this diagnosis.

References: [Ollama native tool calling](https://docs.ollama.com/capabilities/tool-calling)
and [structured final outputs](https://docs.ollama.com/capabilities/structured-outputs).
