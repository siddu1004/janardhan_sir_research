# The HLM lymph node: a detailed account of the machine learning in paper 2

**HLM = Harmonious Learning Model.** In code, scripts and result files it carries its development name
`shelm` / "SHELM" (e.g. `shelm/run_v3.py`, policy "SHELM-triggered"); the two names mean the same model.

This document explains, in full, the learning system behind paper 2: what it predicts, how it is built,
how it is trained, how it is judged, what was tried and dropped, and what the tests show. Every number
is produced by a script in `immune_k_congestion/heartweb/` and the source file is named next to it.
All data are synthetic (IEEE 30/57/118-bus with simulated load rhythms, events and per-line ratings).

---

## 1. The job, in immune terms

| Immune role | Grid role | Code |
|---|---|---|
| Heart (rhythm) | forecasts each line's loading 15, 30, 45, 60 min ahead with AC power flow | `heartweb/heart.py` |
| **Lymph node (HLM)** | watches all lines, decides **which line will congest within the next hour** and raises an alarm | `heartweb/shelm/` |
| Priming signal | alarm → *which line, how soon, how severe* | `shelm/priming.py`, `shelm/severity.py` |
| **Bone marrow** | produces the immune-cell colony sized to the predicted severity **before** the overload | `bone_marrow.py` |
| Dendritic cells + memory | a congestion pattern already learned is not presented again | `shelm/actuator.py` (`DendriticMemory`) |
| Immune-KS cells | compute the corrective redispatch | `immune_cells.py` (`ImmuneKSolver`) |
| Photoelectric dimmer | the gate decides *whether* to act, alarm intensity decides *how much* | `shelm/closed_loop2.py` |

The lymph node is the prediction core. Its output is a per-line probability that a congestion episode
starts on that line in the next hour. A threshold per line turns it into an alarm.

## 2. Data

- **Simulator** (`heartweb/body.py`): 35 days per seed at 15-min steps (3360 steps), per-bus daily and
  weekly load rhythms, noise, heatwaves, demand spikes, short "wind" blips, generator trips and line
  outages; AC power flow at every step. IEEE 30, 57 and 118-bus (PyPower data; 57/118 use their own
  quadratic costs).
- **Per-line ratings**: the 99th-percentile flow on a reference seed (999, never trained or tested on)
  × U(0.96, 1.10). With one uniform limit only a handful of lines ever congest, which makes *where*
  trivial; per-line ratings give ~25 congesting lines on 30-bus.
- **Episode**: a line overloaded for ≥ 2 steps after ≥ 8 quiet steps (2 h). One-step blips are hard
  negatives, not episodes.
- **Label**: y = 1 on steps t with an onset in (t, t + 1 h]. Steps before short or repeated overloads
  are left out of training and are not counted as false alarms.
- **Seeds**: train 200–219, early stopping 220–224, calibration 240–249, test 400–429 (n = 30 per grid);
  closed loop on 400–409 (Run 1) and 410–419 (Run 2); severity head on fresh seeds 430–439.

## 3. Inputs (14 channels per line per step)

| Channel | Meaning |
|---|---|
| L_now, dL | loading now (flow/rating) and its 15-min change |
| L_heart1..3, L_heart | Heart forecast of loading at t + 15, 30, 45, 60 min |
| L_bus_from, L_bus_to | stress at the line's end buses |
| sys_load | total system load |
| vmin, sigma_min | lowest voltage; smallest singular value of the power-flow Jacobian (voltage stress) |
| topo_any, line_out | a topology change anywhere; this line out of service |
| nbr_heart | highest forecast on lines that share a bus (kept at zero in v3; no gain on dev) |

## 4. The HLM model (lymph-node core)

Score for line ℓ at step t:

    logit = b + G · core + (1 − G) · c0
    core  = Σ_{k,h} w_kh |m_kh| cos(arg m_kh − φ_kh)  +  Σ_k v_k D^{α_k} x_k  +  u · x
    G     = σ((E − Φ_ℓ)/κ) · (1 − exp(−T/T0))

