# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 200-203 (n = 4); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 20.98 +/- 13.55 | 0.0% | 0% | 300.5 | -0.0 | 0.0 | 0 |
| Reactive Immune-KS (3% margin) | 11.33 +/- 8.55 | 46.0% | 81% | 133.2 | 70.2 | 24.8 | 107 |
| Always preventive | 13.50 +/- 10.00 | 35.7% | 63% | 131.2 | 94.9 | 95.9 | 162 |
| SHELM-triggered (15 min) | 13.76 +/- 9.98 | 34.4% | 61% | 138.0 | 83.3 | 30.6 | 118 |
| SHELM early dispatch | 21.15 +/- 13.07 | -0.8% | -1% | 185.5 | 115.6 | 30.7 | 138 |
| SHELM early dispatch + memory | 21.09 +/- 12.99 | -0.5% | -1% | 183.8 | 115.8 | 24.1 | 141 |
| Oracle (actual next-hour peak) | 9.06 +/- 5.63 | 56.8% | 100% | 166.2 | 21.9 | 95.9 | 61 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (3% margin) | +9.82 | 0 / 4 | 0.125 |
| SHELM early dispatch vs SHELM-triggered (15 min) | +7.39 | 0 / 4 | 0.125 |
| SHELM early dispatch + memory vs SHELM early dispatch | -0.06 | 3 / 1 | 0.375 |
| SHELM early dispatch vs Always preventive | +7.65 | 0 / 4 | 0.125 |
| SHELM-triggered (15 min) vs Reactive Immune-KS (3% margin) | +2.43 | 0 / 4 | 0.125 |

Wall time 101 s.
