# Pre-declared protocol: SHELM v1 (end-to-end pipeline on simulated data)

Written and committed **before** calibration seeds 225–229 or test seeds 300–329 were run. Test numbers are reported whatever they show.

## What was done before this file (dev only: train 200–219, validation 220–224)

- Data: per-line ratings (see `SHELM_V1.md`); episode = overload ≥ 30 min after ≥ 2 h quiet on that line.
- Dev findings that shaped v1 (all on validation seeds, thresholds set in-sample):
  - The canonical Heart forecast (1 h) alone: right-line recall 0.665 at 1 FA/day. Linear models on the same inputs (logistic with lags): 0.081. The relation is a sharp threshold, which the energy gate supplies (SHELM without gate: 0.203).
  - Steps before short or repeated overloads were negatives in training but are not false alarms in scoring; they are now left out of training (`features.ignore`).
  - Tried and dropped (no gain on dev): heart error correction (L_now − past forecast), per-line error-normalised score, alarm hold of 1–4 steps.
  - Added heart forecasts at 15/30/45 min as inputs (one AC power flow each) and, for fairness, a "Heart multi-horizon" baseline (max over the four forecasts).
  - Dev result with the frozen settings: SHELM 0.671, Heart 0.665, Heart multi-horizon 0.671 (n = 5, in-sample thresholds; not evidence).

## Frozen settings

SHELM: Adam lr 0.005, ≤ 80 epochs, early stop on validation AP (patience 15), positive weight 20, wind-negative extra weight 2, lead weight 0.05, L1 1e-4; phasor periods 24/12/8/6 h, λ = e^(−1/192); GL J = 96 taps, learnable α on 5 channels; gate threshold Φ per line (init 0.9), κ, T0 learnable; persistence counter at E > 0.85. Training seed 0, one run per method.

## Evaluation

- Train 200–219; early stopping on 220–224; **threshold per method on calibration seeds 225–229** as the smallest score with pooled FA/day ≤ budget; **test on fresh seeds 300–329 (n = 30)**.
- Budgets 0.5, 1, 2 FA/day; **primary 1 FA/day**.
- Methods: Loading now, Heart (1 h), Heart multi-horizon, Logistic (lags), GRU, SHELM; ablations −gate, −fractional, −phasor, −heart; nnPU with 50% of positives labelled; fractional-order GD; FGSM adversarial training (ε = 0.05).
- Primary metric: right-line episode recall at 1 FA/day. Secondary: any-line recall, lead time (misses = 0), test FA/day, wind share of FAs, step AP/AUROC, latency.
- Statistics: paired two-sided Wilcoxon over the 30 test seeds, SHELM vs each method; Holm over the five primary baselines (Loading now, Heart, Heart multi-horizon, Logistic, GRU).

## Success criteria

1. **Superiority (primary):** SHELM right-line recall at 1 FA/day > Heart (1 h), Holm p < 0.05. Expected to be close; dev shows a tie.
2. **Non-inferiority (secondary):** SHELM ≥ Heart multi-horizon − 0.03 in mean recall at 1 FA/day.
3. SHELM > Loading now, Logistic and GRU (Holm p < 0.05).
4. nnPU (50% labelled) within 0.05 of supervised SHELM (tests the positive-only database route).

## Known limits (stated now)

- Synthetic IEEE 30-bus data from `body.py`; ratings changed per line (physics unchanged).
- Generator trips and line outages that start at the onset step cannot be warned; they cap recall (dev: ~40% of Heart misses).
- No 50 Hz waveforms: "phasors" are load-rhythm harmonics; L0 echo probe, RL agents, Kuramoto and C_φ are not in v1.
- nnPU uses the true class prior from simulation.
