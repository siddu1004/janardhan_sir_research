# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 400-409 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Early dispatch + memory, every step (agent log) | 14.09 +/- 17.25 | nan% | nan% | 138.9 | 45.5 | 308.0 | 111 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 299 s.
