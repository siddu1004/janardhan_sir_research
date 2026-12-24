# SHELM v1 — dev: thresholds on seeds 220-224, scored on seeds 220-224 (n = 5)

Synthetic IEEE 30-bus data (`body.py`, per-line ratings, see `SHELM_V1.md`). Horizon 1 h. Event-level metrics per `shelm/evaluate.py`; mean +/- sd over seeds.

## Primary: false-alarm budget 1.0 per day (threshold set on calibration seeds)

| Method | Recall (right line) | Recall (any line) | Lead, hits (min) | Lead, misses = 0 (min) | FA/day (test) | Wind share of FA | Step AP | Step AUROC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.129 +/- 0.033 | 0.270 +/- 0.086 | 20.4 | 2.5 | 0.91 | 0.11 | 0.202 | 0.939 |
| Heart (rhythm+drift) | 0.665 +/- 0.059 | 0.763 +/- 0.060 | 49.8 | 33.0 | 0.93 | 0.13 | 0.685 | 0.964 |
| Heart multi-horizon | 0.671 +/- 0.065 | 0.761 +/- 0.066 | 46.9 | 31.4 | 0.96 | 0.17 | 0.685 | 0.964 |
| SHELM | 0.671 +/- 0.048 | 0.767 +/- 0.052 | 47.0 | 31.5 | 0.99 | 0.15 | 0.693 | 0.957 |
| SHELM - gate | 0.203 +/- 0.036 | 0.299 +/- 0.077 | 51.1 | 10.2 | 0.96 | 0.10 | 0.326 | 0.957 |
| SHELM - fractional | 0.622 +/- 0.066 | 0.737 +/- 0.079 | 45.8 | 28.4 | 0.96 | 0.16 | 0.673 | 0.957 |
| SHELM - phasor | 0.655 +/- 0.051 | 0.736 +/- 0.059 | 45.4 | 29.7 | 0.94 | 0.15 | 0.689 | 0.957 |

## Recall (right line) at other budgets

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.068 (FA 0.47) | 0.129 (FA 0.91) | 0.248 (FA 1.91) |
| Heart (rhythm+drift) | 0.558 (FA 0.50) | 0.665 (FA 0.93) | 0.754 (FA 1.89) |
| Heart multi-horizon | 0.519 (FA 0.45) | 0.671 (FA 0.96) | 0.758 (FA 1.97) |
| SHELM | 0.571 (FA 0.50) | 0.671 (FA 0.99) | 0.747 (FA 1.94) |
| SHELM - gate | 0.120 (FA 0.45) | 0.203 (FA 0.96) | 0.358 (FA 1.92) |
| SHELM - fractional | 0.445 (FA 0.50) | 0.622 (FA 0.96) | 0.754 (FA 1.94) |
| SHELM - phasor | 0.546 (FA 0.48) | 0.655 (FA 0.94) | 0.756 (FA 1.98) |

## Training

| Model | Best validation AP | Train time (s) |
|---|---:|---:|
| SHELM | 0.701 | 44.1 |
| SHELM - gate | 0.325 | 78.6 |
| SHELM - fractional | 0.679 | 30.3 |
| SHELM - phasor | 0.696 | 54.7 |

## Latency (one CPU core budget, streaming, all 41 lines per step)

- SHELM online step: median 0.092 ms, p99 0.134 ms (seed 220; max |online - batch| score difference 2.69e-07).
- Heart forecasts + 4 AC power flows (h = 1..4) per step: 5.00 ms median (seed 220). This, not the model, dominates the step cost.
