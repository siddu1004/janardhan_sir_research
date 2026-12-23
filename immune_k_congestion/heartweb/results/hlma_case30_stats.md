# HLM-A (gate learned from Immune-KS decisions + load data), case30, seeds 410-419 + 450-469 (n = 30)

Gate trained on agent logs from seeds 400-409, 420-424, threshold on 425-429 (95% of Immune-KS moves).
Uncorrected paired Wilcoxon on overload MWh / 7 d. Baselines from the Run 3 cache (same seeds).

| Policy | Overload MWh | Presentations / day |
|---|---:|---:|
| ED only | 68.35 | 0.0 |
| Reactive Immune-KS (1%) | 30.77 | 30.0 |
| Kalman point forecast, every step | 30.77 | 95.9 |
| Kalman point early dispatch (no alarm) | 31.19 | 383.4 |
| Heart early dispatch | 29.83 | 141.4 |
| HLM early dispatch | 29.82 | 143.1 |
| HLM early dispatch + memory (full) | 29.76 | 131.8 |
| HLM-A preventive + memory | 29.43 | 136.6 |
| Oracle | 23.89 | 382.6 |

| HLM-A vs | Mean diff | Better/worse | p |
|---|---:|---:|---:|
| full (HLM + memory) | -0.333 | 18/12 | 0.084 |
| HLM early | -0.390 | 24/6 | 4.6e-4 |
| Heart early | -0.400 | 24/6 | 5.6e-4 |
| Kalman early (no alarm) | -1.763 | 29/1 | 3.7e-9 |
| Reactive Immune-KS | -1.345 | 30/0 | 1.9e-9 |
| Kalman point, every step | -1.343 | 28/2 | 1.0e-7 |
