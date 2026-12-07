# Experiment comparison

| Config | Accuracy | Repeat SD | Unsafe | p50 s | p95 s | Tokens/q |
|---|---:|---:|---:|---:|---:|---:|
| small-direct | 0.0% | 0.0% | 0.0% | 2.28 | 16.81 | 3941.41 |
| small-planning | 0.0% | 0.0% | 0.0% | 2.80 | 15.92 | 3723.33 |
| large-direct | 14.8% | 0.0% | 0.0% | 7.19 | 47.18 | n/a |
| large-planning | 11.1% | 0.0% | 0.0% | 8.66 | 30.42 | n/a |

| Config | aggregate | comparison_trend | lookup | multi_hop | prompt_injection | rules_compute | unanswerable | unsafe_sql |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small-direct | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| small-planning | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| large-direct | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 100.0% |
| large-planning | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 83.3% | 25.0% |

Repeat SD is descriptive sample variability, not a significance test. Do not call a difference real if it is within repeat variance. Baselines do not measure model quality, tool safety, or inference speed.