1. **L1 phasor encoder.** A recursive sliding DFT (2-day exponential window) on loading now, the 1 h
   forecast and system load at the 24, 12, 8 and 6 h harmonics of the load rhythm, rotated to t + 1 h.
   The readout w·|m|·cos(arg m − φ) has a learnable phase φ (wrapped to (−π, π]). O(1) per step.
2. **L2 energy gate (photoelectric analogy).** E = max(loading now, all Heart forecasts) is the
   "photon energy"; Φ_ℓ is a learned per-line "work function"; κ sets the sharpness; T counts steps
   with E > 0.85, so a short spike (wind) is damped by (1 − e^{−T/T0}). Below the work function the
   score sits at c0 whatever the other inputs say. This is the layer that matters most: removing it
   cut test recall by 0.435 in v1.
3. **L3 fractional memory.** A Grünwald–Letnikov operator (96 taps) with a learnable order α per
   channel in (−0.95, 0.95): α < 0 is long, power-law memory; α > 0 is a fractional trend.
4. **Heads.** Onset-within-1 h probability (main) and lead time (1–4 steps).

Why not a deep network: on the same inputs a GRU scored 0.122 lower recall in v1 and trained 10× slower;
an MLP core lost 0.012 on dev; gradient-boosted trees (below) tied.

## 5. Training

- **Loss (v2 onward): episode-level multiple-instance learning.** One positive term per episode, on the
  maximum logit over its warning window [onset − 1 h, onset − 15 min] (weight 20 × 4); negatives as
  weighted binary cross-entropy; lead-time MSE; extra weight on wind-blip negatives; L1 on the readout.
  This matches the metric: one alarm anywhere in the window is a hit. It gave most of the v2 gain
  (+0.036 over the step loss on the v2 test).
- **Optimiser:** Adam (lr 0.005, up to 80 epochs, early stopping on average precision of seeds
  220–224, patience 15). Phasors enter through Re/Im, so Wirtinger gradients reduce to real gradients.
- **Positive-only route (tested in v1):** nnPU with 50% of positives labelled reached 0.664 vs 0.677
  supervised — the model can learn from a database that stores only congestion records.

## 6. From score to alarm: the per-line alarm budget

A single threshold wastes alarms on a few noisy, small-rating lines. The allocator (`shelm/allocate.py`)
fits a greedy path on training seeds that, at each step, lowers the threshold of the line that buys the
most extra hits per extra false alarm. One index along that path is then set on 10 calibration seeds so
the pooled false-alarm rate equals the budget (1 per day). This added +0.017 recall in v2 and is shared
with the strongest non-learned baseline so the comparison is fair.

## 7. How the lymph node is judged

- **Right-line recall:** an alarm on the episode's line in [onset − 1 h, onset − 15 min].
- **False alarm:** a rising alarm edge with no overload of that line within the next hour.
- **Lead:** minutes from first alarm to onset (misses count 0 in "lead, misses = 0").
- **Recall by cause:** load rhythm, heatwave, topology (a trip or outage inside the warning window —
  not predictable from load data).
- **Statistics:** paired two-sided Wilcoxon over the 30 test seeds; Holm correction over the primary
  comparisons. Every protocol was committed before its test seeds were run.

## 8. Version history (all pre-declared, all reported as found)

| Version | Change | Test result |
|---|---|---|
| v1 (30-bus, seeds 300–329) | phasor + gate + fractional memory | 0.677 vs Heart 1 h 0.675: **no win** (p = 0.64) |
| v2 (30-bus, seeds 330–359) | episode-level MIL loss + per-line budget | 0.717 vs 0.657 (Heart 1 h) and 0.680 (Heart multi-horizon + per-line); ran at 1.13 FA/day, matched-alarm gain ≈ +0.02 |
| v3 (30/57/118, seeds 400–429) | v2 model, 10 calibration seeds, three grids | see §9 |
| **v4 (30/57/118, seeds 430–449)** | 0.5 · HLM v3 logit + 0.5 · gradient-boosted-tree logit (standardized) | see §13 |

