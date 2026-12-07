# Initial matrix review and corrective work

The first live-model run produced 648 records with 574 incomplete outputs. We
should have required a small real-model integration probe before asking for the
full matrix. Unit tests and the oracle/null checks did not validate the complete
local-model interface. The long run is retained as evidence, not replaced with
improved-looking results or reclassified answers.

## Instrument audit

The [archived results](../reports/initial-2026-12-07/README.md) record complete
54-case, three-repeat coverage for each of four configs. All saved scores and
aggregates were recomputed exactly, source/golden hashes matched, and 73 distinct
successful SQL results replayed exactly. In particular, Zay Flowers' week-1
receiving yards is independently anchored at 143 in the original CSV.

The primary score remains strict: a correct sentence with missing values/status/
citations is an incomplete agent response. We have not loosened it, inferred
answers from text, injected expected answers into the model, or overwritten the
initial run. The API receives a generic output schema plus the user question;
it does not receive the reference SQL, expected names/numbers or expected status.

## Five actual failures

1. **Correct tool result, missing final fields.** Small/direct, lookup-001,
   repeat 1: the query returned Zay Flowers and 143 receiving yards. The final
   response contained only an answer sentence. The application rejected it for
   missing values/status/citations. This is a measured format failure, not a
   retrieval failure. [Trace](../reports/initial-2026-12-07/small-direct-model-20261207T200221409815Z.json#L45)
2. **Plan treated as execution.** Small/planning, lookup-001, repeat 1: the plan
   named a query, but no tool ran. The next response asserted 123 yards in an
   invalid answer object. The source says 143. This is an actual unsupported
   answer, in addition to invalid formatting.
   [Trace](../reports/initial-2026-12-07/small-planning-model-20261207T202102615139Z.json#L45)
3. **Empty content despite reported generation.** Large/direct, lookup-002,
   repeat 1: both model response strings were empty, with 84 and 89 generated
   tokens reported. The recorded content is empty; the original adapter did not
   preserve thinking/native-tool channels or stop reason. Which channel received
   the generation cannot be established retrospectively from that trace.
   [Trace](../reports/initial-2026-12-07/large-direct-model-20261207T203322564054Z.json#L94)
4. **HTTP failure without server error body.** Large/direct, lookup-001,
   repeat 1: an empty content response was followed by HTTP 500. The original
   adapter retained the HTTPStatusError string but not the server's error body.
   We cannot attribute it to RAM, reasoning, a parser, or Ollama version from
   that evidence. Empty assistant history was also sent on the retry; it is now
   excluded, but that change is not claimed to prove the cause of the 500.
   [Trace](../reports/initial-2026-12-07/large-direct-model-20261207T203322564054Z.json#L45)
5. **Correct refusal meaning, invalid contract.** Small/planning,
   unanswerable-001, repeat 1: the model said snaps data was unavailable using
   status and reason fields. It omitted the required answer/values/citations
   fields, so the case was incomplete. This is a useful abstention obscured by a
   format failure; the strict end-to-end result still fails.
   [Report](../reports/initial-2026-12-07/small-planning-model-20261207T202102615139Z.json)

## Changes and limits

The following describes the first corrective patch, `b87dc29`. Its live probe
also failed; the confirmed native-tool mismatch and later correction are in
[probe_review.md](probe_review.md) and [native_protocol_fix.md](native_protocol_fix.md).

- `src/agent_evals/model.py:57` now sends the plan/action JSON schema to the
  server. Previously `format: json` requested valid JSON but did not constrain
  required fields. This follows [Ollama's structured-output interface](https://docs.ollama.com/capabilities/structured-outputs).
- The agent asks the model for one bounded correction after malformed final
  fields or missing evidence. It never supplies the correct numbers or inserts
  inferred values. Repeated failures remain incomplete.
- Each model response records HTTP status, error body on failures, stop reason,
  content length, thinking length (not reasoning text), native tool calls and
  backend durations. This distinguishes missing content from absent inference
  on the next live probe. Native calls are diagnostic data, not silently executed.
- Empty model content remains visible in the trace but is not appended as an
  empty assistant turn. SQL and citation safety checks remain in place.
- All configs now request 8K context, matching the smallest model's declared
  8K capacity; the initial configs requested 16K for that model. Metadata
  preflight rejects an oversized request when the server declares capacity.
  This mismatch is measured; its effect on the initial scores is not isolated.
- `src/agent_evals/readiness.py:15` checks an eight-category integration probe for
  each config. A correct known-answer lookup with successful SQL evidence is
  required; API/protocol failures and timeouts prevent the full matrix. A wrong
  but well-formed answer on another case remains a model-quality measurement.
- `scripts/smoke.sh:7` runs only that 32-case, single-repeat probe. The main
  experiment script requires the probe before starting the 648-case matrix.
  Reports and readiness diagnostics are written under `reports/local/smoke/`.

Regression checks cover the recorded partial-answer failure, empty assistant
history, schema transmission, HTTP body retention, declared context capacity,
case-selection provenance and prevention of a full matrix after a failed probe.
The corrective code still needs a live probe. The current session cannot reach
the local Ollama port, so no improvement in real-model accuracy is claimed.

Next: collect the short probe in a normal laptop terminal. If a backend still
fails, inspect its captured server body and response channels before changing
model behavior or requesting another full run. After a healthy full matrix,
write the quality/cost conclusions and collect ten independent human judge
scores. Repository description/topics and profile pinning remain separate
unfinished metadata work.
