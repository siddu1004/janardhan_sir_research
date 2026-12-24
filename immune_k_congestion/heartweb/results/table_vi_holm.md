# Table VI with Holm correction

| Policy | case30 MWh | case30 /day | case57 MWh | case57 /day | case118 MWh | case118 /day |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 68.15 (n=10) | 0.0 | 964.31 (n=10) | 0.0 | 2400.01 (n=10) | 0.0 |
| PSO reactive (1% margin) | 32.42 (n=10) | 30.7 | 572.84 (n=10) | 31.2 | 337.80 (n=10) | 41.5 |
| Reactive Immune-KS (1% margin) | 31.65 (n=10) | 30.9 | 565.65 (n=10) | 31.2 | 106.39 (n=10) | 41.9 |
| Paper 1 executor (Kalman, every step) | 43.18 (n=10) | 95.9 | 609.92 (n=10) | 95.9 | - | - |
| SHELM-triggered (15 min) | 30.69 (n=10) | 35.8 | 547.12 (n=10) | 34.3 | 95.12 (n=10) | 44.0 |
| Kalman point forecast, every step | 32.18 (n=10) | 95.9 | 562.24 (n=10) | 95.9 | 85.58 (n=10) | 95.9 |
| Kalman early dispatch (no learner, no alarm) | 43.43 (n=10) | 383.4 | 605.74 (n=10) | 383.4 | - | - |
| Kalman point early dispatch (no learner, no alarm) | 32.31 (n=10) | 383.4 | 531.64 (n=10) | 383.4 | 51.37 (n=10) | 383.4 |
| Heart early dispatch | 30.63 (n=10) | 140.9 | 523.35 (n=10) | 135.9 | 73.83 (n=10) | 178.1 |
| SHELM early dispatch | 30.65 (n=10) | 143.4 | 522.33 (n=10) | 137.8 | 73.34 (n=10) | 175.6 |
| SHELM early dispatch + memory | 30.58 (n=10) | 133.7 | 522.09 (n=10) | 132.7 | 71.95 (n=10) | 160.2 |
| Oracle (actual next hour) | 24.19 (n=10) | 382.6 | 457.13 (n=10) | 382.6 | 29.61 (n=10) | 382.6 |

Holm over m = 20 comparisons.

| System | Comparison | Mean diff | Better/worse | raw p | Holm p |
|---|---|---:|---:|---:|---:|
| case30 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -1.07 | 10/0 | 0.00195 | 0.0391 |
| case30 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -1.84 | 9/1 | 0.0273 | 0.219 |
| case30 | SHELM early dispatch + memory vs Paper 1 executor (Kalman, every step) | -12.61 | 10/0 | 0.00195 | 0.0391 |
| case30 | SHELM early dispatch + memory vs Kalman point forecast, every step | -1.60 | 10/0 | 0.00195 | 0.0391 |
| case30 | SHELM early dispatch vs SHELM-triggered (15 min) | -0.04 | 4/6 | 0.846 | 1 |
| case30 | SHELM early dispatch vs Heart early dispatch | +0.02 | 6/4 | 0.846 | 1 |
| case30 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -1.66 | 10/0 | 0.00195 | 0.0391 |
| case57 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -43.55 | 10/0 | 0.00195 | 0.0391 |
| case57 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -50.75 | 10/0 | 0.00195 | 0.0391 |
| case57 | SHELM early dispatch + memory vs Paper 1 executor (Kalman, every step) | -87.82 | 10/0 | 0.00195 | 0.0391 |
| case57 | SHELM early dispatch + memory vs Kalman point forecast, every step | -40.15 | 10/0 | 0.00195 | 0.0391 |
| case57 | SHELM early dispatch vs SHELM-triggered (15 min) | -24.80 | 10/0 | 0.00195 | 0.0391 |
| case57 | SHELM early dispatch vs Heart early dispatch | -1.02 | 9/1 | 0.084 | 0.588 |
| case57 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -9.31 | 7/3 | 0.275 | 1 |
| case118 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -34.44 | 8/2 | 0.0137 | 0.137 |
| case118 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -265.85 | 10/0 | 0.00195 | 0.0391 |
| case118 | SHELM early dispatch + memory vs Kalman point forecast, every step | -13.63 | 5/5 | 0.492 | 1 |
| case118 | SHELM early dispatch vs SHELM-triggered (15 min) | -21.78 | 9/1 | 0.0137 | 0.137 |
| case118 | SHELM early dispatch vs Heart early dispatch | -0.49 | 5/5 | 0.77 | 1 |
| case118 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | +21.98 | 3/7 | 0.131 | 0.785 |
