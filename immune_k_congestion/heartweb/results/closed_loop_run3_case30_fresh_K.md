# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 450-469 (n = 20); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Oracle (actual next hour) | 23.73 +/- 27.85 | nan% | nan% | 166.8 | 37.1 | 382.6 | 96 |
| Paper 1 executor (Kalman, every step) | 39.18 +/- 34.41 | nan% | nan% | 200.6 | 90.3 | 95.9 | 205 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Memory: nan vs nan presentations/day (p 1).

Wall time 424 s.
