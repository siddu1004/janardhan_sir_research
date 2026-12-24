# SHELM v3 — case30, test_real: thresholds on seeds 240-249, scored on 500-509 (n = 10)

Synthetic case30 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.146 +/- 0.024 | 0.336 | 2.9 | 1.34 | 0.156 | 0.163 | 0.098 | 0.029 |
| Heart 1 h | 0.848 +/- 0.041 | 0.896 | 43.8 | 2.25 | 0.902 | 0.904 | 0.887 | 0.225 |
| Heart multi-horizon | 0.834 +/- 0.040 | 0.891 | 41.8 | 2.03 | 0.888 | 0.891 | 0.865 | 0.225 |
| Heart multi-horizon + per-line | 0.843 +/- 0.050 | 0.899 | 43.0 | 2.34 | 0.900 | 0.903 | 0.872 | 0.216 |
| SHELM (global) | 0.867 +/- 0.035 | 0.905 | 45.0 | 2.76 | 0.923 | 0.924 | 0.910 | 0.225 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.858 +/- 0.037 | 0.901 | 44.1 | 2.64 | 0.914 | 0.914 | 0.917 | 0.225 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.858 +/- 0.037 | 0.901 | 44.1 | 2.64 | 0.914 | 0.914 | 0.917 | 0.225 |

*Pooled over seeds. Episodes: rhythm 1095, heatwave 133, topology 102 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.076 (FA 0.72) | 0.146 (FA 1.34) | 0.309 (FA 2.63) |
| Heart 1 h | 0.791 (FA 1.56) | 0.848 (FA 2.25) | 0.891 (FA 3.44) |
| Heart multi-horizon | 0.760 (FA 1.35) | 0.834 (FA 2.03) | 0.896 (FA 3.33) |
| Heart multi-horizon + per-line | 0.809 (FA 1.73) | 0.843 (FA 2.34) | 0.877 (FA 3.54) |
| SHELM (global) | 0.828 (FA 2.00) | 0.867 (FA 2.76) | 0.899 (FA 4.19) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.829 (FA 2.04) | 0.858 (FA 2.64) | 0.891 (FA 4.02) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.829 (FA 2.04) | 0.858 (FA 2.64) | 0.891 (FA 4.11) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.712 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart 1 h | +0.010 | 6 / 2 | 0.0781 | 0.0781 |
| vs Heart multi-horizon | +0.024 | 10 / 0 | 0.00195 | — |
| vs Heart multi-horizon + per-line | +0.015 | 7 / 2 | 0.0391 | 0.0781 |
| vs SHELM (global) | -0.008 | 3 / 7 | 0.16 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.000 | 0 / 0 | 1 | — |
