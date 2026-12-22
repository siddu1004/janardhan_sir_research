# Closed loop Run 3 — case118: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case118; last 7 days of seeds 450-469 (n = 20); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Kalman point early dispatch (no learner, no alarm) | 54.61 +/- 62.88 | nan% | nan% | 218.8 | -93948.0 | 383.4 | 11576 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Memory: nan vs nan presentations/day (p 1).

Wall time 7535 s.