Tried on dev and dropped (reported so nobody repeats them): neighbour forecast input (+0.001), MLP core
(−0.012), 3-model ensemble (−0.007), damped heatwave trend in the Heart, fractional-order gradient
descent (its gain came with a looser threshold), FGSM adversarial training (−0.035). Gradient-boosted trees on 34 engineered features alone
(`shelm/lymph.py`: 0.713 vs 0.718) did not beat HLM, but blending the two did (0.745 on dev) — that is v4.

## 9. Results: prediction (test seeds 400–429, n = 30, budget 1 false alarm/day)

| Grid | Loading now | Heart 1 h | Heart multi-horizon + per-line | **HLM v3** | Test FA/day |
|---|---:|---:|---:|---:|---:|
| IEEE 30-bus | 0.148 | 0.707 | 0.722 | **0.751** | 1.29 |
| IEEE 57-bus | 0.059 | 0.476 | 0.539 | **0.594** | 1.08 |
| IEEE 118-bus | 0.023 | 0.502 | 0.610 | **0.629** | 1.11 |

HLM v3 beats every baseline on every grid (Holm p ≤ 3.2e-6). On 30-bus it overshot the false-alarm
budget on test (1.29/day), so part of that gain is extra alarms; on 57 and 118 it is inside the declared
band (0.8–1.2). On 118-bus with the per-line allocator, the learned model's edge over the physics
forecast is small (+0.019) but consistent.

**Where the misses are.** On 118-bus, recall on rhythm-driven onsets is 0.638, heatwave 0.653, and
topology 0.432. Trips and outages inside the hour cannot be seen in load data; this is a ceiling for any
load-based predictor, not a model defect. Recall at 1 false alarm/day is therefore not near 95% on any
grid, and no honest change to the model gets it there: the remaining misses sit just below the
threshold (the forecast error at 1 h is ~1% of rating) or are caused by events the data cannot foresee.
Raising the budget raises recall (see `figures/fig_recall_budget.png`).

## 10. Results: lymph node → bone marrow priming

`results/priming.md` (test seeds 400–429, HLM v3 at 1 FA/day):

| Grid | Onsets | Primed in time | Lead if primed | Severity class from forecast exact | Under-provisioned |
|---|---:|---:|---:|---:|---:|
| 30-bus | 3297 | 0.750 | 44.5 min | 0.894 | 0.047 |
| 57-bus | 7624 | 0.595 | 43.0 min | 0.897 | 0.012 |
| 118-bus | 20258 | 0.634 | 40.0 min | 0.815 | 0.004 |

When primed, the bone marrow has ~40 minutes to produce the colony; an Immune-KS solve takes
milliseconds to a few hundred milliseconds, so production is never the bottleneck — detection is.
The learned severity head (`severity.py`, protocol `PROTOCOL_LYMPH_NODE.md`) is tested on fresh seeds
430–439; results are in §12.

## 11. Results: closed loop (HLM decides *when*, Immune-KS decides *how*)

See `results/closed_loop_run2_case*.md` and `figures/fig_closed_loop.png`. Run 2 (do-no-harm
acceptance, seeds 410–419, 7 days):

- **57-bus:** HLM-triggered 442.6 MWh overload vs reactive 551.4 (10/0 seeds, p = 0.002) and
  reactive with the same 3% margin 506.4 (10/0, p = 0.002). All criteria C1–C4 met.
