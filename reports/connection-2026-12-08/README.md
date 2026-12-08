# Native connection check: three correct answers, one false abstention

These four one-case live reports ran code `053fe67` with a clean working tree.
The old gate required all four configurations to pass, so it stopped before
the category probe. The original readiness.json still records that decision.

| Config | Correct | Successful SQL calls | Result |
|---|---:|---:|---|
| small-direct | 0/1 | 0 | Incorrect cannot_answer |
| small-planning | 1/1 | 1 | Zay Flowers, 143 receiving yards |
| large-direct | 1/1 | 1 | Zay Flowers, 143 receiving yards |
| large-planning | 1/1 | 1 | Zay Flowers, 143 receiving yards |

All four saved scores and aggregates were recomputed; the three successful SQL
results were replayed. Original file bytes are protected by validation.json
hashes. The small/direct score remains zero. Its draft said it could not fetch
external data, despite the local tools, and it made no call. Both native model
runtimes have a successful end-to-end example; the two small-model configurations
differ in planning, not backend access. One case does not establish a general
planning benefit or overall model accuracy.

The original gate confused universal answer correctness with runtime capability.
`revised_gate_assessment.json` is explicitly an offline policy assessment of these
same records, not a new live run or a rescore. It retains the quality failure and
identifies the same-runtime configuration that demonstrated capability. A later
code checkpoint changes the gate; these source reports are not edited.
