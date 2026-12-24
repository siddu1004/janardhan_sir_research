# SHELM v3 — case57, test_real_recal: thresholds on seeds 510-519, scored on 500-509 (n = 10)

Synthetic case57 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.041 +/- 0.011 | 0.215 | 0.8 | 0.81 | 0.044 | 0.045 | 0.036 | 0.004 |
| Heart 1 h | 0.311 +/- 0.076 | 0.590 | 12.8 | 1.27 | 0.328 | 0.320 | 0.373 | 0.198 |
| Heart multi-horizon | 0.311 +/- 0.081 | 0.585 | 12.7 | 1.30 | 0.327 | 0.318 | 0.382 | 0.198 |
| Heart multi-horizon + per-line | 0.331 +/- 0.051 | 0.663 | 14.5 | 1.04 | 0.355 | 0.351 | 0.379 | 0.159 |
| SHELM (global) | 0.271 +/- 0.073 | 0.541 | 10.0 | 1.22 | 0.288 | 0.284 | 0.315 | 0.155 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.358 +/- 0.062 | 0.671 | 15.7 | 1.14 | 0.385 | 0.386 | 0.379 | 0.171 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.345 +/- 0.059 | 0.637 | 15.1 | 1.02 | 0.371 | 0.373 | 0.357 | 0.167 |

*Pooled over seeds. Episodes: rhythm 2067, heatwave 359, topology 258 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.013 (FA 0.27) | 0.041 (FA 0.81) | 0.098 (FA 1.88) |
| Heart 1 h | 0.175 (FA 0.83) | 0.311 (FA 1.27) | 0.422 (FA 2.08) |
| Heart multi-horizon | 0.172 (FA 0.85) | 0.311 (FA 1.30) | 0.430 (FA 2.17) |
| Heart multi-horizon + per-line | 0.220 (FA 0.41) | 0.331 (FA 1.04) | 0.447 (FA 1.94) |
| SHELM (global) | 0.195 (FA 0.85) | 0.271 (FA 1.22) | 0.378 (FA 2.24) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.249 (FA 0.61) | 0.358 (FA 1.14) | 0.458 (FA 1.86) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.204 (FA 0.46) | 0.345 (FA 1.02) | 0.452 (FA 1.81) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.304 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart 1 h | +0.034 | 8 / 2 | 0.0273 | 0.0547 |
| vs Heart multi-horizon | +0.034 | 8 / 2 | 0.0488 | — |
| vs Heart multi-horizon + per-line | +0.014 | 8 / 2 | 0.0488 | 0.0547 |
| vs SHELM (global) | +0.074 | 10 / 0 | 0.00195 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | -0.013 | 0 / 9 | 0.00391 | — |
