# Three generations — case118_fresh_L: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 450-454 (n = 5), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 1942.32 +/- 1115.85 | 0.0% | 2685.4 | 9419.0 | 0.0 |
| Base paper: PSO, reactive | 227.71 +/- 112.74 | 88.3% | 344.2 | -3402.7 | 38.2 |
| Paper 1: Immune-KS, reactive | 108.40 +/- 26.17 | 94.4% | 232.0 | -88982.4 | 38.9 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 86.84 +/- 33.94 | 95.5% | 206.6 | -89601.2 | 147.4 |
| Oracle (actual next hour) | nan +/- nan | nan% | nan | nan | nan |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | -119.31 | 4 / 1 | 0.125 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -21.56 | 5 / 0 | 0.0625 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -140.87 | 4 / 1 | 0.125 |
