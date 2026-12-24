# Closed loop Run 3 — case57: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case57; last 7 days of seeds 500-509 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 1444.53 +/- 1471.76 | 0.0% | 0% | 1909.1 | 6120.9 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 1161.69 +/- 1404.27 | 19.6% | 84% | 1435.0 | 10415.1 | 31.1 | 1011 |
| Heart early dispatch | 1150.16 +/- 1400.60 | 20.4% | 88% | 1410.0 | 10243.8 | 132.2 | 856 |
| SHELM early dispatch + memory | 1149.32 +/- 1400.47 | 20.4% | 88% | 1404.6 | 10340.5 | 127.4 | 861 |
| Oracle (actual next hour) | 1108.71 +/- 1387.79 | 23.2% | 100% | 1408.9 | 9828.5 | 382.6 | 928 |
| Kalman point forecast, every step | 1166.48 +/- 1402.29 | 19.2% | 83% | 1421.5 | 10519.7 | 95.9 | 1386 |
| Kalman point early dispatch (no learner, no alarm) | 1166.94 +/- 1402.03 | 19.2% | 83% | 1426.1 | 10329.8 | 383.4 | 1468 |
| HLM-A preventive + memory (learned from Immune-KS) | 1149.43 +/- 1399.47 | 20.4% | 88% | 1404.9 | 10219.6 | 131.2 | 847 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|

Wall time 3494 s.
