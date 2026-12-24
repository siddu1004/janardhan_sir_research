# Closed loop Run 3 — case118: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case118; last 7 days of seeds 500-509 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 1297.60 +/- 409.96 | 0.0% | 0% | 1718.8 | 12282.8 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 44.83 +/- 10.52 | 96.5% | 98% | 175.3 | -49470.3 | 41.8 | 7993 |
| Heart early dispatch | 22.95 +/- 8.51 | 98.2% | 100% | 155.7 | -55194.4 | 174.7 | 7893 |
| SHELM early dispatch + memory | 21.97 +/- 7.47 | 98.3% | 100% | 138.0 | -52993.3 | 148.6 | 6503 |
| Oracle (actual next hour) | 18.65 +/- 6.08 | 98.6% | 100% | 156.1 | -56926.6 | 382.6 | 7626 |
| Kalman point forecast, every step | 37.95 +/- 6.47 | 97.1% | 98% | 162.4 | -53899.6 | 95.9 | 9178 |
| Kalman point early dispatch (no learner, no alarm) | 24.72 +/- 8.21 | 98.1% | 100% | 161.6 | -56928.5 | 383.4 | 9726 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 2597 s.
