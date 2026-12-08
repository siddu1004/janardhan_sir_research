# SHELM v2 — dev: thresholds on seeds 220-224, scored on 220-224 (n = 5)

Synthetic IEEE 30-bus data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on training seeds 200-219 and moved along one path to the budget on the calibration seeds.

## Budget 1.0 false alarm/day

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Heart 1 h | 0.665 +/- 0.059 | 0.763 | 33.0 | 0.93 | 0.758 | 0.795 | 0.556 | 0.074 |
| Heart multi-horizon | 0.671 +/- 0.065 | 0.761 | 31.4 | 0.96 | 0.766 | 0.795 | 0.605 | 0.086 |
| Heart multi-horizon + per-line | 0.689 +/- 0.054 | 0.760 | 31.8 | 0.93 | 0.790 | 0.823 | 0.605 | 0.062 |
| SHELM v1 | 0.671 +/- 0.048 | 0.767 | 31.5 | 0.99 | 0.766 | 0.792 | 0.617 | 0.074 |
| SHELM v1 + per-line | 0.663 +/- 0.073 | 0.735 | 30.7 | 0.95 | 0.758 | 0.784 | 0.617 | 0.074 |
| SHELM v2 MIL (global) | 0.683 +/- 0.081 | 0.761 | 30.4 | 0.99 | 0.788 | 0.812 | 0.654 | 0.062 |
| SHELM v2 (MIL + per-line) | 0.710 +/- 0.072 | 0.774 | 31.2 | 0.99 | 0.818 | 0.843 | 0.679 | 0.049 |

*Pooled over seeds. Episodes: rhythm 453, heatwave 81, topology 81 (trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.

## Recall (right line) by budget

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Heart 1 h | 0.558 (FA 0.50) | 0.665 (FA 0.93) | 0.754 (FA 1.89) |
| Heart multi-horizon | 0.519 (FA 0.45) | 0.671 (FA 0.96) | 0.758 (FA 1.97) |
| Heart multi-horizon + per-line | 0.611 (FA 0.49) | 0.689 (FA 0.93) | 0.773 (FA 1.95) |
| SHELM v1 | 0.571 (FA 0.50) | 0.671 (FA 0.99) | 0.747 (FA 1.94) |
| SHELM v1 + per-line | 0.587 (FA 0.47) | 0.663 (FA 0.95) | 0.764 (FA 1.95) |
| SHELM v2 MIL (global) | 0.562 (FA 0.47) | 0.683 (FA 0.99) | 0.775 (FA 1.99) |
| SHELM v2 (MIL + per-line) | 0.637 (FA 0.48) | 0.710 (FA 0.99) | 0.788 (FA 1.98) |
