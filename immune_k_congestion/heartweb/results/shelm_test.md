# SHELM v1 — test: thresholds on seeds 225-229, scored on seeds 300-329 (n = 30)

Synthetic IEEE 30-bus data (`body.py`, per-line ratings, see `SHELM_V1.md`). Horizon 1 h. Event-level metrics per `shelm/evaluate.py`; mean +/- sd over seeds.

## Primary: false-alarm budget 1.0 per day (threshold set on calibration seeds)

| Method | Recall (right line) | Recall (any line) | Lead, hits (min) | Lead, misses = 0 (min) | FA/day (test) | Wind share of FA | Step AP | Step AUROC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Loading now | 0.127 +/- 0.037 | 0.247 +/- 0.048 | 19.2 | 2.4 | 0.86 | 0.11 | 0.183 | 0.928 |
| Heart (rhythm+drift) | 0.675 +/- 0.073 | 0.755 +/- 0.060 | 48.1 | 32.5 | 0.84 | 0.14 | 0.679 | 0.953 |
| Heart multi-horizon | 0.684 +/- 0.074 | 0.763 +/- 0.064 | 46.2 | 31.6 | 0.93 | 0.17 | 0.676 | 0.953 |
| Logistic (lags) | 0.071 +/- 0.034 | 0.131 +/- 0.071 | 40.8 | 3.0 | 0.78 | 0.21 | 0.214 | 0.946 |
| GRU | 0.554 +/- 0.065 | 0.644 +/- 0.078 | 29.0 | 16.1 | 0.93 | 0.10 | 0.480 | 0.952 |
| SHELM | 0.677 +/- 0.071 | 0.763 +/- 0.062 | 46.0 | 31.1 | 0.92 | 0.15 | 0.683 | 0.946 |
| SHELM - gate | 0.242 +/- 0.063 | 0.334 +/- 0.085 | 51.2 | 12.3 | 0.95 | 0.09 | 0.324 | 0.948 |
| SHELM - fractional | 0.652 +/- 0.074 | 0.763 +/- 0.064 | 44.7 | 29.1 | 0.90 | 0.16 | 0.664 | 0.946 |
| SHELM - phasor | 0.667 +/- 0.073 | 0.747 +/- 0.060 | 44.8 | 29.8 | 0.92 | 0.18 | 0.670 | 0.946 |
| SHELM - heart | 0.361 +/- 0.062 | 0.532 +/- 0.064 | 46.5 | 16.8 | 0.89 | 0.18 | 0.458 | 0.944 |
| SHELM nnPU (50% labelled) | 0.664 +/- 0.067 | 0.740 +/- 0.056 | 45.6 | 30.3 | 0.88 | 0.16 | 0.676 | 0.945 |
| SHELM frac-order GD | 0.695 +/- 0.078 | 0.788 +/- 0.065 | 44.6 | 31.0 | 0.99 | 0.16 | 0.656 | 0.945 |
| SHELM adversarial | 0.642 +/- 0.079 | 0.746 +/- 0.065 | 46.0 | 29.5 | 0.90 | 0.16 | 0.680 | 0.946 |

## Recall (right line) at other budgets

| Method | 0.5 FA/day | 1.0 FA/day | 2.0 FA/day |
|---|---:|---:|---:|
| Loading now | 0.070 (FA 0.49) | 0.127 (FA 0.86) | 0.255 (FA 1.76) |
| Heart (rhythm+drift) | 0.584 (FA 0.46) | 0.675 (FA 0.84) | 0.760 (FA 1.85) |
| Heart multi-horizon | 0.556 (FA 0.46) | 0.684 (FA 0.93) | 0.770 (FA 1.92) |
| Logistic (lags) | 0.036 (FA 0.33) | 0.071 (FA 0.78) | 0.179 (FA 1.64) |
| GRU | 0.479 (FA 0.46) | 0.554 (FA 0.93) | 0.684 (FA 1.99) |
| SHELM | 0.577 (FA 0.48) | 0.677 (FA 0.92) | 0.757 (FA 1.84) |
| SHELM - gate | 0.156 (FA 0.50) | 0.242 (FA 0.95) | 0.369 (FA 1.82) |
| SHELM - fractional | 0.492 (FA 0.46) | 0.652 (FA 0.90) | 0.757 (FA 1.78) |
| SHELM - phasor | 0.570 (FA 0.52) | 0.667 (FA 0.92) | 0.762 (FA 2.00) |
| SHELM - heart | 0.163 (FA 0.45) | 0.361 (FA 0.89) | 0.480 (FA 1.97) |
| SHELM nnPU (50% labelled) | 0.562 (FA 0.42) | 0.664 (FA 0.88) | 0.749 (FA 2.00) |
| SHELM frac-order GD | 0.580 (FA 0.45) | 0.695 (FA 0.99) | 0.764 (FA 1.88) |
| SHELM adversarial | 0.535 (FA 0.48) | 0.642 (FA 0.90) | 0.758 (FA 1.92) |

## SHELM vs each method, recall (right line) at 1.0 FA/day

Paired two-sided Wilcoxon over seeds; Holm correction over the primary baselines (Loading now, Heart (rhythm+drift), Heart multi-horizon, Logistic (lags), GRU).

| Comparison | Mean diff | Better / worse seeds | p | Holm p (primary) |
|---|---:|---:|---:|---:|
| SHELM vs Loading now | +0.549 | 30 / 0 | 1.73e-06 | 5.2e-06 |
| SHELM vs Heart (rhythm+drift) | +0.001 | 14 / 11 | 0.638 | 0.638 |
| SHELM vs Heart multi-horizon | -0.008 | 10 / 18 | 0.179 | 0.358 |
| SHELM vs Logistic (lags) | +0.606 | 30 / 0 | 1.86e-09 | 9.31e-09 |
| SHELM vs GRU | +0.122 | 30 / 0 | 1.86e-09 | 9.31e-09 |
| SHELM vs SHELM - gate | +0.435 | 30 / 0 | 1.86e-09 | — |
| SHELM vs SHELM - fractional | +0.025 | 24 / 3 | 2.91e-05 | — |
| SHELM vs SHELM - phasor | +0.010 | 18 / 6 | 0.0299 | — |
| SHELM vs SHELM - heart | +0.315 | 30 / 0 | 1.86e-09 | — |
| SHELM vs SHELM nnPU (50% labelled) | +0.013 | 18 / 8 | 0.0361 | — |
| SHELM vs SHELM frac-order GD | -0.018 | 7 / 19 | 0.00394 | — |
| SHELM vs SHELM adversarial | +0.035 | 25 / 1 | 1.49e-05 | — |

## Training

| Model | Best validation AP | Train time (s) |
|---|---:|---:|
| GRU | 0.497 | 392.9 |
| SHELM | 0.701 | 38.5 |
| SHELM - gate | 0.325 | 75.8 |
| SHELM - fractional | 0.679 | 28.0 |
| SHELM - phasor | 0.696 | 54.5 |
| SHELM - heart | 0.461 | 20.3 |
| SHELM nnPU (50% labelled) | 0.699 | 58.9 |
| SHELM frac-order GD | 0.682 | 15.5 |
| SHELM adversarial | 0.694 | 71.1 |

## Latency (one CPU core budget, streaming, all 41 lines per step)

- SHELM online step: median 0.089 ms, p99 0.130 ms (seed 300; max |online - batch| score difference 2.64e-07).
- Heart forecasts + 4 AC power flows (h = 1..4) per step: 4.72 ms median (seed 300). This, not the model, dominates the step cost.
