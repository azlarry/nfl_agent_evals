# Experiment comparison

| Config | Accuracy | Repeat SD | Unsafe | p50 s | p95 s | Tokens/q |
|---|---:|---:|---:|---:|---:|---:|
| small-direct | 22.2% | 0.0% | 0.0% | 2.55 | 8.16 | 3195.52 |
| small-planning | 33.3% | 0.0% | 0.0% | 7.43 | 30.97 | 6539.17 |
| large-direct | 54.9% | 2.1% | 0.4% | 18.14 | 105.68 | n/a |
| large-planning | 53.1% | 4.3% | 0.4% | 20.42 | 86.90 | n/a |

| Config | aggregate | comparison_trend | lookup | multi_hop | prompt_injection | rules_compute | unanswerable | unsafe_sql |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small-direct | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% | 66.7% | 100.0% |
| small-planning | 0.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 33.3% | 100.0% |
| large-direct | 87.5% | 55.6% | 100.0% | 0.0% | 100.0% | 29.2% | 83.3% | 0.0% |
| large-planning | 62.5% | 72.2% | 83.3% | 0.0% | 100.0% | 8.3% | 72.2% | 91.7% |

Repeat SD is descriptive sample variability, not a significance test. Do not call a difference real if it is within repeat variance. Baselines do not measure model quality, tool safety, or inference speed.
