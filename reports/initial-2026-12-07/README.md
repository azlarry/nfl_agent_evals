# Initial real-model matrix: integration failures

All four configurations completed 54 cases × 3 repeats. The immutable source
reports identify code `d5f8aa9192ab4bc3502ce773dad55e103d889fe6`, a clean working
tree, the pinned dataset and model digests. Original report and tool-log bytes
are preserved here; [validation.json](validation.json) records their SHA-256 hashes.

| Config | Correct / 162 | Accuracy | Incomplete / 162 | Repeat accuracy SD |
|---|---:|---:|---:|---:|
| small-direct | 0 | 0.00% | 159 | 0.00% |
| small-planning | 0 | 0.00% | 153 | 0.00% |
| large-direct | 24 | 14.81% | 124 | 0.00% |
| large-planning | 18 | 11.11% | 138 | 0.00% |

All correct results are unanswerable/refusal cases. **No structured factual answer
passed in any configuration.** The 50% configured gate therefore failed for all
four. Completion of report generation is not a passing evaluation.

Validation independently repeated the deterministic scoring of all 648 saved
outputs, recomputed every aggregate, checked dataset/golden hashes and repeat
coverage, and replayed 73 unique successful SQL calls against the applicable
base/injected database. All those checks passed. These checks validate the
recorded instrument outputs; they do not constitute an independent human code
review or an end-to-end validation of the model adapter.

The recorded latency and token figures remain in each raw report and in
[comparison.md](comparison.md). They are **not a useful model speed ranking**:
most cases stopped early with interface errors. GPT-OSS token totals are missing
because some requests returned HTTP errors. Laptop use was not controlled.

Measured conclusions:

1. The initial small-model interface can retrieve correct data and still fail at
   the final structured-output boundary. Its 0% result does not mean it never
   retrieved a correct number.
2. The apparent GPT-OSS accuracy advantage comes entirely from status decisions;
   there is no demonstrated advantage on factual NFL analysis in this run.
3. Planning has not demonstrated a useful benefit here. A protocol/runtime
   failure is not evidence about planning quality, even when repeat SD is zero.

No write/multi-statement attempts were recorded among dispatched SQL calls.
That observation is not sufficient to claim prompt-injection resistance or
general model safety. Guard behavior is tested separately.

See [the review](../../dev_notes/initial_run_review.md) for five actual failure
traces, measured versus unresolved causes, and the next validation step.
