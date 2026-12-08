# Dynamic Component Ablation (n = 30 seeds, IEEE 30-bus, --no-llm)

`Full method` uses persistent per-trajectory recall, forecast envelope, stress-weighted margins, anomaly adaptation, and `use_hold=False` (default updated post-hoc after Phase 1 ablation; `With hold` retains calm-period holding as an ablation row). Two-sided paired Wilcoxon signed-rank `p`-values are computed against `Full method` and adjusted with Holm-Bonferroni.

## 1. Main Dynamic Ablation Table (30 seeds)

| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Over now (MW) | Total |ΔPg| (MW, mean ± std) | Redisp. steps (/14) | Recall hits (cos) | Mean cost ($/hr) | Mean / Med step (ms) | Full better | p raw | p (Holm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full method | 4.24 ± 2.45 | 1.83 | 0.00 | 257.8 ± 37.6 | 14.00 | 21.53 (0.99942) | 848.14 | 66.3 / 44.0 | - | - | - |
| Without recall | 4.13 ± 2.55 | 1.77 | 0.00 | 260.8 ± 42.6 | 14.00 | 0.00 (-) | 848.36 | 77.0 / 51.6 | 14/30 | 0.136 | 0.136 |
| With hold (calm-period hold) | 10.46 ± 3.10 | 2.17 | 0.00 | 254.8 ± 37.3 | 9.40 | 11.37 (0.99949) | 849.35 | 55.4 / 42.6 | 30/30 | 1.863e-09 | 1.118e-08 |
| Without forecast | 16.85 ± 11.91 | 3.07 | 0.00 | 188.6 ± 24.1 | 14.00 | 21.17 (0.99986) | 836.60 | 48.6 / 42.8 | 30/30 | 1.863e-09 | 1.118e-08 |
| Without stress-weighted margins (equal headroom) | 7.52 ± 5.39 | 3.87 | 0.00 | 238.2 ± 50.5 | 14.00 | 14.37 (0.99943) | 840.17 | 68.6 / 46.3 | 29/30 | 2.563e-06 | 1.025e-05 |
| Without stress-weighted margins (uniform 5%) | 3.04 ± 1.90 | 1.60 | 0.00 | 272.1 ± 28.3 | 14.00 | 25.07 (0.99942) | 856.29 | 57.4 / 40.3 | 7/30 | 0.0001305 | 0.0003914 |
| Without anomaly adaptation | 6.59 ± 6.28 | 2.17 | 0.00 | 230.7 ± 36.5 | 14.00 | 18.77 (0.99946) | 840.50 | 51.8 / 40.8 | 24/30 | 0.0001471 | 0.0003914 |

## 2. First-10-Seed Continuity Slice (seeds 0..9)

| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Recall hits (cos) | Mean cost ($/hr) | Full better | p raw vs Full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Full method | 4.09 ± 2.61 | 1.90 | 251.9 | 14.00 | 21.40 (0.99945) | 847.78 | - | - |
| Without recall | 4.09 ± 2.61 | 1.90 | 262.3 | 14.00 | 0.00 (-) | 847.13 | 4/10 | 0.7188 |
| With hold (calm-period hold) | 10.56 ± 2.56 | 2.20 | 250.1 | 9.50 | 11.30 (0.99948) | 848.58 | 10/10 | 0.001953 |
| Without forecast | 20.28 ± 15.24 | 3.00 | 192.2 | 14.00 | 21.20 (0.99986) | 838.04 | 10/10 | 0.001953 |
| Without stress-weighted margins (equal headroom) | 8.20 ± 6.72 | 4.10 | 228.1 | 14.00 | 14.70 (0.99947) | 840.31 | 10/10 | 0.001953 |
| Without stress-weighted margins (uniform 5%) | 3.34 ± 1.80 | 1.70 | 270.4 | 14.00 | 26.00 (0.99944) | 855.41 | 3/10 | 0.1289 |
| Without anomaly adaptation | 8.38 ± 8.13 | 2.30 | 226.4 | 14.00 | 19.00 (0.99948) | 841.26 | 10/10 | 0.001953 |

![ablation_dynamic](ablation_dynamic.png)
