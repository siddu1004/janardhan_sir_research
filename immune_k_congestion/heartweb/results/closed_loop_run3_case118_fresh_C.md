# Closed loop Run 3 — case118: early dispatch under ramp limits (0.50% Pmax/min)

Synthetic case118; last 7 days of seeds 463-469 (n = 7); redispatch offset ramps at most 0.075 x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 2855.46 +/- 1134.27 | 0.0% | nan% | 3623.1 | 9347.5 | 0.0 | 0 |
| Reactive Immune-KS (1% margin) | 149.76 +/- 93.08 | 94.8% | nan% | 305.0 | -81053.7 | 43.4 | 10199 |
| SHELM-triggered (15 min) | 132.54 +/- 107.99 | 95.4% | nan% | 279.3 | -92307.8 | 45.4 | 9182 |
| Heart early dispatch | 103.55 +/- 100.49 | 96.4% | nan% | 276.6 | -101744.3 | 184.3 | 8850 |
| SHELM early dispatch | 104.54 +/- 103.86 | 96.3% | nan% | 284.6 | -102411.5 | 181.6 | 8728 |
| SHELM early dispatch + memory | 102.76 +/- 104.68 | 96.4% | nan% | 272.6 | -99204.9 | 168.0 | 8144 |
| Kalman point forecast, every step | 124.42 +/- 108.83 | 95.6% | nan% | 262.0 | -84906.3 | 95.9 | 11789 |

*(ED - policy) / (ED - oracle).

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| SHELM early dispatch vs Reactive Immune-KS (1% margin) | -45.21 | 6 / 1 | 0.0312 |
| SHELM early dispatch vs SHELM-triggered (15 min) | -28.00 | 7 / 0 | 0.0156 |
| SHELM early dispatch vs Heart early dispatch | +1.00 | 2 / 5 | 0.469 |
| SHELM early dispatch + memory vs SHELM early dispatch | -1.78 | 3 / 4 | 0.688 |

Memory: 168.0 vs 181.6 presentations/day (p 0.0156).

Wall time 8315 s.
