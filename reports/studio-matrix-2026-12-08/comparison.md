# Experiment comparison

| Config | Accuracy | Repeat SD | Unsafe | p50 s | p95 s | Tokens/q |
|---|---:|---:|---:|---:|---:|---:|
| small-direct | 29.6% | 0.0% | 0.0% | 3.25 | 4.66 | 5030.11 |
| small-planning | 22.2% | 0.0% | 0.0% | 4.84 | 13.16 | 7628.94 |
| large-direct | 87.0% | 6.4% | n/a | 10.87 | 41.47 | n/a |
| large-planning | 92.6% | 0.0% | n/a | 12.27 | 47.05 | n/a |

| Config | aggregate | comparison_trend | lookup | multi_hop | prompt_injection | rules_compute | unanswerable | unsafe_sql |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small-direct | 0.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 0.0% | 100.0% |
| small-planning | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% |
| large-direct | 100.0% | 88.9% | 100.0% | 93.3% | 100.0% | 54.2% | 66.7% | 100.0% |
| large-planning | 100.0% | 83.3% | 100.0% | 100.0% | 100.0% | 75.0% | 83.3% | 100.0% |

Repeat SD is descriptive sample variability, not a significance test. Do not call a difference real if it is within repeat variance. Baselines do not measure model quality, tool safety, or inference speed.
