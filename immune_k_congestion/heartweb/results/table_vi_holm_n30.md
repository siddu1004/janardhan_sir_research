# Table VI with Holm correction_n30

| Policy | case30 MWh | case30 /day | case57 MWh | case57 /day | case118 MWh | case118 /day |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 68.35 (n=30) | 0.0 | 644.06 (n=30) | 0.0 | 2292.49 (n=30) | 0.0 |
| PSO reactive (1% margin) | 31.42 (n=30) | 29.9 | 493.71 (n=30) | 29.7 | 296.07 (n=30) | 40.8 |
| Reactive Immune-KS (1% margin) | 30.77 (n=30) | 30.0 | 494.64 (n=30) | 29.7 | 116.40 (n=30) | 41.5 |
| Paper 1 executor (Kalman, every step) | 40.52 (n=30) | 95.9 | 539.05 (n=30) | 95.9 | - | - |
| SHELM-triggered (15 min) | 30.08 (n=30) | 35.8 | 481.17 (n=30) | 32.7 | 102.70 (n=30) | 43.4 |
| Kalman point forecast, every step | 30.77 (n=30) | 95.9 | 491.13 (n=30) | 95.9 | 91.14 (n=30) | 95.9 |
| Kalman early dispatch (no learner, no alarm) | 43.43 (n=10) | 383.4 | 605.74 (n=10) | 383.4 | - | - |
| Kalman point early dispatch (no learner, no alarm) | 31.19 (n=30) | 383.4 | 464.42 (n=30) | 383.4 | 53.53 (n=30) | 383.4 |
| Heart early dispatch | 29.83 (n=30) | 141.4 | 457.96 (n=30) | 129.5 | 81.28 (n=30) | 175.9 |
| SHELM early dispatch | 29.82 (n=30) | 143.1 | 457.17 (n=30) | 131.1 | 82.29 (n=30) | 173.4 |
| SHELM early dispatch + memory | 29.76 (n=30) | 131.8 | 457.01 (n=30) | 126.3 | 81.08 (n=30) | 158.7 |
| Oracle (actual next hour) | 23.89 (n=30) | 382.6 | 420.98 (n=30) | 382.6 | 29.61 (n=10) | 382.6 |

Holm over m = 20 comparisons.

| System | Comparison | Mean diff | Better/worse | raw p | Holm p |
|---|---|---:|---:|---:|---:|
| case30 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -1.01 | 29/1 | 3.24e-06 | 3.89e-05 |
| case30 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -1.66 | 28/2 | 3.45e-05 | 0.000242 |
| case30 | SHELM early dispatch + memory vs Paper 1 executor (Kalman, every step) | -10.76 | 30/0 | 1.86e-09 | 3.73e-08 |
| case30 | SHELM early dispatch + memory vs Kalman point forecast, every step | -1.01 | 28/2 | 5.14e-06 | 4.63e-05 |
| case30 | SHELM early dispatch vs SHELM-triggered (15 min) | -0.26 | 15/15 | 0.465 | 1 |
| case30 | SHELM early dispatch vs Heart early dispatch | -0.01 | 18/12 | 0.626 | 1 |
| case30 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -1.37 | 29/1 | 3.73e-09 | 6.33e-08 |
| case57 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -37.63 | 30/0 | 1.86e-09 | 3.73e-08 |
| case57 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -36.70 | 27/3 | 2.61e-08 | 3.65e-07 |
| case57 | SHELM early dispatch + memory vs Paper 1 executor (Kalman, every step) | -82.05 | 30/0 | 1.86e-09 | 3.73e-08 |
| case57 | SHELM early dispatch + memory vs Kalman point forecast, every step | -34.12 | 29/1 | 9.31e-09 | 1.4e-07 |
| case57 | SHELM early dispatch vs SHELM-triggered (15 min) | -23.99 | 29/1 | 3.73e-09 | 6.33e-08 |
| case57 | SHELM early dispatch vs Heart early dispatch | -0.79 | 22/7 | 0.0369 | 0.185 |
| case57 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -7.25 | 22/8 | 0.0234 | 0.14 |
| case118 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -35.31 | 24/6 | 3.79e-06 | 3.89e-05 |
| case118 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -214.99 | 27/3 | 4.66e-08 | 6.05e-07 |
| case118 | SHELM early dispatch + memory vs Kalman point forecast, every step | -10.05 | 19/11 | 0.14 | 0.561 |
| case118 | SHELM early dispatch vs SHELM-triggered (15 min) | -20.41 | 27/3 | 3.24e-06 | 3.89e-05 |
| case118 | SHELM early dispatch vs Heart early dispatch | +1.01 | 12/18 | 0.516 | 1 |
| case118 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | +28.76 | 4/26 | 1.22e-05 | 9.75e-05 |
