# Forecast-Equipped PSO vs Immune-KS Executor (n = 30 seeds, IEEE 30-bus)

Separates (1) Kalman forecast envelope, (2) redispatch optimizer (Corrected PSO vs Immune-KS with new `use_hold=False` default), and (3) stress-weighted vs uniform margins on identical trajectories.

## 1. Main Comparison (30 seeds)

| Method | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Recall hits (cos) | Mean cost ($/hr) | Mean / Med step (ms) | Full better | p vs Full method |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Corrected PSO, reactive | 21.24 ± 15.49 | 8.27 | 200.1 | 14.00 | 0.00 (-) | 831.69 | 1058.5 / 1043.8 | 30/30 | 1.863e-09 |
| Corrected PSO + forecast envelope | 10.02 ± 7.57 | 4.50 | 296.7 | 14.00 | 0.00 (-) | 839.32 | 1457.6 / 1209.7 | 30/30 | 1.863e-09 |
| Corrected PSO + envelope + uniform margin | 5.30 ± 4.47 | 1.80 | 320.4 | 14.00 | 0.00 (-) | 847.46 | 1130.3 / 1137.2 | 18/30 | 0.1026 |
| Immune-KS (reactive) | 22.06 ± 16.35 | 8.23 | 185.4 | 14.00 | 0.00 (-) | 833.07 | 25.8 / 21.7 | 30/30 | 1.863e-09 |
| Full method | 4.24 ± 2.45 | 1.83 | 257.8 | 14.00 | 21.53 (0.99942) | 848.14 | 66.3 / 44.0 | - | - |

## 2. Factor Decomposition (Paired Wilcoxon, n = 30)

- Forecast effect (PSO): PSO+envelope vs PSO reactive: 10.02±7.57 vs 21.24±15.49 MW (+52.8%, 30/30 seeds lower vs 0/30), p = 1.863e-09
- Uniform margin effect (on PSO+env): PSO+env+unif vs PSO+env: 5.30±4.47 vs 10.02±7.57 MW (+47.1%, 27/30 seeds lower vs 3/30), p = 2.552e-07
- Redispatch method effect (given forecast): Full Immune-KS vs PSO+env+unif: 4.24±2.45 vs 5.30±4.47 MW (+20.0%, 18/30 seeds lower vs 11/30), p = 0.1026
- Forecast + margin effect (Immune-KS): Full method vs Immune-KS reactive: 4.24±2.45 vs 22.06±16.35 MW (+80.8%, 30/30 seeds lower vs 0/30), p = 1.863e-09
- Stress-weighted vs uniform equal headroom (Immune-KS): 4.24±2.45 vs 7.52±5.39 MW (+43.7%, 29/30 seeds lower vs 0/30), p = 2.563e-06
- Forecast PSO+env vs Full Immune-KS: 4.24±2.45 vs 10.02±7.57 MW (+57.7%, 30/30 seeds lower vs 0/30), p = 1.863e-09
- Hold effect (Immune-KS): Full (no hold) vs With hold: 4.24±2.45 vs 10.46±3.10 MW (+59.5%, 30/30 seeds lower vs 0/30), p = 1.863e-09

## 3. First-10-Seed Continuity Slice (seeds 0..9)

| Method | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | Full better | p vs Full |
|---|---:|---:|---:|---:|---:|---:|---:|
| Corrected PSO, reactive | 25.08 ± 19.53 | 8.30 | 203.6 | 14.00 | 831.37 | 10/10 | 0.001953 |
| Corrected PSO + forecast envelope | 12.04 ± 8.57 | 4.70 | 309.7 | 14.00 | 838.92 | 10/10 | 0.001953 |
| Corrected PSO + envelope + uniform margin | 6.65 ± 6.10 | 2.00 | 325.8 | 14.00 | 846.73 | 8/10 | 0.1055 |
| Immune-KS (reactive) | 26.04 ± 20.75 | 8.20 | 191.9 | 14.00 | 833.35 | 10/10 | 0.001953 |
| Full method | 4.09 ± 2.61 | 1.90 | 251.9 | 14.00 | 847.78 | - | - |

![forecast_pso](forecast_pso.png)
