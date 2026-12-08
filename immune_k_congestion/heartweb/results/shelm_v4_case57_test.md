# SHELM v4 — case57, test seeds 430-449 (n = 20), 1 FA/day, calibration 240-249

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) |
|---|---:|---:|---:|---:|
| Heart 1 h | 0.524 +/- 0.065 | 0.740 | 24.5 | 1.02 |
| Heart multi-horizon + per-line | 0.572 +/- 0.064 | 0.781 | 26.0 | 0.85 |
| SHELM v3 (per-line) | 0.618 +/- 0.055 | 0.821 | 26.6 | 0.97 |
| Trees (per-line) | 0.623 +/- 0.050 | 0.810 | 25.0 | 1.01 |
| SHELM v4 (SHELM + trees) | 0.650 +/- 0.055 | 0.831 | 27.6 | 1.01 |

| v4 vs | Mean diff | Better / worse | Holm p |
|---|---:|---:|---:|
| SHELM v3 (per-line) | +0.031 | 19 / 0 | 0.000177 |
| Heart multi-horizon + per-line | +0.077 | 20 / 0 | 0.000177 |

Post hoc (not a criterion): thresholds set on the test seeds to exactly 1 FA/day pooled, so every method spends the same alarms.

| Method | Recall at matched 1 FA/day | FA/day |
|---|---:|---:|
| Heart 1 h | 0.508 | 0.93 |
| Heart multi-horizon + per-line | 0.595 | 0.98 |
| SHELM v3 (per-line) | 0.620 | 1.00 |
| Trees (per-line) | 0.622 | 0.98 |
| SHELM v4 (SHELM + trees) | 0.648 | 0.99 |

v4 - v3 at matched alarms: +0.028, 18/0 seeds, p 0.000196
