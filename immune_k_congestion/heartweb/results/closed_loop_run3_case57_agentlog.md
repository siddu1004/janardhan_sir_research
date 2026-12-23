# Closed loop Run 3 — case57: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case57; last 7 days of seeds 400-409 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Early dispatch + memory, every step (agent log) | 351.84 +/- 462.88 | nan% | nan% | 574.1 | 9055.7 | 314.6 | 1412 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 2812 s.
