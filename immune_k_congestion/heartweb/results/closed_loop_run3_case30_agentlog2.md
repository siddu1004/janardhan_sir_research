# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 420-429 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Early dispatch + memory, every step (agent log) | 35.40 +/- 53.63 | nan% | nan% | 161.2 | 56.7 | 310.9 | 118 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 312 s.
