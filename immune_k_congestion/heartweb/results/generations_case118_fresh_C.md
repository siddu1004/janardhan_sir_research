# Three generations — case118_fresh_C: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 463-469 (n = 7), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 2855.46 +/- 1134.27 | 0.0% | 3623.1 | 9347.5 | 0.0 |
| Base paper: PSO, reactive | 348.95 +/- 111.76 | 87.8% | 486.7 | -1009.5 | 42.7 |
| Paper 1: Immune-KS, reactive | 149.76 +/- 93.08 | 94.8% | 305.0 | -81053.7 | 43.4 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 102.76 +/- 104.68 | 96.4% | 272.6 | -99204.9 | 168.0 |
| Oracle (actual next hour) | nan +/- nan | nan% | nan | nan | nan |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | -199.19 | 7 / 0 | 0.0156 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -47.00 | 6 / 1 | 0.0312 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -246.18 | 7 / 0 | 0.0156 |
