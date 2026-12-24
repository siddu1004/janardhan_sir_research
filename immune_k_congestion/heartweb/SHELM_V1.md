# SHELM v1: what was built from `HeartWeb_Algorithm.md`, and what was changed

Code: `heartweb/shelm/` (`data.py`, `features.py`, `model.py`, `train.py`, `evaluate.py`, `online.py`, `run.py`). Protocol: `PROTOCOL_SHELM.md`. Results: `results/shelm_dev.md`, `results/shelm_test.md`.

## Dataset changes (made so the data suits the model)

| Change | Why |
|---|---|
| Per-line ratings = 99th-percentile flow on a reference run (seed 999, never trained or tested on) × U(0.96, 1.10); lines below 5 MW keep 30 MW | With one 30 MW limit only 2–3 of 41 lines ever congest (17 episodes / month), so "where" is trivial. Now ~127 episodes / month on ~25 lines. Physics unchanged. |
| 35 days per seed, first 8 days history only | Heart needs 7 days for its rhythm fit. |
| Time-to-event labels: y = 1 if a qualifying onset is in (t, t+1 h], lead target 1–4 steps | Turns "congested" records into warn-ahead targets. |
| Episode = overload ≥ 30 min after ≥ 2 h quiet on that line | One-step wind blips are not episodes; they are the hard negatives. |
| Steps before short or repeated overloads left out of training | They are not false alarms in scoring either. |
| Positive-only database emulated: 50% of positives labelled, rest unlabelled (nnPU) | Matches the real database (congestion records only). |

## Layers: spec → v1

| Spec layer | v1 | Note |
|---|---|---|
| L0 echo probe | not built | Needs active probing; σ_min of the power-flow Jacobian is an input channel instead. |
| L1 phasor encoder (50 Hz harmonics) | recursive sliding DFT at 24/12/8/6 h on line loading, 1 h heart forecast, system load; O(1) per step | Power-flow snapshots have no 50 Hz waveform. Readout w·|m|·cos(∠m − φ) with learnable φ (wrapped to (−π, π]). |
| L2 Einstein energy gate | G = σ((E − Φ_line)/κ)·(1 − e^(−T/T0)); E = max(loading now, heart forecasts); T = steps with E > 0.85 | C_φ = 1 (no coherence term). Φ, κ, T0 learned. This is the layer that matters most (dev: without it recall falls from 0.67 to 0.20). |
| L3 fractional memory | Grünwald–Letnikov, 96 taps, learnable order α ∈ (−0.95, 0.95) per channel | α < 0 = long memory, α > 0 = fractional trend. |
| L4 Heart risk S(t) | canonical `heart.py` (rhythm + drift, k = 0) + AC power flow per horizon 15/30/45/60 min, per line | Dominates step latency (≈5 ms for 4 power flows). |
| L5 Web recall | not in v1 | The Web is a classifier of known events (see `REVIEW_PART1_2.md`); joining it needs detection first. |
| L6 RL agents | not in v1 | A fixed alarm hold was tried as the simplest timing rule; no gain on dev. |
| Heads | onset-within-1 h probability, lead time (1–4 steps), location = per-line score | |
| Loss | weighted BCE or nnPU + lead MSE + wind-negative weight + L1 | Phase loss not used. |
| Optimisers | Adam (default); fractional-order GD (Caputo-type step); FGSM min–max | Phasors enter through Re/Im, so Wirtinger gradients reduce to ordinary real gradients. |

## Latency

The model step is O(P + K·J) per line (streaming version in `online.py`, checked to match the batch model). The heart's power flows are the main cost per step; see `results/shelm_test.md`.
