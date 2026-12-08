# Pre-declared protocol: Web co-stimulation gate (signal 2)

Written and committed **before** any held-out seed was run. Numbers on test seeds 10–29 are reported whatever they show.

## Problem (from REVIEW_PART1_2.md)

After the label-leak fix, the Web cannot tell a 1-step wind blip from a real event: leave-one-seed-out Real-vs-Wind AUROC 0.688 (persistence-weighted) and 0.839 (unweighted), wind false-real rate 0.784 / 0.444.

Diagnosis on dev seeds 0–2 only:
- The causal anomaly-persistence count is at chance (AUROC 0.493). Heatwaves never trip the anomaly flag (persistence 0 in all cases), so the rule treats them as wind.
- Whole-grid deviation still holds 0.79 of its size one step after a wind blip (background weather drift dominates).
- What defines a blip is that the load **comes back**. At the bus with the largest jump b, Tb = |P[t+1,b] − P[t−1,b]| / |P[t,b] − P[t−1,b]| has median 0.09 for wind and 0.69–1.69 for real kinds (AUROC 0.822 alone).

## Mechanism (immune analogy: signal 1 + signal 2)

- Signal 1: holographic resonance margin m = best real-class similarity − wind similarity (unchanged).
- Signal 2: co-stimulation. The threat is confirmed if the load deviation survives one more step (Tb large), or the topology has changed (line out or generator off), which is itself a confirmed, persistent change.
- real_prob = sigmoid(4.5·m + β·clip(ln(Tb/τ), −3, 3) + B·topo).
- Cost: one 15-min step of confirmation latency. Heart warnings are ~1 h ahead, so this fits inside the lead time.

## Fixed parameters (set from dev seeds 0–2, not tuned further)

| Parameter | Value | Reason |
|---|---|---|
| τ | 0.5 | between wind median 0.09 and real-kind 10th percentiles 0.45–0.91 |
| β | 2.0 | gives ±1.4 logit at Tb = 2τ or τ/2, similar size to the margin term |
| B (topology) | 6.0 | topology changes are never wind |
| Latency | 1 step | — |
| Writes | persistence-weighted with the true outcome, as before | outcome is known once an event ends |

## Evaluation

- Modes: Unweighted (old), Persistence-weighted (old, leak-fixed), Co-stimulation (new). Same packets, same memory, same seeds.
- Dev: seeds 0–4 (already seen; reported for continuity only).
- **Test: fresh seeds 10–29**, leave-one-seed-out (19 seeds write, 1 seed queried), 20 folds.
- Primary: Real-vs-Wind AUROC and wind false-real rate (threshold 0.5). Secondary: real-event accuracy, all-class accuracy.
- Statistics: paired two-sided Wilcoxon over the 20 folds, Co-stimulation vs each old mode.
- Success: Co-stimulation AUROC > Unweighted, and wind false-real rate < Unweighted, both p < 0.05, with real-event accuracy not lower by more than 0.05.

## Known limits (stated now)

- Events are located from the label list (oracle segmentation); this measures classification of known events, not detection.
- Real events are observed up to 2 steps after onset, wind at its single step. Same as the existing harness.
- Synthetic IEEE 30-bus data from `body.py`.

---

## Run 1 result (seeds 10–29, as declared)

Success criteria met: AUROC 0.919 vs 0.706 unweighted (20/20, p = 1.9e-6); wind false-real 0.351 vs 0.459 (20/20, p = 8.8e-5); real-event accuracy 0.812 vs 0.746. Not in the criteria but reported: all-class accuracy 0.295 vs 0.560, because the class label ignores the gate, and the 0.5 cut-off still lets 35% of wind through.

## Run 2 (declared after Run 1, before any seed 30–49 or 100–104 was run)

Two changes, nothing else:
1. **Consistent label:** if real_prob < θ the label is `wind`; otherwise the best-scoring real class.
2. **Threshold θ** chosen on calibration seeds 100–104 only (leave-one-seed-out within them), as the value maximising Youden's J = (real events gated real) − (wind gated real), over a grid of 0.05..0.95 in steps of 0.05. The same θ procedure is applied to the Unweighted mode for a fair comparison (it also gets the consistent label).
- Test: fresh seeds 30–49, leave-one-seed-out (20 folds).
- Primary: all-class accuracy and wind false-real rate at θ. Secondary: real-event recall (real events gated real), real-event type accuracy, AUROC.
- Success: Co-stimulation beats Unweighted on all-class accuracy and wind false-real rate (p < 0.05), with real-event recall ≥ 0.80.

## Run 2 result (calibration 100–104, test 30–49, as declared)

**Declared success criteria not met.** All-class accuracy 0.741 vs 0.731 unweighted (12/6 folds, p = 0.45); wind false-real rate 0.268 vs 0.262 (p = 0.67).

Reported as found, not re-scored: the calibrated thresholds (θ = 0.85 co-stimulation, 0.65 unweighted) put both modes at about the same wind false-alarm rate, and at that rate co-stimulation gates **0.971** of real events as real against **0.688** (20/20 folds, p = 8.0e-5). AUROC 0.912 vs 0.754 (20/20, p = 1.9e-6). Real-event type accuracy is unchanged (0.846). The improvement is in real-event recall at matched false alarms, which Run 2 declared only as a secondary metric; all-class accuracy is dominated by the many wind blips and was a poor primary choice. A paper may state the recall result only as secondary, with this note.
