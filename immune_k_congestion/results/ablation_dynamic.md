# Dynamic Component Ablation (n = 30 seeds, IEEE 30-bus, --no-llm)

Each variant disables exactly one component of the `AdaptiveImmuneExecutor` (`RuleAdapter` controller). Two-sided paired Wilcoxon signed-rank `p`-values are computed against `Full method` and adjusted with Holm-Bonferroni.

## 1. Main Dynamic Ablation Table (30 seeds)

| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Over now (MW) | Total |ΔPg| (MW, mean ± std) | Redisp. steps (/14) | Mean cost ($/hr) | Mean / Med step (ms) | p raw | p (Holm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full method | 10.35 ± 3.11 | 2.10 | 0.00 | 257.8 ± 42.6 | 9.40 | 849.67 | 130.1 / 99.0 | - | - |
| Without recall | 10.35 ± 3.11 | 2.10 | 0.00 | 257.8 ± 42.6 | 9.40 | 849.67 | 124.2 / 93.3 | 1 | 1 |
| Without stress-weighted margins (equal headroom) | 13.64 ± 5.90 | 4.13 | 0.00 | 241.5 ± 54.8 | 10.03 | 840.32 | 125.7 / 98.1 | 2.563e-06 | 1.282e-05 |
| Without stress-weighted margins (uniform 5%) | 8.98 ± 2.40 | 1.80 | 0.00 | 256.5 ± 32.5 | 7.77 | 857.20 | 105.4 / 67.6 | 0.0002563 | 0.000535 |
| Without forecast and hold logic | 16.75 ± 11.98 | 3.00 | 0.00 | 191.6 ± 34.8 | 14.00 | 836.92 | 130.8 / 108.7 | 3.725e-09 | 2.235e-08 |
| Without hold only | 4.13 ± 2.55 | 1.77 | 0.00 | 260.8 ± 42.6 | 14.00 | 848.36 | 169.8 / 109.0 | 2.563e-06 | 1.282e-05 |
| Without anomaly adaptation | 12.19 ± 5.68 | 2.37 | 0.00 | 220.3 ± 28.8 | 8.37 | 842.49 | 89.9 / 89.9 | 0.0001783 | 0.000535 |

## 2. First-10-Seed Continuity Slice (seeds 0..9)

| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | p raw vs Full |
|---|---:|---:|---:|---:|---:|---:|
| Full method | 10.56 ± 2.56 | 2.20 | 260.4 | 9.50 | 847.99 | - |
| Without recall | 10.56 ± 2.56 | 2.20 | 260.4 | 9.50 | 847.99 | 1 |
| Without stress-weighted margins (equal headroom) | 14.69 ± 6.67 | 4.40 | 238.0 | 10.00 | 839.50 | 0.001953 |
| Without stress-weighted margins (uniform 5%) | 9.54 ± 1.89 | 1.90 | 258.5 | 7.70 | 855.76 | 0.1934 |
| Without forecast and hold logic | 20.29 ± 15.24 | 3.00 | 202.5 | 14.00 | 837.43 | 0.001953 |
| Without hold only | 4.09 ± 2.61 | 1.90 | 262.3 | 14.00 | 847.13 | 0.001953 |
| Without anomaly adaptation | 14.41 ± 7.24 | 2.70 | 219.9 | 8.80 | 842.06 | 0.001953 |

![ablation_dynamic](ablation_dynamic.png)
