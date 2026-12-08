# SHELM v4 — case30, test seeds 430-449 (n = 20), 1 FA/day, calibration 240-249

| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) |
|---|---:|---:|---:|---:|
| Heart 1 h | 0.719 +/- 0.052 | 0.815 | 35.8 | 1.22 |
| Heart multi-horizon + per-line | 0.733 +/- 0.057 | 0.823 | 34.2 | 1.28 |
| SHELM v3 (per-line) | 0.758 +/- 0.052 | 0.840 | 33.6 | 1.26 |
| Trees (per-line) | 0.757 +/- 0.060 | 0.846 | 33.9 | 1.31 |
| SHELM v4 (SHELM + trees) | 0.785 +/- 0.059 | 0.866 | 35.7 | 1.43 |

| v4 vs | Mean diff | Better / worse | Holm p |
|---|---:|---:|---:|
| SHELM v3 (per-line) | +0.028 | 17 / 2 | 0.000292 |
| Heart multi-horizon + per-line | +0.052 | 19 / 0 | 0.000263 |

Post hoc (not a criterion): thresholds set on the test seeds to exactly 1 FA/day pooled, so every method spends the same alarms.

| Method | Recall at matched 1 FA/day | FA/day |
|---|---:|---:|
| Heart 1 h | 0.681 | 0.99 |
| Heart multi-horizon + per-line | 0.703 | 0.98 |
| SHELM v3 (per-line) | 0.732 | 1.00 |
| Trees (per-line) | 0.726 | 0.99 |
| SHELM v4 (SHELM + trees) | 0.742 | 1.00 |

v4 - v3 at matched alarms: +0.009, 11/6 seeds, p 0.193
