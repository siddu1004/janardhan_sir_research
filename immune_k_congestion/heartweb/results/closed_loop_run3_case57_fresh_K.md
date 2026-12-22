# Closed loop Run 3 — case57: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case57; last 7 days of seeds 450-469 (n = 20); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Oracle (actual next hour) | 402.91 +/- 528.65 | nan% | nan% | 733.5 | 9623.0 | 382.6 | 1380 |
| Paper 1 executor (Kalman, every step) | 503.62 +/- 545.82 | nan% | nan% | 911.1 | 16798.2 | 95.9 | 2307 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Memory: nan vs nan presentations/day (p 1).

Wall time 3103 s.
