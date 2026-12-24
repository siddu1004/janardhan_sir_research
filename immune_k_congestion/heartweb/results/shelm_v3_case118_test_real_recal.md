# SHELM v3 — case118, test_real_recal: thresholds on seeds 510-519, scored on 500-509 (n = 10)

Synthetic case118 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.043 +/- 0.015 | 0.188 | 1.0 | 0.66 | 0.043 | 0.044 | 0.043 | 0.027 |
| Heart 1 h | 0.374 +/- 0.049 | 0.715 | 17.6 | 0.85 | 0.386 | 0.377 | 0.471 | 0.096 |
| Heart multi-horizon | 0.374 +/- 0.050 | 0.717 | 17.3 | 0.83 | 0.386 | 0.377 | 0.476 | 0.096 |
| Heart multi-horizon + per-line | 0.608 +/- 0.031 | 0.788 | 28.5 | 0.81 | 0.624 | 0.620 | 0.663 | 0.137 |
| SHELM (global) | 0.371 +/- 0.058 | 0.678 | 15.4 | 0.81 | 0.385 | 0.374 | 0.487 | 0.055 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.649 +/- 0.023 | 0.851 | 27.0 | 0.97 | 0.665 | 0.663 | 0.684 | 0.178 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.641 +/- 0.024 | 0.844 | 26.7 | 0.92 | 0.657 | 0.654 | 0.684 | 0.178 |

*Pooled over seeds. Episodes: rhythm 1836, heatwave 187, topology 73 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.007 (FA 0.05) | 0.043 (FA 0.66) | 0.098 (FA 1.83) |
| Heart 1 h | 0.225 (FA 0.40) | 0.374 (FA 0.85) | 0.656 (FA 1.62) |
| Heart multi-horizon | 0.225 (FA 0.40) | 0.374 (FA 0.83) | 0.672 (FA 1.74) |
| Heart multi-horizon + per-line | 0.482 (FA 0.47) | 0.608 (FA 0.81) | 0.700 (FA 1.78) |
| SHELM (global) | 0.270 (FA 0.35) | 0.371 (FA 0.81) | 0.600 (FA 1.71) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.523 (FA 0.40) | 0.649 (FA 0.97) | 0.724 (FA 1.82) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.523 (FA 0.40) | 0.641 (FA 0.92) | 0.724 (FA 1.82) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.598 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart 1 h | +0.267 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart multi-horizon | +0.267 | 10 / 0 | 0.00195 | — |
| vs Heart multi-horizon + per-line | +0.033 | 10 / 0 | 0.00195 | 0.00586 |
| vs SHELM (global) | +0.270 | 10 / 0 | 0.00195 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | -0.008 | 0 / 9 | 0.00391 | — |
