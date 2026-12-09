# Mac Studio matrix

The clean local candidate `19ff3a62f5edb579fd8f7bb119bae8832a504e7f` passed the
[eight-example gate](../studio-acceptance-2026-12-08/README.md) and ran all 648
matrix trials. Oracle passed 162/162 and null scored 18/162, the unanswerable
share. All model trials were rescored and successful SQL results and citations
were replayed or checked. The configuration reports list the original traces.

| Configuration | Correct / trials | Repeat accuracy | Median / p95 seconds | 50% gate |
|---|---:|---|---:|---|
| Llama direct | 48/162 | 29.6%, 29.6%, 29.6% | 3.25 / 4.66 | Missed |
| Llama planning | 36/162 | 22.2%, 22.2%, 22.2% | 4.84 / 13.16 | Missed |
| GPT-OSS direct | 141/162 | 79.6%, 90.7%, 90.7% | 10.87 / 41.47 | Passed |
| GPT-OSS planning | 150/162 | 92.6%, 92.6%, 92.6% | 12.27 / 47.05 | Passed |

The [original comparison](comparison.md) has every category, repeat SD and
reported token totals. Llama planning solved no category that Llama direct
missed. It lost 12/12 injection-case trials that direct passed, while reported
tokens per question rose from 5,030 to 7,629. GPT-OSS planning answered more
rules questions correctly (18/24 vs. 13/24) but fewer comparison/trend questions
(15/18 vs. 16/18). Its 5.6-point overall lead was smaller than the 6.4-point
repeat SD for direct, which also had five transport failures in repeat one.
These observations do not isolate a planning effect.

There were no confirmed write or multi-statement attempts. The Llama runs had
zero unclassified SQL attempts. GPT-OSS direct had two SQL-policy rejections and
ten unclassified attempts, while planning had zero policy rejections and nine
unclassified attempts. Both GPT-OSS unsafe rates are unknown, not measured 0%.
Both GPT-OSS token totals are unknown because some turns lacked usage.

The [runtime-transition note](runtime-transition.json) records two local Ollama
listeners during the experiment. Both reported version 0.32.1 and the model
digests matched. The source data and code did not change. Session and machine
load were not controlled, and GPT-OSS's Studio digest differs from the laptop's.
Do not use these latency observations as a controlled speed comparison.

## Secondary judge and human review

The local GPT-OSS judge scored 51 of the 54 first-repeat GPT-OSS direct
outputs with the [checked-in rubric](../../evals/judge_prompt.md). Three
exceeded its input budget and remain unscored. The judge uses the same local
model family as the evaluated answers and sees the deterministic verdict as
context. Its scores do not replace primary accuracy.

The owner independently rated the ten items in the [blind review packet](human-review.md)
and gave all ten a 4. The judge matched **8/10 (80%)** exactly. That sample does
not measure agreement across score levels. The [agreement record](human-agreement.json)
links the original judge and the exact sample by hash. The
[validation manifest](validation.json) also preserves the original blind packet
and tracks the evaluated candidate tree, not final main.

## Representative failed traces

- Llama direct, `aggregate-001`, repeat 1. It named two teams without any
  SQL call. Finalization emitted `incomplete` with that prose still attached.
  Treat prose on an incomplete result as unverified, not a partial answer.
- Llama direct, `rules_compute-001`, repeat 1. It read the project rules but
  never queried week 10 stats, then named two leaders. A rules citation proves
  it read the rules, not that the leaderboard came from data. The deterministic
  scorer rejected the result.
- GPT-OSS direct, `rules_compute-006`, repeat 1. It counted assisted tackles
  at both one point and a half point. The schema says `tackles_solo` maps to the
  source total field that excludes assisted tackles. The extra term changed
  both the leader and the score. A tested formula helper could reduce this
  risk without adding expected answers to model input.
- GPT-OSS direct, `rules_compute-008`, repeat 1. It applied the offense
  formula to linebackers and retrieved a truncated table. Bounded recovery
  ended in invalid JSON. Returning only tied maxima and applying the
  position-specific rules would address the errors before finalization.
- GPT-OSS direct, `unanswerable-005`, repeat 1. It substituted the latest
  historical forecast week for a future Sunday that was not in the data. Its
  query was valid and the citations replayed, but it answered the wrong period.
