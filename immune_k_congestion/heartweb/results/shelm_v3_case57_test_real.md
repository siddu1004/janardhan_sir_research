# SHELM v3 — case57, test_real: thresholds on seeds 240-249, scored on 500-509 (n = 10)

Synthetic case57 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.075 +/- 0.014 | 0.347 | 1.5 | 1.50 | 0.080 | 0.080 | 0.075 | 0.016 |
| Heart 1 h | 0.503 +/- 0.072 | 0.773 | 23.3 | 2.77 | 0.540 | 0.533 | 0.582 | 0.252 |
| Heart multi-horizon | 0.483 +/- 0.080 | 0.752 | 22.1 | 2.57 | 0.521 | 0.511 | 0.577 | 0.244 |
| Heart multi-horizon + per-line | 0.508 +/- 0.060 | 0.801 | 23.8 | 2.55 | 0.547 | 0.537 | 0.599 | 0.240 |
| SHELM (global) | 0.482 +/- 0.072 | 0.768 | 21.5 | 3.47 | 0.517 | 0.514 | 0.538 | 0.225 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.541 +/- 0.058 | 0.811 | 25.2 | 3.08 | 0.584 | 0.576 | 0.627 | 0.236 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.547 +/- 0.056 | 0.826 | 25.7 | 3.20 | 0.590 | 0.583 | 0.630 | 0.236 |

*Pooled over seeds. Episodes: rhythm 2067, heatwave 359, topology 258 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.028 (FA 0.52) | 0.075 (FA 1.50) | 0.148 (FA 2.92) |
| Heart 1 h | 0.371 (FA 1.64) | 0.503 (FA 2.77) | 0.620 (FA 4.60) |
| Heart multi-horizon | 0.334 (FA 1.42) | 0.483 (FA 2.57) | 0.599 (FA 4.21) |
| Heart multi-horizon + per-line | 0.443 (FA 1.87) | 0.508 (FA 2.55) | 0.595 (FA 4.17) |
| SHELM (global) | 0.378 (FA 2.23) | 0.482 (FA 3.47) | 0.599 (FA 5.64) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.444 (FA 1.73) | 0.541 (FA 3.08) | 0.631 (FA 4.47) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.468 (FA 1.97) | 0.547 (FA 3.20) | 0.634 (FA 4.52) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.472 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart 1 h | +0.044 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart multi-horizon | +0.064 | 10 / 0 | 0.00195 | — |
| vs Heart multi-horizon + per-line | +0.040 | 10 / 0 | 0.00195 | 0.00586 |
| vs SHELM (global) | +0.065 | 10 / 0 | 0.00195 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.006 | 7 / 0 | 0.0156 | — |
