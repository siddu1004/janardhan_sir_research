# SHELM v4 — case118, test seeds 430-449 (n = 20), 1 FA/day, calibration 240-249

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) |
|---|---:|---:|---:|---:|
| Heart 1 h | 0.537 +/- 0.059 | 0.791 | 25.3 | 1.06 |
| Heart multi-horizon + per-line | 0.631 +/- 0.038 | 0.913 | 28.3 | 0.94 |
| SHELM v3 (per-line) | 0.648 +/- 0.036 | 0.914 | 26.3 | 1.00 |
| Trees (per-line) | 0.669 +/- 0.041 | 0.922 | 28.2 | 1.08 |
| SHELM v4 (SHELM + trees) | 0.680 +/- 0.040 | 0.928 | 28.1 | 0.90 |

| v4 vs | Mean diff | Better / worse | Holm p |
|---|---:|---:|---:|
| SHELM v3 (per-line) | +0.032 | 20 / 0 | 3.81e-06 |
| Heart multi-horizon + per-line | +0.049 | 20 / 0 | 3.81e-06 |

Post hoc (not a criterion): thresholds set on the test seeds to exactly 1 FA/day pooled, so every method spends the same alarms.

| Method | Recall at matched 1 FA/day | FA/day |
|---|---:|---:|
| Heart 1 h | 0.524 | 0.94 |
| Heart multi-horizon + per-line | 0.636 | 1.00 |
| SHELM v3 (per-line) | 0.648 | 1.00 |
| Trees (per-line) | 0.659 | 1.00 |
| SHELM v4 (SHELM + trees) | 0.688 | 0.99 |

v4 - v3 at matched alarms: +0.041, 20/0 seeds, p 1.91e-06
