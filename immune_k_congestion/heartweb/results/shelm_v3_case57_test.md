# SHELM v3 — case57, test: thresholds on seeds 240-249, scored on 400-429 (n = 30)

Synthetic case57 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.059 +/- 0.017 | 0.292 | 1.1 | 1.09 | 0.064 | 0.066 | 0.058 | 0.012 |
| Heart 1 h | 0.476 +/- 0.058 | 0.712 | 22.2 | 1.05 | 0.532 | 0.522 | 0.576 | 0.086 |
| Heart multi-horizon | 0.479 +/- 0.061 | 0.718 | 21.1 | 1.07 | 0.534 | 0.524 | 0.577 | 0.091 |
| Heart multi-horizon + per-line | 0.539 +/- 0.060 | 0.771 | 24.4 | 0.91 | 0.603 | 0.595 | 0.637 | 0.078 |
| SHELM (global) | 0.448 +/- 0.066 | 0.704 | 17.9 | 1.11 | 0.504 | 0.494 | 0.548 | 0.063 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.585 +/- 0.059 | 0.804 | 24.7 | 0.99 | 0.655 | 0.646 | 0.692 | 0.084 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.594 +/- 0.058 | 0.818 | 25.5 | 1.08 | 0.665 | 0.656 | 0.699 | 0.087 |

*Pooled over seeds. Episodes: rhythm 5379, heatwave 1323, topology 922 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.021 (FA 0.42) | 0.059 (FA 1.09) | 0.106 (FA 2.08) |
| Heart 1 h | 0.318 (FA 0.47) | 0.476 (FA 1.05) | 0.614 (FA 2.07) |
| Heart multi-horizon | 0.292 (FA 0.47) | 0.479 (FA 1.07) | 0.605 (FA 2.04) |
| Heart multi-horizon + per-line | 0.433 (FA 0.46) | 0.539 (FA 0.91) | 0.644 (FA 2.05) |
| SHELM (global) | 0.315 (FA 0.50) | 0.448 (FA 1.11) | 0.588 (FA 2.24) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.459 (FA 0.36) | 0.585 (FA 0.99) | 0.677 (FA 2.14) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.476 (FA 0.42) | 0.594 (FA 1.08) | 0.681 (FA 2.25) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.535 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs Heart 1 h | +0.118 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs Heart multi-horizon | +0.115 | 30 / 0 | 1.86e-09 | — |
| vs Heart multi-horizon + per-line | +0.055 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs SHELM (global) | +0.146 | 30 / 0 | 1.73e-06 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.010 | 29 / 0 | 2.56e-06 | — |
