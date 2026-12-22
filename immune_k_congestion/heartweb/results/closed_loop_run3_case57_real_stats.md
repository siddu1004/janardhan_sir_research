# case57 real load (seeds 500-509), paired Wilcoxon on overload MWh, uncorrected

Full = SHELM early dispatch + memory. Computed from closed_loop_run3_case57_real{,_recal}.csv.

Synthetic thresholds:
| Comparison | Mean diff | Better/worse | p |
|---|---:|---:|---:|
| Full vs Reactive IK (1%) | -12.37 | 10/0 | 0.00195 |
| Full vs Heart early | -0.84 | 7/3 | 0.105 |
| Full vs Kalman point, every step | -17.16 | 10/0 | 0.00195 |
| Full vs Kalman point early (no alarm) | -17.62 | 10/0 | 0.00195 |
| Full vs Oracle | +40.61 | 0/10 | 0.00195 |

Recalibrated thresholds (v3recal_scores):
| Full vs Heart early | -1.10 | 10/0 | 0.00195 |
| Full vs Reactive IK (1%) | -12.55 | 10/0 | 0.00195 |
