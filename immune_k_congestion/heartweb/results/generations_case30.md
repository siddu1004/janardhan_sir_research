# Three generations — case30: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 410-419 (n = 10), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 68.15 +/- 55.13 | 0.0% | 485.4 | -0.0 | 0.0 |
| Base paper: PSO, reactive | 32.42 +/- 29.57 | 52.4% | 239.1 | 57.2 | 30.7 |
| Paper 1: Immune-KS, reactive | 31.65 +/- 30.17 | 53.6% | 232.1 | 77.7 | 30.9 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 30.58 +/- 30.30 | 55.1% | 219.4 | 80.2 | 133.7 |
| Oracle (actual next hour) | 24.19 +/- 26.99 | 64.5% | 200.8 | 53.9 | 382.6 |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | -0.77 | 8 / 2 | 0.105 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -1.07 | 10 / 0 | 0.00195 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -1.84 | 9 / 1 | 0.0273 |
