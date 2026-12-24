# Closed loop Run 3 — case118: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case118; last 7 days of seeds 410-419 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 2400.01 +/- 1477.11 | 0.0% | 0% | 3079.0 | 9364.5 | 0.0 | 0 |
| Reactive Immune-KS (3% margin) | 132.14 +/- 65.97 | 94.5% | 96% | 180.4 | -42214.9 | 41.7 | 10183 |
| Reactive Immune-KS (1% margin) | 106.39 +/- 27.89 | 95.6% | 97% | 231.0 | -97456.6 | 41.9 | 8570 |
| SHELM-triggered (15 min) | 95.12 +/- 31.19 | 96.0% | 97% | 229.6 | -91716.6 | 44.0 | 8620 |
| Heart early dispatch | 73.83 +/- 37.02 | 96.9% | 98% | 223.6 | -107748.0 | 178.1 | 8046 |
| SHELM early dispatch | 73.34 +/- 36.67 | 96.9% | 98% | 232.4 | -106962.2 | 175.6 | 8043 |
| SHELM early dispatch + memory | 71.95 +/- 31.62 | 97.0% | 98% | 210.8 | -105682.7 | 160.2 | 7285 |
| Oracle (actual next hour) | 29.61 +/- 18.74 | 98.8% | 100% | 221.9 | -113977.8 | 382.6 | 6100 |
| Kalman point forecast, every step | 85.58 +/- 55.10 | 96.4% | 98% | 216.8 | -92664.3 | 95.9 | 10054 |
| Kalman point early dispatch (no learner, no alarm) | 51.37 +/- 39.62 | 97.9% | 99% | 209.2 | -101370.8 | 383.4 | 11396 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -33.05 | 8 / 2 | 0.0488 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -21.78 | 9 / 1 | 0.0137 |
| SHELM early dispatch vs Heart early dispatch | -0.49 | 5 / 5 | 0.77 |
| SHELM early dispatch + memory vs SHELM early dispatch | -1.39 | 5 / 5 | 0.922 |
| SHELM early dispatch vs Reactive Immune-KS (3% margin) | -58.80 | 8 / 2 | 0.0137 |
| Reactive Immune-KS (1% margin) vs Reactive Immune-KS (3% margin) | -25.75 | 7 / 3 | 0.193 |

Memory: 160.2 vs 175.6 presentations/day (p 0.00195).

Wall time 5973 s.
