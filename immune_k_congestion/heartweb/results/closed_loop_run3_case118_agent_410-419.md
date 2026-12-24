# Closed loop Run 3 — case118: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case118; last 7 days of seeds 410-419 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| HLM-A preventive + memory (learned from Immune-KS) | 48.12 +/- 30.93 | nan% | nan% | 181.2 | -106519.6 | 157.0 | 7146 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 2373 s.
