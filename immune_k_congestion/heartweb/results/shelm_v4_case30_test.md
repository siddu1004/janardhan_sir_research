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
