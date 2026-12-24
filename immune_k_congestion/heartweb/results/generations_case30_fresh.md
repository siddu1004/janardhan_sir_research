# Three generations — case30_fresh: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 450-469 (n = 20), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 68.46 +/- 63.85 | 0.0% | 453.2 | -0.0 | 0.0 |
| Base paper: PSO, reactive | 30.92 +/- 30.05 | 54.8% | 211.7 | 48.3 | 29.5 |
| Paper 1: Immune-KS, reactive | 30.33 +/- 29.99 | 55.7% | 204.6 | 57.2 | 29.5 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 29.35 +/- 30.37 | 57.1% | 186.1 | 60.8 | 130.9 |
| Oracle (actual next hour) | nan +/- nan | nan% | nan | nan | nan |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | -0.59 | 17 / 3 | 0.00365 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -0.98 | 19 / 1 | 0.000586 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -1.57 | 19 / 1 | 0.000708 |
