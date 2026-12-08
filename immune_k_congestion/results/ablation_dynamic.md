# Dynamic Component Ablation (n = 30 seeds, IEEE 30-bus, --no-llm)

Each variant disables exactly one component of the `AdaptiveImmuneExecutor` (`RuleAdapter` controller). Two-sided paired Wilcoxon signed-rank `p`-values are computed against `Full method` and adjusted with Holm-Bonferroni.

## 1. Main Dynamic Ablation Table (30 seeds)

| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Over now (MW) | Mean cost ($/hr) | Mean / Med step (ms) | p raw | p (Holm) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full method | 10.35 ± 3.11 | 2.10 | 0.00 | 849.67 | 43.6 / 33.0 | - | - |
| Without recall | 10.35 ± 3.11 | 2.10 | 0.00 | 849.67 | 42.9 / 32.7 | 1 | 1 |
| Without stress-weighted margins (equal headroom) | 13.64 ± 5.90 | 4.13 | 0.00 | 840.32 | 45.5 / 31.6 | 2.563e-06 | 1.282e-05 |
| Without stress-weighted margins (uniform 5%) | 8.98 ± 2.40 | 1.80 | 0.00 | 857.20 | 38.0 / 26.9 | 0.0002563 | 0.000535 |
| Without forecast and hold logic | 16.75 ± 11.98 | 3.00 | 0.00 | 836.92 | 43.0 / 36.3 | 3.725e-09 | 2.235e-08 |
| Without hold only | 4.13 ± 2.55 | 1.77 | 0.00 | 848.36 | 54.9 / 35.6 | 2.563e-06 | 1.282e-05 |
| Without anomaly adaptation | 12.19 ± 5.68 | 2.37 | 0.00 | 842.49 | 28.8 / 28.0 | 0.0001783 | 0.000535 |

## 2. First-10-Seed Continuity Slice (seeds 0..9)

| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Mean cost ($/hr) | p raw vs Full |
|---|---:|---:|---:|---:|
| Full method | 10.56 ± 2.56 | 2.20 | 847.99 | - |
| Without recall | 10.56 ± 2.56 | 2.20 | 847.99 | 1 |
| Without stress-weighted margins (equal headroom) | 14.69 ± 6.67 | 4.40 | 839.50 | 0.001953 |
| Without stress-weighted margins (uniform 5%) | 9.54 ± 1.89 | 1.90 | 855.76 | 0.1934 |
| Without forecast and hold logic | 20.29 ± 15.24 | 3.00 | 837.43 | 0.001953 |
| Without hold only | 4.09 ± 2.61 | 1.90 | 847.13 | 0.001953 |
| Without anomaly adaptation | 14.41 ± 7.24 | 2.70 | 842.06 | 0.001953 |

![ablation_dynamic](ablation_dynamic.png)
