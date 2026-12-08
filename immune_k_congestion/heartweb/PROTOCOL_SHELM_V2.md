# Pre-declared protocol: SHELM v2

Written and committed **before** calibration seeds 230–234 or test seeds 330–359 were run (all new; v1 used 225–229 and 300–329).

## Why v2 (prediction anatomy, `shelm/anatomy.py`, dev seeds 220–224, Heart 1 h at 1 FA/day)

| Cause at onset | Episodes | Recall |
|---|---:|---:|
| Rhythm | 445 | 0.809 |
| Heatwave | 81 | 0.556 |
| Topology change in the warning window (trip/outage) | 81 | 0.074 |
| Demand spike | 8 | 0.000 |

- The forecast is accurate (line-loading MAE 0.6% at 15 min, 1.0% at 1 h). Missed warnable episodes peak just under the threshold (median 0.006 below).
- False alarms cluster on a few lines with 5–6 MW ratings.
- So the loss is mostly in **where the threshold sits per line** and in **training on steps rather than episodes**.

Tried on dev and dropped: a damped residual trend in the Heart for heatwaves (area error 0.0141 → 0.0134, event recall 0.665 → 0.666); fractional-order GD (it barely moves the weights from their initial values; its v1 "gain" looks like an under-trained score, not a better optimiser).

## v2 changes (nothing else)

1. **Episode-level (multiple-instance) loss:** one positive term per episode, on the max logit over its warning window [onset − 1 h, onset − 15 min], weight 20 × 4; negatives unchanged. Matches the event metric: one alarm anywhere in the window is a hit.
2. **Per-line alarm-budget allocator** (`shelm/allocate.py`): per-line thresholds fitted on training seeds 200–219 by a greedy path (best extra hits per extra false alarm); one index along the path is set on calibration seeds for each budget.

All other settings as in `PROTOCOL_SHELM.md`. Dev (n = 5, in-sample thresholds): v2 0.710, Heart multi-horizon + per-line 0.689, SHELM v1 0.671, Heart 1 h 0.665.

## Evaluation

- Train 200–219, early stopping 220–224, **calibration 230–234, test 330–359 (n = 30)**.
- Methods: Heart 1 h; Heart multi-horizon (global, and + per-line); SHELM v1 (global, and + per-line); SHELM v2 MIL (global); **SHELM v2 (MIL + per-line)**.
- Primary: right-line recall at 1 FA/day. Secondary: 0.5 and 2 FA/day, any-line recall, lead (misses = 0), recall by cause (rhythm, heatwave, topology; warnable = rhythm + heatwave).
- Paired two-sided Wilcoxon over 30 seeds; Holm over three primary comparisons: Heart 1 h, Heart multi-horizon + per-line, SHELM v1.

## Success criteria

1. v2 > Heart 1 h and v2 > SHELM v1 (Holm p < 0.05).
2. v2 > Heart multi-horizon + per-line (Holm p < 0.05): the strongest non-learned baseline, with the same allocator. This is the test of whether learning adds anything.
3. Warnable recall of v2 ≥ 0.80.
