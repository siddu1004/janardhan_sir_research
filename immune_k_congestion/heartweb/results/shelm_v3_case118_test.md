# SHELM v3 — case118, test: thresholds on seeds 240-249, scored on 400-429 (n = 30)

Synthetic case118 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.023 +/- 0.007 | 0.182 | 0.4 | 1.00 | 0.023 | 0.024 | 0.020 | 0.006 |
| Heart 1 h | 0.502 +/- 0.068 | 0.788 | 23.1 | 1.12 | 0.514 | 0.506 | 0.566 | 0.383 |
| Heart multi-horizon | 0.469 +/- 0.070 | 0.761 | 20.2 | 1.07 | 0.481 | 0.473 | 0.530 | 0.355 |
| Heart multi-horizon + per-line | 0.610 +/- 0.044 | 0.910 | 26.7 | 1.02 | 0.621 | 0.619 | 0.632 | 0.429 |
| SHELM (global) | 0.457 +/- 0.067 | 0.796 | 16.3 | 1.13 | 0.468 | 0.459 | 0.528 | 0.352 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.623 +/- 0.047 | 0.908 | 24.8 | 1.03 | 0.634 | 0.632 | 0.645 | 0.427 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.629 +/- 0.046 | 0.911 | 25.1 | 1.11 | 0.640 | 0.638 | 0.653 | 0.432 |

*Pooled over seeds. Episodes: rhythm 16982, heatwave 2639, topology 637 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.002 (FA 0.07) | 0.023 (FA 1.00) | 0.041 (FA 1.83) |
| Heart 1 h | 0.395 (FA 0.55) | 0.502 (FA 1.12) | 0.605 (FA 2.27) |
| Heart multi-horizon | 0.366 (FA 0.58) | 0.469 (FA 1.07) | 0.583 (FA 2.26) |
| Heart multi-horizon + per-line | 0.525 (FA 0.49) | 0.610 (FA 1.02) | 0.682 (FA 2.04) |
| SHELM (global) | 0.360 (FA 0.57) | 0.457 (FA 1.13) | 0.551 (FA 2.15) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.527 (FA 0.44) | 0.623 (FA 1.03) | 0.697 (FA 1.99) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.527 (FA 0.44) | 0.629 (FA 1.11) | 0.705 (FA 2.12) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.607 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs Heart 1 h | +0.128 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs Heart multi-horizon | +0.160 | 30 / 0 | 1.86e-09 | — |
| vs Heart multi-horizon + per-line | +0.019 | 25 / 5 | 3.24e-06 | 3.24e-06 |
| vs SHELM (global) | +0.173 | 30 / 0 | 1.86e-09 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.006 | 30 / 0 | 1.86e-09 | — |
