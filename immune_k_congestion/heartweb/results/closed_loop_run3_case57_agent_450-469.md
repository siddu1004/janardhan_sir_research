# Closed loop Run 3 — case57: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case57; last 7 days of seeds 450-469 (n = 20); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 483.94 +/- 575.16 | 0.0% | 0% | 934.4 | 4712.9 | 0.0 | 2 |
| Reactive Immune-KS (1% margin) | 459.13 +/- 539.45 | 5.1% | 31% | 809.0 | 11535.9 | 29.0 | 1558 |
| SHELM-triggered (15 min) | 448.19 +/- 543.04 | 7.4% | 44% | 790.3 | 11535.3 | 31.9 | 1482 |
| Heart early dispatch | 425.27 +/- 541.05 | 12.1% | 72% | 776.0 | 10791.9 | 126.3 | 1469 |
| SHELM early dispatch | 424.59 +/- 542.10 | 12.3% | 73% | 776.1 | 10712.7 | 127.8 | 1475 |
| SHELM early dispatch + memory | 424.46 +/- 542.15 | 12.3% | 73% | 772.4 | 10908.1 | 123.1 | 1480 |
| Oracle (actual next hour) | 402.91 +/- 528.65 | 16.7% | 100% | 733.5 | 9623.0 | 382.6 | 1380 |
| Kalman point forecast, every step | 455.57 +/- 539.59 | 5.9% | 35% | 808.9 | 11605.8 | 95.9 | 1943 |
| Kalman point early dispatch (no learner, no alarm) | 430.82 +/- 535.23 | 11.0% | 66% | 781.5 | 11849.9 | 383.4 | 2060 |
| HLM-A preventive + memory (learned from Immune-KS) | 421.74 +/- 543.55 | 12.9% | 77% | 765.9 | 11025.4 | 133.5 | 1486 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -34.54 | 20 / 0 | 1.91e-06 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -23.59 | 19 / 1 | 3.81e-06 |
| SHELM early dispatch vs Heart early dispatch | -0.67 | 13 / 6 | 0.184 |
| SHELM early dispatch + memory vs SHELM early dispatch | -0.13 | 12 / 8 | 0.368 |

Memory: 123.1 vs 127.8 presentations/day (p 8.84e-05).

Wall time 2722 s.
