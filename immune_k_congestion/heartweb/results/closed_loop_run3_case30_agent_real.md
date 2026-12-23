# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 500-509 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 299.38 +/- 157.47 | 0.0% | 0% | 1281.5 | -0.0 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 192.75 +/- 113.30 | 35.6% | 86% | 907.2 | 136.9 | 40.0 | 149 |
| Heart early dispatch | 189.04 +/- 111.63 | 36.9% | 89% | 845.8 | 135.4 | 171.7 | 145 |
| SHELM early dispatch + memory | 188.95 +/- 111.61 | 36.9% | 89% | 842.3 | 145.4 | 163.0 | 159 |
| Oracle (actual next hour) | 174.75 +/- 106.07 | 41.6% | 100% | 952.5 | 115.8 | 382.6 | 142 |
| Kalman point forecast, every step | 191.73 +/- 111.98 | 36.0% | 86% | 845.5 | 139.4 | 95.9 | 181 |
| Kalman point early dispatch (no learner, no alarm) | 192.25 +/- 112.53 | 35.8% | 86% | 848.1 | 140.8 | 383.4 | 185 |
| HLM-A preventive + memory (learned from Immune-KS) | 188.78 +/- 111.31 | 36.9% | 89% | 842.4 | 147.9 | 162.7 | 158 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 2103 s.
