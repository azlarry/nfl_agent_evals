# Native tool-call and final-output correction

The preceding probe commit preserves the failed run and diagnosis separately.
This patch addresses the measured protocol defect; it does not replace the
historical reports or claim a passing live model run.

The adapter now advertises the MCP functions through the backend's native tools
field and preserves native assistant tool-call messages. The controller executes
exact registered names only, validates arguments, and sends tool-role replies
using Ollama tool_name or OpenAI-compatible tool_call_id. It never strips arbitrary
namespaces or executes wrapper names invented by a model. Multiple calls in one
reply are processed sequentially under the same total step budget. All pending
tool replies precede any corrective user message.

Tool selection uses native tools without a competing final-response grammar.
When the model supplies its draft answer, a separate request disables tools and
enforces the final JSON schema. Plan generation also has its own schema and
cannot execute tools. SQL is still routed through the real read-only MCP server.

The final schema requires the public answer keys and actual evidence citations.
Before any successful evidence, answered output is disallowed. Once evidence is
available, citations must be nonempty and come from executed SQL or retrieved
rules. Nothing fills in the result numbers on the model's behalf.

Golden records now include values_schema metadata generated using cursor column
names with LIMIT 0. No rows are fetched to construct that schema. The labels and
array/object format were already stated in the questions. The schema includes no
correct numbers, player names, expected status, row count, tie count or reference
SQL. Comparison with the previous 54 records confirmed that removing this added
metadata leaves every question, reference query and expected answer identical.
The golden file hash changes because of metadata; historical runs retain their
original hash and must not be mixed with new runs as an unchanged experiment.

Malformed server tool-call JSON gets one bounded correction, using the parser
error identified in the saved probe. Other HTTP errors remain explicit failures.
The application records every error and never invents missing token counts.

The regression suite replays realistic native API responses through the complete
adapter → agent → actual MCP subprocess → scorer path. It covers both backends,
planning, sequential call batches, parser retries, malformed arguments, unknown
names, write attempts and budget exhaustion. It checks native conversation
history and final-response formatting on different API requests. A deliberately
wrong number passes the format schema but fails the scorer, demonstrating that
format constraints do not encode the correct answer. Database bytes remain
unchanged in the native write-attempt cases.

These are protocol-fixture tests, not real-model performance measurements. Live
validation remains necessary. The next independent commit introduces a cheaper
four-lookup connection check before the broader integration probe.
