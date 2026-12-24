# Closed loop Run 3 — case57: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case57; last 7 days of seeds 410-419 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 964.31 +/- 1729.86 | 0.0% | 0% | 1074.6 | 4803.5 | 0.0 | 0 |
| Reactive Immune-KS (3% margin) | 560.75 +/- 518.90 | 41.8% | 80% | 985.8 | 16484.0 | 32.5 | 2046 |
| Reactive Immune-KS (1% margin) | 565.65 +/- 526.91 | 41.3% | 79% | 944.4 | 11563.3 | 31.2 | 1685 |
| SHELM-triggered (15 min) | 547.12 +/- 517.80 | 43.3% | 82% | 922.4 | 11349.4 | 34.3 | 1648 |
| Heart early dispatch | 523.35 +/- 522.38 | 45.7% | 87% | 908.4 | 11038.7 | 135.9 | 1641 |
| SHELM early dispatch | 522.33 +/- 521.61 | 45.8% | 87% | 905.9 | 10949.4 | 137.8 | 1651 |
| SHELM early dispatch + memory | 522.09 +/- 521.66 | 45.9% | 87% | 899.8 | 11165.2 | 132.7 | 1654 |
| Oracle (actual next hour) | 457.13 +/- 415.80 | 52.6% | 100% | 854.1 | 9707.3 | 382.6 | 1471 |
| Paper 1 executor (Kalman, every step) | 609.92 +/- 536.42 | 36.8% | 70% | 1034.5 | 17307.1 | 95.9 | 2414 |
| Kalman early dispatch (no learner, no alarm) | 605.74 +/- 541.46 | 37.2% | 71% | 992.5 | 17033.6 | 383.4 | 2472 |
| Kalman point forecast, every step | 562.24 +/- 537.84 | 41.7% | 79% | 937.3 | 11853.7 | 95.9 | 2089 |
| Kalman point early dispatch (no learner, no alarm) | 531.64 +/- 534.00 | 44.9% | 85% | 920.8 | 12205.6 | 383.4 | 2203 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -43.32 | 10 / 0 | 0.00195 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -24.80 | 10 / 0 | 0.00195 |
| SHELM early dispatch vs Heart early dispatch | -1.02 | 9 / 1 | 0.084 |
| SHELM early dispatch + memory vs SHELM early dispatch | -0.23 | 7 / 3 | 0.275 |
| SHELM early dispatch vs Reactive Immune-KS (3% margin) | -38.43 | 9 / 1 | 0.00391 |
| Reactive Immune-KS (1% margin) vs Reactive Immune-KS (3% margin) | +4.89 | 4 / 6 | 0.557 |

Memory: 132.7 vs 137.8 presentations/day (p 0.00195).

Wall time 5125 s.
