# SHELM v2 — test: thresholds on seeds 230-234, scored on 330-359 (n = 30)

Synthetic IEEE 30-bus data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Heart 1 h | 0.657 +/- 0.059 | 0.754 | 32.0 | 0.87 | 0.746 | 0.764 | 0.663 | 0.109 |
| Heart multi-horizon | 0.666 +/- 0.064 | 0.754 | 30.6 | 0.92 | 0.756 | 0.770 | 0.689 | 0.109 |
| Heart multi-horizon + per-line | 0.680 +/- 0.058 | 0.782 | 31.3 | 0.91 | 0.773 | 0.789 | 0.698 | 0.100 |
| SHELM v1 | 0.664 +/- 0.065 | 0.766 | 31.1 | 0.96 | 0.753 | 0.765 | 0.702 | 0.118 |
| SHELM v1 + per-line | 0.662 +/- 0.064 | 0.757 | 30.7 | 0.90 | 0.750 | 0.764 | 0.683 | 0.116 |
| SHELM v2 MIL (global) | 0.700 +/- 0.061 | 0.782 | 31.5 | 1.04 | 0.796 | 0.805 | 0.754 | 0.109 |
| SHELM v2 (MIL + per-line) | 0.717 +/- 0.063 | 0.811 | 32.5 | 1.13 | 0.815 | 0.829 | 0.752 | 0.112 |

*Pooled over seeds. Episodes: rhythm 2226, heatwave 483, topology 439 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Heart 1 h | 0.567 (FA 0.48) | 0.657 (FA 0.87) | 0.751 (FA 1.95) |
| Heart multi-horizon | 0.545 (FA 0.49) | 0.666 (FA 0.92) | 0.758 (FA 1.91) |
| Heart multi-horizon + per-line | 0.606 (FA 0.51) | 0.680 (FA 0.91) | 0.760 (FA 2.03) |
| SHELM v1 | 0.525 (FA 0.41) | 0.664 (FA 0.96) | 0.760 (FA 1.98) |
| SHELM v1 + per-line | 0.565 (FA 0.45) | 0.662 (FA 0.90) | 0.762 (FA 1.91) |
| SHELM v2 MIL (global) | 0.598 (FA 0.47) | 0.700 (FA 1.04) | 0.775 (FA 2.03) |
| SHELM v2 (MIL + per-line) | 0.605 (FA 0.43) | 0.717 (FA 1.13) | 0.789 (FA 2.04) |

## SHELM v2 (MIL + per-line) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Heart 1 h, Heart multi-horizon + per-line, SHELM v1)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Heart 1 h | +0.060 | 30 / 0 | 1.86e-09 | 5.59e-09 |
| vs Heart multi-horizon | +0.051 | 29 / 0 | 2.56e-06 | — |
| vs Heart multi-horizon + per-line | +0.037 | 25 / 0 | 1.23e-05 | 1.23e-05 |
| vs SHELM v1 | +0.053 | 29 / 0 | 2.56e-06 | 5.12e-06 |
| vs SHELM v1 + per-line | +0.055 | 30 / 0 | 1.86e-09 | — |
| vs SHELM v2 MIL (global) | +0.017 | 20 / 5 | 0.000665 | — |
