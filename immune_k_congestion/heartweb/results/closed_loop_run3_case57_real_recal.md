# Closed loop Run 3 — case57: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case57; last 7 days of seeds 500-509 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Heart early dispatch | 1150.24 +/- 1400.94 | nan% | nan% | 1410.2 | 10237.5 | 130.3 | 849 |
| SHELM early dispatch + memory | 1149.14 +/- 1400.80 | nan% | nan% | 1405.0 | 10352.3 | 124.9 | 862 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 1024 s.
