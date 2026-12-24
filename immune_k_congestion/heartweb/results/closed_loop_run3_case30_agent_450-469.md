# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 450-469 (n = 20); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 68.46 +/- 63.85 | 0.0% | 0% | 453.2 | -0.0 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 30.33 +/- 29.99 | 55.7% | 85% | 204.6 | 57.2 | 29.5 | 108 |
| SHELM-triggered (15 min) | 29.77 +/- 30.88 | 56.5% | 86% | 189.3 | 57.2 | 35.7 | 107 |
| Heart early dispatch | 29.43 +/- 30.37 | 57.0% | 87% | 189.2 | 56.7 | 141.6 | 107 |
| SHELM early dispatch | 29.40 +/- 30.37 | 57.1% | 87% | 189.8 | 56.8 | 142.9 | 108 |
| SHELM early dispatch + memory | 29.35 +/- 30.37 | 57.1% | 87% | 186.1 | 60.8 | 130.9 | 117 |
| Oracle (actual next hour) | 23.73 +/- 27.85 | 65.3% | 100% | 166.8 | 37.1 | 382.6 | 96 |
| Kalman point forecast, every step | 30.07 +/- 30.04 | 56.1% | 86% | 178.2 | 63.7 | 95.9 | 167 |
| Kalman point early dispatch (no learner, no alarm) | 30.63 +/- 30.61 | 55.3% | 85% | 179.4 | 66.7 | 383.4 | 176 |
| HLM-A preventive + memory (learned from Immune-KS) | 28.92 +/- 29.84 | 57.8% | 88% | 184.6 | 62.6 | 136.9 | 117 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -0.93 | 19 / 1 | 0.000586 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -0.37 | 11 / 9 | 0.294 |
| SHELM early dispatch vs Heart early dispatch | -0.02 | 12 / 8 | 0.43 |
| SHELM early dispatch + memory vs SHELM early dispatch | -0.05 | 15 / 5 | 0.0532 |

Memory: 130.9 vs 142.9 presentations/day (p 8.84e-05).

Wall time 1023 s.
