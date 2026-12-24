# Table VI with Holm correction_n20fresh

| Policy | case30 MWh | case30 /day | case57 MWh | case57 /day | case118 MWh | case118 /day |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 68.46 (n=20) | 0.0 | 483.94 (n=20) | 0.0 | 2855.46 (n=7) | 0.0 |
| PSO reactive (1% margin) | 30.92 (n=20) | 29.5 | 454.14 (n=20) | 28.9 | - | - |
| Reactive Immune-KS (1% margin) | 30.33 (n=20) | 29.5 | 459.13 (n=20) | 29.0 | 149.76 (n=7) | 43.4 |
| Paper 1 executor (Kalman, every step) | - | - | - | - | - | - |
| SHELM-triggered (15 min) | 29.77 (n=20) | 35.7 | 448.19 (n=20) | 31.9 | 132.54 (n=7) | 45.4 |
| Kalman point forecast, every step | 30.07 (n=20) | 95.9 | 455.57 (n=20) | 95.9 | 124.42 (n=7) | 95.9 |
| Kalman early dispatch (no learner, no alarm) | - | - | - | - | - | - |
| Kalman point early dispatch (no learner, no alarm) | 30.63 (n=20) | 383.4 | 430.82 (n=20) | 383.4 | - | - |
| Heart early dispatch | 29.43 (n=20) | 141.6 | 425.27 (n=20) | 126.3 | 103.55 (n=7) | 184.3 |
| SHELM early dispatch | 29.40 (n=20) | 142.9 | 424.59 (n=20) | 127.8 | 104.54 (n=7) | 181.6 |
| SHELM early dispatch + memory | 29.35 (n=20) | 130.9 | 424.46 (n=20) | 123.1 | 102.76 (n=7) | 168.0 |
| Oracle (actual next hour) | - | - | - | - | - | - |

Holm over m = 16 comparisons.

| System | Comparison | Mean diff | Better/worse | raw p | Holm p |
|---|---|---:|---:|---:|---:|
| case30 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -0.98 | 19/1 | 0.000586 | 0.00644 |
| case30 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -1.57 | 19/1 | 0.000708 | 0.00708 |
| case30 | SHELM early dispatch + memory vs Kalman point forecast, every step | -0.71 | 18/2 | 0.00102 | 0.00915 |
| case30 | SHELM early dispatch vs SHELM-triggered (15 min) | -0.37 | 11/9 | 0.294 | 0.883 |
| case30 | SHELM early dispatch vs Heart early dispatch | -0.02 | 12/8 | 0.43 | 0.883 |
| case30 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -1.23 | 19/1 | 3.81e-06 | 5.72e-05 |
| case57 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -34.67 | 20/0 | 1.91e-06 | 3.05e-05 |
| case57 | SHELM early dispatch + memory vs PSO reactive (1% margin) | -29.68 | 17/3 | 2.67e-05 | 0.00032 |
| case57 | SHELM early dispatch + memory vs Kalman point forecast, every step | -31.10 | 19/1 | 9.54e-06 | 0.000124 |
| case57 | SHELM early dispatch vs SHELM-triggered (15 min) | -23.59 | 19/1 | 3.81e-06 | 5.72e-05 |
| case57 | SHELM early dispatch vs Heart early dispatch | -0.67 | 13/6 | 0.184 | 0.737 |
| case57 | SHELM early dispatch vs Kalman point early dispatch (no learner, no alarm) | -6.22 | 15/5 | 0.0583 | 0.291 |
| case118 | SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -47.00 | 6/1 | 0.0312 | 0.188 |
| case118 | SHELM early dispatch + memory vs Kalman point forecast, every step | -21.66 | 7/0 | 0.0156 | 0.125 |
| case118 | SHELM early dispatch vs SHELM-triggered (15 min) | -28.00 | 7/0 | 0.0156 | 0.125 |
| case118 | SHELM early dispatch vs Heart early dispatch | +1.00 | 2/5 | 0.469 | 0.883 |
