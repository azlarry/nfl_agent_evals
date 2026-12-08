# Early connection check before broader experiments

Historical checkpoint: `053fe67` used the stricter rule below. The next live
check produced three correct answers and one false abstention. That demonstrated
that universal correctness was the wrong prerequisite for collecting comparison
data. Current policy is described in [runtime_readiness.md](runtime_readiness.md).

This checkpoint follows the separately committed failed-probe evidence and
native-protocol correction. It reduces the cost of the next validation attempt.

`scripts/experiments.py:92` first runs lookup-001 once for each of the four
configurations. All four must produce the correct structured answer with a
successful SQL call. A failure writes readiness diagnostics with stage=connection
and prevents both the 32-case probe and the full matrix.

Only after those pass does the existing eight-category probe run for all four
configurations. `scripts/smoke.sh:7` exits after these checks; it does not launch
the full matrix. The full experiment entry point additionally requires this
broader probe to pass before starting its three-repeat matrix. Hard-case wrong
values remain model-quality results; runtime/protocol failures block a long run.

The gate recognizes native-interface errors, malformed final schema/evidence,
timeouts, unknown function names and invalid arguments. Finalization cannot
execute a text tool request, just as it cannot execute native calls. A regression
case verifies this boundary without modifying database bytes.

The first two committed snapshots were tested in separate extracted directories
using their own checked-in source: the evidence checkpoint passed 82 tests and
the native-protocol checkpoint passed 100. The final snapshot adds the tighter
phase boundary and early connection gate. These tests use native API fixtures
and real MCP, not a real model; successful live validation is still pending.
