# Three generations — case118: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 410-419 (n = 10), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 2400.01 +/- 1477.11 | 0.0% | 3079.0 | 9364.5 | 0.0 |
| Base paper: PSO, reactive | 337.80 +/- 171.26 | 85.9% | 438.3 | -3179.9 | 41.5 |
| Paper 1: Immune-KS, reactive | 106.39 +/- 27.89 | 95.6% | 231.0 | -97456.6 | 41.9 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 71.95 +/- 31.62 | 97.0% | 210.8 | -105682.7 | 160.2 |
| Oracle (actual next hour) | 29.61 +/- 18.74 | 98.8% | 221.9 | -113977.8 | 382.6 |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | -231.41 | 10 / 0 | 0.00195 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -34.44 | 8 / 2 | 0.0137 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -265.85 | 10 / 0 | 0.00195 |
