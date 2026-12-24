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

---

## Test result (calibration 225–229, test 300–329, n = 30, as declared)

| Criterion | Result | Met? |
|---|---|---|
| 1. SHELM > Heart (1 h) at 1 FA/day | 0.677 vs 0.675, +0.001, 14/11 seeds, Holm p = 0.64 | **No** |
| 2. SHELM ≥ Heart multi-horizon − 0.03 | 0.677 vs 0.684 (margin floor 0.654) | Yes |
| 3. SHELM > Loading now, Logistic, GRU | +0.549, +0.606, +0.122; 30/0 seeds each; Holm p ≤ 5.2e-6 | Yes |
| 4. nnPU (50% labelled) within 0.05 of SHELM | 0.664 vs 0.677 | Yes |

Reading: on this data SHELM matches the physics forecast it is built on; it does not beat it. Layers that carry weight (test, vs full SHELM): gate +0.435, heart input +0.315, fractional memory +0.025 (24/3 seeds, p = 2.9e-5), phasor +0.010 (p = 0.03). The learned model beats a GRU on the same inputs by 0.122 and trains 10× faster.

Not declared, reported as found: fractional-order GD reached 0.695 (19/7 seeds vs Adam, p = 0.004) but ran at 0.99 FA/day on test against 0.92 for Adam, so part of the gain is a looser threshold. Adopting it needs its own pre-declared run on fresh seeds. FGSM adversarial training lowered recall (0.642).
