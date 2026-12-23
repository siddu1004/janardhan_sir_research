# Closed loop Run 3 — case30: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case30; last 7 days of seeds 410-419 (n = 10); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 68.15 +/- 55.13 | 0.0% | 0% | 485.4 | -0.0 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 31.65 +/- 30.17 | 53.6% | 83% | 232.1 | 77.7 | 30.9 | 118 |
| SHELM-triggered (15 min) | 30.69 +/- 30.48 | 55.0% | 85% | 220.9 | 79.2 | 35.8 | 115 |
| Heart early dispatch | 30.63 +/- 30.29 | 55.1% | 85% | 223.5 | 77.1 | 140.9 | 115 |
| SHELM early dispatch | 30.65 +/- 30.31 | 55.0% | 85% | 223.3 | 76.8 | 143.4 | 115 |
| SHELM early dispatch + memory | 30.58 +/- 30.30 | 55.1% | 85% | 219.4 | 80.2 | 133.7 | 122 |
| Oracle (actual next hour) | 24.19 +/- 26.99 | 64.5% | 100% | 200.8 | 53.9 | 382.6 | 103 |
| Kalman point forecast, every step | 32.18 +/- 30.63 | 52.8% | 82% | 213.8 | 85.5 | 95.9 | 184 |
| Kalman point early dispatch (no learner, no alarm) | 32.31 +/- 30.83 | 52.6% | 82% | 214.4 | 86.7 | 383.4 | 194 |
| HLM-A preventive + memory (learned from Immune-KS) | 30.44 +/- 30.05 | 55.3% | 86% | 218.3 | 80.8 | 136.0 | 124 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -1.00 | 9 / 1 | 0.00391 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -0.04 | 4 / 6 | 0.846 |
| SHELM early dispatch vs Heart early dispatch | +0.02 | 6 / 4 | 0.846 |
| SHELM early dispatch + memory vs SHELM early dispatch | -0.07 | 10 / 0 | 0.00195 |

Memory: 133.7 vs 143.4 presentations/day (p 0.00195).

Wall time 212 s.