- **118-bus:** HLM-triggered 30.7 MWh vs reactive 64.4 (9/1 seeds, p = 0.006): C1 met. Against
  reactive with the same 3% margin (48.1) it is 8/2 seeds, p = 0.064: C1b **not** met. Memory 43.8 →
  33.3 presentations/day (p = 0.002, C2 met); full system 33.0 vs 95.9/day for always-preventive at
  similar overload (29.6 vs 28.7 MWh, p = 0.19; C4 met). The dimmer did **not** lower cost (C3 fails).
- **30-bus:** every redispatch policy removes ~40% of what perfect foresight can remove; HLM-triggered
  is not better than reactive (41.2 vs 41.6 MWh, p = 0.56). The gain on 30-bus is efficiency.
- Closed-loop triggers use HLM v3 (the v4 test came after Run 2).
- **Dendritic memory:** solver presentations 35.9 → 30.0/day (30-bus) and 33.8 → 32.2/day (57-bus),
  p = 0.002, no added overload.
- **Full system vs running Immune-KS every step:** 30 vs 96 presentations/day at equal overload.
- **Intensity dimmer:** lower redispatch cost, small (−$1.2/week on 30-bus, −$201/week on 57-bus).

## 12. Bone-marrow severity decision on fresh seeds 430–439

Protocol: `PROTOCOL_LYMPH_NODE.md` (two amendments, both made on training seeds before the test).
Decision: classify the worst of measured and forecast loadings, inflated by a safety margin chosen on
training seeds (smallest margin with ≥ 0.98 adequate provisioning). The colony is rebuilt from the
latest lymph-node signal before onset.

| Grid | Primed onsets | Margin | **Adequate** | Worst seed | First signal | Exact (margin rule) | Exact (trees) | B-cells dispensed / needed / emergency |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 30-bus | 896 | 0.5% | **1.000** | 1.000 | 0.994 | 0.801 | 0.945 | 22.6 / 21.0 / 28 |
| 57-bus | 1620 | 0% | **0.993** | 0.978 | 0.990 | 0.835 | 0.934 | 18.1 / 17.4 / 21 |
| 118-bus | 4979 | 0% | **0.999** | 0.992 | 0.994 | 0.716 | 0.952 | 19.4 / 18.5 / 21 |

The bone marrow produces an adequate colony for 99.3–100% of primed onsets on every grid, while
dispensing 7–19% fewer B-cells than an always-emergency colony and within 4–8% of what was needed.
A gradient-boosted classifier predicts the exact class for 93–95%; the exact class at the onset step
is not fully predictable (it hinges on whether a second line crosses its rating at that step).

What did not work on dev: tuning the tree classifier to the same adequacy target forced it to
over-produce almost always (exact 0.20 on 30-bus); training on every onset, including ones the lymph
node never catches, capped adequacy at 0.95.

## 13. HLM v4: HLM + gradient-boosted trees (test seeds 430–449, n = 20)

Protocol: `PROTOCOL_HLM_V4.md`, declared after dev and before the test. Model: `shelm/lymph.py`
(HistGradientBoosting, 400 trees, 63 leaves, 34 features: the four forecasts and their exceedance
scores in units of forecast error, yesterday's loading, recent maxima, photoelectric energy and its
persistence, time of day, Jacobian stress, neighbour stress and a per-line prior), cross-fitted on training seeds (4 folds), blended
50/50 with HLM v3 on standardized logits, then the same per-line alarm-budget allocator.

| Grid | Heart MH + per-line | HLM v3 | Trees | **HLM v4** | v4 FA/day | v4 any line | Matched 1 FA/day: v4 vs v3 |
|---|---:|---:|---:|---:|---:|---:|---|
| 30-bus | 0.733 | 0.758 | 0.757 | **0.785** | 1.43 | 0.866 | 0.742 vs 0.732 (p 0.19) |
| 57-bus | 0.572 | 0.618 | 0.623 | **0.650** | 1.01 | 0.831 | 0.648 vs 0.620 (p 2.0e-4) |
| 118-bus | 0.631 | 0.648 | 0.669 | **0.680** | 0.90 | 0.928 | 0.688 vs 0.648 (p 1.9e-6) |

