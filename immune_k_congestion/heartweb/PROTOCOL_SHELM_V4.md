# Pre-declared protocol: SHELM v4 (lymph node = SHELM + gradient-boosted trees)

Committed before seeds 440-449 are built and before any v4 score exists on seeds 430-449.

## Dev (30-bus, train 200-219, dev 220-224, in-sample thresholds; `dev4.py`, `dev4_ens.py`)
SHELM v3 per-line 0.718; trees alone (`lymph.py`, 34 features incl. per-line heart-error spread,
yesterday's loading, time of day) 0.713; blend of standardized logits: w_shelm 0.3 -> 0.716,
**0.5 -> 0.745**, 0.7 -> 0.735 (FA 0.96-0.99/day). The rule declared in PROTOCOL_LYMPH_NODE.md
(adopt a blend only if dev gain >= 0.01) is met, so v4 = 0.5 SHELM + 0.5 trees.
The weight was picked on dev from three values; the test below is the check.

## Test (each grid: 30, 57, 118-bus)
- Train 200-219; SHELM early stopping 220-224; trees cross-fitted on training seeds (4 folds) for the
  per-line allocator path, full model for all other seeds; standardization from training seeds.
- Thresholds: per-line path on training seeds, budget set on calibration seeds 240-249.
- **Test seeds 430-449 (n = 20)** (430-439 were used only for the severity decision, never for prediction).
- Methods: Heart 1 h; Heart multi-horizon + per-line; SHELM v3 (per-line); trees (per-line); **SHELM v4**.
- Primary: right-line recall at 1 FA/day. Paired Wilcoxon, Holm over (SHELM v3, Heart multi-horizon + per-line).

## Criteria
- V1: v4 > SHELM v3, Holm p < 0.05, on each grid.
- V2: v4 > Heart multi-horizon + per-line, Holm p < 0.05, on each grid.
- V3: test FA/day within 0.8-1.2 on each grid (reported for every method).
If V1 fails on a grid, SHELM v3 stays the lymph node there and the paper says so.

## Added after the 30-bus test (post hoc, not a criterion)
30-bus: v4 0.785 vs v3 0.758 (Holm p 2.9e-4) and Heart MH + per-line 0.733 (2.6e-4), but test FA/day
1.43 (v3 1.26): V3 not met, part of the gain is extra alarms. Added: recall with thresholds set on the
test seeds to exactly 1 FA/day for every method (matched alarms), reported alongside. 30 and 57-bus
are re-run with this addition after 118-bus; the declared numbers do not change.
