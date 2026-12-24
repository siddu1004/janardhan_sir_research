# Three generations — case57: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 410-419 (n = 10), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 964.31 +/- 1729.86 | 0.0% | 1074.6 | 4803.5 | 0.0 |
| Base paper: PSO, reactive | 572.84 +/- 573.49 | 40.6% | 943.8 | 9384.3 | 31.2 |
| Paper 1: Immune-KS, reactive | 565.65 +/- 526.91 | 41.3% | 944.4 | 11563.3 | 31.2 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 522.09 +/- 521.66 | 45.9% | 899.8 | 11165.2 | 132.7 |
| Oracle (actual next hour) | 457.13 +/- 415.80 | 52.6% | 854.1 | 9707.3 | 382.6 |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | -7.20 | 4 / 6 | 0.695 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -43.55 | 10 / 0 | 0.00195 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -50.75 | 10 / 0 | 0.00195 |