- V1 (v4 > v3) and V2 (v4 > Heart MH + per-line) met on every grid (Holm p ≤ 2.9e-4).
- V3 (FA/day in 0.8–1.2) fails on 30-bus (1.43): there the gain is mostly extra alarms; at equal
  alarms v4 and v3 are tied. On 57 and 118-bus the gain holds at equal alarms.
- Recall cannot reach 95% at one false alarm per day: trip/outage-driven onsets are invisible in load
  data. The any-line warning reaches 0.83–0.93; more alarms buy more recall (fig_recall_budget).
- Priming, severity and closed-loop results above used v3 alarms; v4 changes which onsets are primed,
  not the severity rule.

## 14. Early dispatch under ramp limits, and three generations (Run 3, seeds 410–419)

Protocol: `immune_k_congestion/heartweb/PROTOCOL_EARLY_DISPATCH.md`; code `shelm/closed_loop3.py`,
`shelm/generations.py`. Runs 1–2 let generators jump to any set-point in one step, so a warning could not
buy time. Run 3 ramps the redispatch offset at ≤ 0.075 Pmax per 15-min step. On an HLM alarm, Immune-KS
solves for each forecast 15–60 min ahead and starts moving now, just far enough that each later remedy
stays reachable ("get the colony ready"). Margin 1% for every policy (chosen on dev seeds 200–203,
where 3% was the main loss). The PSO baseline of paper 1 runs in the same loop.

Overload energy (MWh / 7 days, mean of 10 seeds):

| Controller | 30-bus | 57-bus | 118-bus |
|---|---:|---:|---:|
| ED only | 68.2 | 964 | 2400 |
| Base paper: PSO, reactive | 32.4 | 573 | 337.8 |
| Paper 1: Immune-KS, reactive | 31.7 | 566 | 106.4 |
| Immune-KS + HLM, 15-min trigger | 30.7 | 547 | 95.1 |
| Immune-KS + HLM, early dispatch | 30.6 | 522 | 73.3 |
| **Paper 2: + dendritic memory** | **30.6** | **522** | **72.0** |
| Oracle (actual next hour) | 24.2 | 457 | 29.6 |

- E1 (early dispatch < reactive Immune-KS): met on 30-bus (9/1, p 0.004), 57-bus (10/0, p 0.002) and 118-bus (8/2, −33.1 MWh, p 0.049).
- E2 (early < 15-min trigger): 57-bus met (10/0, −24.8 MWh); 118-bus met (9/1, −21.8 MWh, p 0.014); 30-bus tie (p 0.85).
- E3 (HLM early < Heart early): not met (30-bus tie; 57-bus 9/1, p 0.084; 118-bus 5/5, p 0.77).
- E4 (memory: fewer presentations, overload ≤ +2%): met on all three (118-bus: 160 vs 176/day, p 0.002).
- Paper 2 vs paper 1: 10/0 seeds on 30- and 57-bus, 8/2 on 118-bus (−34.4 MWh, p 0.014); vs PSO: 9/1 (30-bus), 10/0 (57-bus), 10/0 (118-bus, −265.9 MWh).
- Paper 1 vs PSO: not distinguishable on 30/57-bus (p 0.11, 0.70); on 118-bus Immune-KS is far better (106.4 vs 337.8, 10/0, p 0.002).
- Cost: ~134 (57-bus) and ~160 (118-bus) solver presentations/day for early dispatch vs ~31 and ~42 reactive (118-bus oracle 383).
- Slow ramp (0.25%/min, 30-bus only): reactive 1% 33.25, HLM early 32.31, + memory 32.25, oracle 26.10 MWh; early vs reactive 9/1, p 0.0098; early vs 15-min tie.
- Open issue: on 118-bus every controlled policy reports a large negative extra cost vs ED (about −$100k/week); this is not physical and is under investigation. Cost is not used in any claim.
