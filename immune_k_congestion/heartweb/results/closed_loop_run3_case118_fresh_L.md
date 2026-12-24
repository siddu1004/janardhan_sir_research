# Closed loop Run 3 — case118: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case118; last 7 days of seeds 450-454 (n = 5); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 1942.32 +/- 1115.85 | 0.0% | nan% | 2685.4 | 9419.0 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 108.40 +/- 26.17 | 94.4% | nan% | 232.0 | -88982.4 | 38.9 | 8325 |
| SHELM-triggered (15 min) | 97.91 +/- 47.01 | 95.0% | nan% | 226.6 | -86906.4 | 40.6 | 7943 |
| Heart early dispatch | 88.04 +/- 48.66 | 95.5% | nan% | 234.2 | -95432.1 | 164.1 | 7498 |
| SHELM early dispatch | 89.65 +/- 39.86 | 95.4% | nan% | 226.6 | -91431.6 | 162.5 | 7608 |
| SHELM early dispatch + memory | 86.84 +/- 33.94 | 95.5% | nan% | 206.6 | -89601.2 | 147.4 | 7072 |
| Kalman point forecast, every step | 83.88 +/- 49.65 | 95.7% | nan% | 211.4 | -94443.0 | 95.9 | 9988 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -18.75 | 4 / 1 | 0.125 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -8.27 | 3 / 2 | 0.438 |
| SHELM early dispatch vs Heart early dispatch | +1.61 | 2 / 3 | 1 |
| SHELM early dispatch + memory vs SHELM early dispatch | -2.81 | 2 / 3 | 1 |

Memory: 147.4 vs 162.5 presentations/day (p 0.0625).

Wall time 4842 s.
