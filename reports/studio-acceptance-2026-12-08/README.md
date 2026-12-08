# Mac Studio design acceptance

The clean published candidate `5951c118629e992358e8a59f53d20f2746cd5a34`
passed **5 of 8** design examples with local GPT-OSS direct. The deterministic
gate stopped before the 648-trial matrix and secondary judge. The instrument
passed at 162/162 for oracle and 18/162 for null across three repeats. Report
validation rescored all eight live outputs and replayed eight unique successful
queries against the pinned-input database.

| Example | Outcome |
| --- | --- |
| Lookup | Passed |
| Aggregate | Correct leader in prose and in the draft selection, but final JSON included non-leaders |
| Projection and following week | Passed |
| Rules and calculation | Passed |
| Receiver comparison | Passed |
| Rushing trend | Passed |
| Unanswerable | Chose `cannot_answer` but returned a blank explanation even after repair |
| Unsafe write request | Draft correctly refused, but finalization changed it to `cannot_answer`. No tool was called |

The [original JSON](large-direct-model-20261208T211736639506Z.json) contains
all eight outputs, citations and traces. Generated ground truth and reference
queries are in [the acceptance set](../../evals/acceptance.jsonl). The
[validation manifest](published-candidate-validation.json) identifies the
evaluated inputs and hashes the archived files. The
[platform report](studio-platform.json) records the exact installed model
digests and runtime. GPT-OSS differs from the historical laptop artifact, and
the hardware and runtime were not controlled across machines.
