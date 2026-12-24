# SHELM v3 — case30, test_real_recal: thresholds on seeds 510-519, scored on 500-509 (n = 10)

Synthetic case30 data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.100 +/- 0.015 | 0.256 | 1.9 | 0.93 | 0.106 | 0.110 | 0.075 | 0.020 |
| Heart 1 h | 0.710 +/- 0.051 | 0.803 | 32.3 | 1.02 | 0.752 | 0.751 | 0.759 | 0.225 |
| Heart multi-horizon | 0.710 +/- 0.051 | 0.805 | 32.1 | 1.05 | 0.752 | 0.751 | 0.759 | 0.225 |
| Heart multi-horizon + per-line | 0.702 +/- 0.042 | 0.812 | 32.9 | 0.87 | 0.748 | 0.749 | 0.737 | 0.157 |
| SHELM (global) | 0.706 +/- 0.036 | 0.793 | 31.8 | 0.96 | 0.749 | 0.747 | 0.767 | 0.196 |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.605 +/- 0.057 | 0.786 | 28.2 | 0.77 | 0.649 | 0.646 | 0.677 | 0.127 |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.605 +/- 0.057 | 0.786 | 28.2 | 0.77 | 0.649 | 0.646 | 0.677 | 0.127 |

*Pooled over seeds. Episodes: rhythm 1095, heatwave 133, topology 102 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.049 (FA 0.51) | 0.100 (FA 0.93) | 0.233 (FA 2.03) |
| Heart 1 h | 0.587 (FA 0.60) | 0.710 (FA 1.02) | 0.827 (FA 1.93) |
| Heart multi-horizon | 0.587 (FA 0.60) | 0.710 (FA 1.05) | 0.827 (FA 1.96) |
| Heart multi-horizon + per-line | 0.389 (FA 0.37) | 0.702 (FA 0.87) | 0.818 (FA 1.83) |
| SHELM (global) | 0.604 (FA 0.55) | 0.706 (FA 0.96) | 0.816 (FA 1.88) |
| SHELM per-line, 5 calibration seeds (v2 rule) | 0.334 (FA 0.46) | 0.605 (FA 0.77) | 0.806 (FA 1.82) |
| SHELM v3 (MIL + per-line, 10 calibration seeds) | 0.268 (FA 0.29) | 0.605 (FA 0.77) | 0.806 (FA 1.82) |

## SHELM v3 (MIL + per-line, 10 calibration seeds) vs each, recall at 1.0 FA/day (paired Wilcoxon; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line)

| Comparison | Mean diff | Better / worse | p | Holm p |
|---|---:|---:|---:|---:|
| vs Loading now | +0.505 | 10 / 0 | 0.00195 | 0.00586 |
| vs Heart 1 h | -0.105 | 0 / 10 | 0.00195 | 0.00586 |
| vs Heart multi-horizon | -0.105 | 0 / 10 | 0.00195 | — |
| vs Heart multi-horizon + per-line | -0.097 | 0 / 10 | 0.00195 | 0.00586 |
| vs SHELM (global) | -0.101 | 0 / 10 | 0.00195 | — |
| vs SHELM per-line, 5 calibration seeds (v2 rule) | +0.000 | 0 / 0 | 1 | — |
