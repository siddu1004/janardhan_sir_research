# SHELM v3 — case118, test_real: thresholds on seeds 240-249, scored on 500-509 (n = 10)

Synthetic case118 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.026 +/- 0.010 | 0.102 | 0.6 | 0.37 | 0.027 | 0.028 | 0.021 | 0.000 |
| Heart 1 h | 0.447 +/- 0.043 | 0.778 | 21.2 | 1.12 | 0.460 | 0.453 | 0.535 | 0.110 |
| Heart multi-horizon | 0.409 +/- 0.049 | 0.749 | 18.9 | 0.97 | 0.422 | 0.414 | 0.497 | 0.096 |
| Heart multi-horizon + per-line | 0.626 +/- 0.030 | 0.812 | 29.9 | 1.02 | 0.642 | 0.637 | 0.684 | 0.151 |
| SHELM (global) | 0.393 +/- 0.060 | 0.702 | 16.5 | 0.93 | 0.408 | 0.397 | 0.519 | 0.055 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.616 +/- 0.031 | 0.821 | 24.5 | 0.74 | 0.631 | 0.628 | 0.663 | 0.164 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.617 +/- 0.030 | 0.822 | 24.5 | 0.74 | 0.632 | 0.628 | 0.674 | 0.164 |

*Pooled over seeds. Episodes: rhythm 1836, heatwave 187, topology 73 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.004 (FA 0.01) | 0.026 (FA 0.37) | 0.047 (FA 0.75) |
| Heart 1 h | 0.377 (FA 0.85) | 0.447 (FA 1.12) | 0.594 (FA 1.39) |
| Heart multi-horizon | 0.342 (FA 0.77) | 0.409 (FA 0.97) | 0.511 (FA 1.26) |
| Heart multi-horizon + per-line | 0.584 (FA 0.75) | 0.626 (FA 1.02) | 0.678 (FA 1.57) |
| SHELM (global) | 0.342 (FA 0.70) | 0.393 (FA 0.93) | 0.493 (FA 1.34) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.573 (FA 0.47) | 0.616 (FA 0.74) | 0.683 (FA 1.21) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.573 (FA 0.47) | 0.617 (FA 0.74) | 0.685 (FA 1.22) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.590 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart 1 h | +0.170 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart multi-horizon | +0.208 | 10 / 0 | 0.00195 | — |
| vs Heart multi-horizon + per-line | -0.009 | 2 / 6 | 0.148 | 0.148 |
| vs SHELM (global) | +0.223 | 10 / 0 | 0.00195 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.001 | 2 / 0 | 0.5 | — |
