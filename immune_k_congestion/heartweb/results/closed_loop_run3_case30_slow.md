# Closed loop Run 3 — case30: early dispatch under ramp limits (0.25% Pmax/min)

Synthetic case30; last 7 days of seeds 410-419 (n = 10); redispatch offset ramps at most 0.037 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 68.15 +/- 55.13 | 0.0% | 0% | 485.4 | -0.0 | 0.0 | 0 |
| Reactive Immune-KS (3% margin) | 41.71 +/- 35.38 | 38.8% | 63% | 232.5 | 124.9 | 31.0 | 140 |
| Reactive Immune-KS (1% margin) | 33.25 +/- 31.71 | 51.2% | 83% | 238.1 | 76.5 | 30.9 | 107 |
| SHELM-triggered (15 min) | 32.38 +/- 32.29 | 52.5% | 85% | 227.9 | 77.4 | 35.8 | 105 |
| Heart early dispatch | 32.29 +/- 31.85 | 52.6% | 85% | 229.4 | 75.8 | 141.0 | 103 |
| SHELM early dispatch | 32.31 +/- 31.86 | 52.6% | 85% | 229.9 | 75.7 | 143.5 | 103 |
| SHELM early dispatch + memory | 32.25 +/- 31.85 | 52.7% | 85% | 226.1 | 78.6 | 133.7 | 110 |
| Oracle (actual next hour) | 26.10 +/- 27.66 | 61.7% | 100% | 220.3 | 54.5 | 382.6 | 95 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -0.94 | 9 / 1 | 0.00977 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -0.07 | 4 / 6 | 0.557 |
| SHELM early dispatch vs Heart early dispatch | +0.02 | 6 / 4 | 0.846 |
| SHELM early dispatch + memory vs SHELM early dispatch | -0.06 | 9 / 1 | 0.0195 |
| SHELM early dispatch vs Reactive Immune-KS (3% margin) | -9.40 | 10 / 0 | 0.00195 |
| Reactive Immune-KS (1% margin) vs Reactive Immune-KS (3% margin) | -8.46 | 10 / 0 | 0.00195 |

Memory: 133.7 vs 143.5 presentations/day (p 0.00195).

Wall time 83 s.
