# Forecast-Equipped PSO vs Immune-KS Executor (n = 30 seeds, IEEE 30-bus)

Separates (1) Kalman forecast envelope, (2) redispatch optimizer (Corrected PSO vs Immune-KS), and (3) stress-weighted vs uniform margins on identical trajectories.

## 1. Main Comparison (30 seeds)

| Method | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | Mean / Med step (ms) | p vs Full method |
|---|---:|---:|---:|---:|---:|---:|---:|
| Corrected PSO, reactive | 21.24 ± 15.49 | 8.27 | 200.1 | 14.00 | 831.69 | 1812.5 / 1809.8 | 3.725e-09 |
| Corrected PSO + forecast envelope | 10.02 ± 7.57 | 4.50 | 296.7 | 14.00 | 839.32 | 3697.4 / 1825.2 | 0.0961 |
| Corrected PSO + envelope + uniform margin | 5.30 ± 4.47 | 1.80 | 320.4 | 14.00 | 847.46 | 2908.6 / 1836.9 | 3.148e-07 |
| Immune-KS (reactive) | 22.06 ± 16.35 | 8.23 | 185.4 | 14.00 | 833.07 | 43.9 / 31.1 | 1.863e-09 |
| Full method | 10.35 ± 3.11 | 2.10 | 257.8 | 9.40 | 849.67 | 130.1 / 99.0 | - |

## 2. Factor Decomposition (Paired Wilcoxon, n = 30)

- Forecast effect (PSO): PSO+envelope vs PSO reactive: 10.02 vs 21.24 MW (+52.8%), p = 1.863e-09
- Uniform margin effect (on PSO+env): PSO+env+unif vs PSO+env: 5.30 vs 10.02 MW (+47.1%), p = 2.552e-07
- Redispatch method effect (given forecast): Full Immune-KS vs PSO+env+unif: 10.35 vs 5.30 MW (-95.4%), p = 3.148e-07
- Forecast + margin effect (Immune-KS): Full method vs Immune-KS reactive: 10.35 vs 22.06 MW (+53.1%), p = 1.863e-09
- Stress-weighted vs uniform equal headroom (Immune-KS): 10.35 vs 13.64 MW (+24.1%), p = 2.563e-06
- Forecast PSO+env vs reactive Immune-KS: 10.02 vs 22.06 MW (+54.6%), p = 1.863e-09

## 3. First-10-Seed Continuity Slice (seeds 0..9)

| Method | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | p vs Full |
|---|---:|---:|---:|---:|---:|---:|
| Corrected PSO, reactive | 25.08 ± 19.53 | 8.30 | 203.6 | 14.00 | 831.37 | 0.001953 |
| Corrected PSO + forecast envelope | 12.04 ± 8.57 | 4.70 | 309.7 | 14.00 | 838.92 | 0.9219 |
| Corrected PSO + envelope + uniform margin | 6.65 ± 6.10 | 2.00 | 325.8 | 14.00 | 846.73 | 0.02734 |
| Immune-KS (reactive) | 26.04 ± 20.75 | 8.20 | 191.9 | 14.00 | 833.35 | 0.001953 |
| Full method | 10.56 ± 2.56 | 2.20 | 260.4 | 9.50 | 847.99 | - |

![forecast_pso](forecast_pso.png)
