# Three generations — case57_fresh: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)

Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds 450-469 (n = 20), last 7 days. Synthetic data.

| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver calls / day |
|---|---:|---:|---:|---:|---:|
| ED only (no control) | 483.94 +/- 575.16 | 0.0% | 934.4 | 4712.9 | 0.0 |
| Base paper: PSO, reactive | 454.14 +/- 541.43 | 6.2% | 806.9 | 8740.8 | 28.9 |
| Paper 1: Immune-KS, reactive | 459.13 +/- 539.45 | 5.1% | 809.0 | 11535.9 | 29.0 |
| Paper 2: Immune-KS + HLM lymph node (early dispatch + memory) | 424.46 +/- 542.15 | 12.3% | 772.4 | 10908.1 | 123.1 |
| Oracle (actual next hour) | nan +/- nan | nan% | nan | nan | nan |

| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |
|---|---:|---:|---:|
| Reactive Immune-KS (1% margin) vs PSO reactive (1% margin) | +4.99 | 7 / 13 | 0.177 |
| SHELM early dispatch + memory vs Reactive Immune-KS (1% margin) | -34.67 | 20 / 0 | 1.91e-06 |
| SHELM early dispatch + memory vs PSO reactive (1% margin) | -29.68 | 17 / 3 | 2.67e-05 |
