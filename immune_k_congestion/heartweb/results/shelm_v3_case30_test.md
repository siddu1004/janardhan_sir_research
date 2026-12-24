# SHELM v3 — case30, test: thresholds on seeds 240-249, scored on 400-429 (n = 30)

Synthetic case30 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.148 +/- 0.039 | 0.282 | 2.9 | 1.06 | 0.169 | 0.174 | 0.143 | 0.005 |
| Heart 1 h | 0.707 +/- 0.050 | 0.805 | 34.8 | 1.17 | 0.786 | 0.805 | 0.688 | 0.122 |
| Heart multi-horizon | 0.702 +/- 0.053 | 0.796 | 32.5 | 1.14 | 0.781 | 0.798 | 0.695 | 0.117 |
| Heart multi-horizon + per-line | 0.722 +/- 0.055 | 0.815 | 33.4 | 1.24 | 0.803 | 0.821 | 0.716 | 0.115 |
| SHELM (global) | 0.737 +/- 0.051 | 0.822 | 33.1 | 1.31 | 0.821 | 0.833 | 0.764 | 0.117 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.751 +/- 0.056 | 0.838 | 33.4 | 1.29 | 0.836 | 0.853 | 0.749 | 0.112 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.751 +/- 0.056 | 0.838 | 33.4 | 1.29 | 0.836 | 0.853 | 0.749 | 0.112 |

*Pooled over seeds. Episodes: rhythm 2430, heatwave 475, topology 392 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.075 (FA 0.57) | 0.148 (FA 1.06) | 0.293 (FA 2.25) |
| Heart 1 h | 0.610 (FA 0.58) | 0.707 (FA 1.17) | 0.793 (FA 2.40) |
| Heart multi-horizon | 0.587 (FA 0.60) | 0.702 (FA 1.14) | 0.801 (FA 2.42) |
| Heart multi-horizon + per-line | 0.638 (FA 0.60) | 0.722 (FA 1.24) | 0.802 (FA 2.52) |
| SHELM (global) | 0.650 (FA 0.71) | 0.737 (FA 1.31) | 0.810 (FA 2.56) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.683 (FA 0.70) | 0.751 (FA 1.29) | 0.816 (FA 2.41) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.683 (FA 0.70) | 0.751 (FA 1.29) | 0.823 (FA 2.72) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.603 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs Heart 1 h | +0.044 | 27 / 1 | 6.52e-06 | 1.3e-05 |
| vs Heart multi-horizon | +0.049 | 24 / 3 | 1.53e-05 | — |
| vs Heart multi-horizon + per-line | +0.029 | 23 / 2 | 2.25e-05 | 2.25e-05 |
| vs SHELM (global) | +0.014 | 19 / 7 | 0.028 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.000 | 0 / 0 | 1 | — |
