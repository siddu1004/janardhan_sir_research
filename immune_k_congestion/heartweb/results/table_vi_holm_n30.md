# Table VI with Holm correction_n30

| Policy | case30 MWh | case30 /day | case57 MWh | case57 /day | case118 MWh | case118 /day |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 68.35 (n=30) | 0.0 | 644.06 (n=30) | 0.0 | 58843.96 (n=30) | 0.0 |
| PSO reactive (1% margin) | 31.42 (n=30) | 29.9 | 493.71 (n=30) | 29.7 | 342.39 (n=17) | 42.0 |
| Reactive Immune-KS (1% margin) | 30.77 (n=30) | 30.0 | 494.64 (n=30) | 29.7 | 5586.22 (n=30) | 65.6 |
| Paper 1 executor (Kalman, every step) | 43.18 (n=10) | 95.9 | 609.92 (n=10) | 95.9 | - | - |
| SHELM-triggered (15 min) | 30.08 (n=30) | 35.8 | 481.17 (n=30) | 32.7 | 3952.28 (n=30) | 66.8 |
| Kalman point forecast, every step | 30.77 (n=30) | 95.9 | 491.13 (n=30) | 95.9 | 4261.16 (n=30) | 95.9 |
| Kalman early dispatch (no learner, no alarm) | 43.43 (n=10) | 383.4 | 605.74 (n=10) | 383.4 | - | - |
| Kalman point early dispatch (no learner, no alarm) | 31.19 (n=30) | 383.4 | 464.42 (n=30) | 383.4 | 51.37 (n=10) | 383.4 |
| Heart early dispatch | 29.83 (n=30) | 141.4 | 457.96 (n=30) | 129.5 | 2362.70 (n=30) | 268.4 |
| SHELM early dispatch | 29.82 (n=30) | 143.1 | 457.17 (n=30) | 131.1 | 2362.77 (n=30) | 267.0 |
| SHELM early dispatch + memory | 29.76 (n=30) | 131.8 | 457.01 (n=30) | 126.3 | 2361.05 (n=30) | 251.3 |
| Oracle (actual next hour) | 24.19 (n=10) | 382.6 | 457.13 (n=10) | 382.6 | 29.61 (n=10) | 382.6 |

Holm over m = 20 comparisons.

| System | Comparison | Mean diff | Better/worse | raw p | Holm p |
|---|---|---:|---:|---:|---:|
| case30 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -1.01 | 29/1 | 3.24e-06 | 4.21e-05 |
| case30 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -1.66 | 28/2 | 3.45e-05 | 0.000311 |
| case30 | SHELM early dispatch + memory vs Paper 1 executor (Kalman, every step) | -12.61 | 10/0 | 0.00195 | 0.0156 |
| case30 | SHELM early dispatch + memory vs Kalman point forecast, every step | -1.01 | 28/2 | 5.14e-06 | 6.17e-05 |
| case30 | SHELM early dispatch vs SHELM-triggered (15 min) | -0.26 | 15/15 | 0.465 | 1 |
| case30 | SHELM early dispatch vs Heart early dispatch | -0.01 | 18/12 | 0.626 | 1 |
| case30 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -1.37 | 29/1 | 3.73e-09 | 7.08e-08 |
| case57 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -37.63 | 30/0 | 1.86e-09 | 3.73e-08 |
| case57 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -36.70 | 27/3 | 2.61e-08 | 4.17e-07 |
| case57 | SHELM early dispatch + memory vs Paper 1 executor (Kalman, every step) | -87.82 | 10/0 | 0.00195 | 0.0156 |
| case57 | SHELM early dispatch + memory vs Kalman point forecast, every step | -34.12 | 29/1 | 9.31e-09 | 1.58e-07 |
| case57 | SHELM early dispatch vs SHELM-triggered (15 min) | -23.99 | 29/1 | 3.73e-09 | 7.08e-08 |
| case57 | SHELM early dispatch vs Heart early dispatch | -0.79 | 22/7 | 0.0369 | 0.185 |
| case57 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -7.25 | 22/8 | 0.0234 | 0.14 |
| case118 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -3225.17 | 27/3 | 4.66e-08 | 6.52e-07 |
| case118 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -257.75 | 17/0 | 1.53e-05 | 0.000168 |
| case118 | SHELM early dispatch + memory vs Kalman point forecast, every step | -1900.10 | 25/5 | 1.6e-05 | 0.000168 |
| case118 | SHELM early dispatch vs SHELM-triggered (15 min) | -1589.51 | 29/1 | 2.61e-08 | 4.17e-07 |
| case118 | SHELM early dispatch vs Heart early dispatch | +0.07 | 7/10 | 0.831 | 1 |
| case118 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | +21.98 | 3/7 | 0.131 | 0.523 |
