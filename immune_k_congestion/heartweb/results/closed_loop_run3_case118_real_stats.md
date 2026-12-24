# case118 real load (seeds 500-509), full controller (HLM early dispatch + memory) vs each, overload MWh, uncorrected Wilcoxon

| vs | Mean diff | Better/worse | p |
|---|---:|---:|---:|
| Reactive Immune-KS (1%) | -22.87 | 10/0 | 0.00195 |
| Heart early dispatch | -0.99 | 7/3 | 0.275 |
| Kalman point forecast, every step | -15.99 | 10/0 | 0.00195 |
| Kalman point early dispatch (no alarm) | -2.76 | 6/4 | 0.232 |
| Oracle | +3.32 | 4/6 | 0.131 |
