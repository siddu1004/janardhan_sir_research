# Protocol: SHELM as the lymph node, priming the bone marrow (paper 2)

Declared 2026-12-08, before any run on seeds 430-439.

## What the lymph node does
SHELM v3 (unchanged: `run_v3.py`, MIL loss, per-line thresholds at 1 false alarm/day, calibration seeds
240-249) watches every line. When it alarms on a line, the lymph node sends the bone marrow a priming
signal: *which line, how soon, how severe*. The bone marrow (Immune-KS `bone_marrow.py`) produces the
immune-cell colony for that severity before the overload starts.

## What was already seen (disclosed)
- `priming.py` on test seeds 400-429 (all three grids): primed share 0.750 / 0.595 / 0.634 (30/57/118),
  lead 44.5 / 43.0 / 40.0 min, severity class from the max-over-horizons heart forecast exact 0.894 /
  0.897 / 0.815, under-provisioned 0.047 / 0.012 / 0.004. Because these seeds were seen, the new
  severity head is tested on fresh seeds 430-439.
- Dev (4-fold CV by seed on training seeds 200-219, alarm 1-4 steps before onset, 30-bus): learned
  class head exact 0.880-0.881, rule 0.628 on the same rows. Exact class at the onset step is not
  reliably predictable (it hinges on whether a second line crosses its rating at that same step).

## Severity head (declared)
- `severity.py`: gradient-boosted classifier on forecast and measured network statistics at the alarm
  step; trained on training seeds 200-219 only.
- Decision: the smallest class whose probability of being exceeded is <= tau; tau is the largest value
  with cross-validated adequate provisioning >= 0.98 on training seeds (the bone marrow must not
  under-produce; over-production costs only solver time).
- **Primary metric:** adequate provisioning = predicted class >= actual class at onset, over primed
  onsets on fresh seeds 430-439.
- **Criteria (each grid):** S1 adequate provisioning >= 0.95; S2 mean B-cells dispensed below the
  always-emergency colony; S3 reported, not a criterion: exact class, over-provision rate, rule baseline.

## Lymph-node predictor variants (dev only)
- Gradient-boosted trees on 34 engineered per-line features (`lymph.py`, `dev4.py`), 30-bus dev seeds
  220-224: per-line recall 0.713 at FA 0.97 vs SHELM v3 dev 0.718. Not adopted. A SHELM + trees
  blend is adopted only if dev recall gains >= 0.01; otherwise SHELM v3 stays the lymph node.

## Fresh-seed scoring
`score_fresh.py` retrains SHELM v3 exactly as `run_v3.py` (same seeds, config) and must reproduce the
saved seed-400 scores (max abs diff reported); it then scores 430-439 with the saved 1 FA/day thresholds.

## Amendment 1 (before any test on seeds 430-439)

Dev finding (30-bus, cross-validated on training seeds, rows = every onset with the alarm placed 1-4
steps before it): the declared head could not reach 0.98 adequate provisioning at any tau (0.953 at
tau = 1e-4, with heavy over-provisioning; exact 0.88 at any lead). These rows include onsets the lymph
node never catches (trips, outages), which the bone marrow never sees. Changes:
1. The head is trained and tuned on the onsets SHELM actually alarms on, at SHELM's real alarm steps
   (training-seed scores from the same retrained SHELM v3, in-sample; thresholds as saved).
2. **Primary metric:** adequate provisioning from the **latest** lymph-node signal before onset (the bone
   marrow rebuilds a colony in milliseconds, so it uses the newest signal). Also reported: the first
   signal, exact class, the forecast rule, mean B-cells vs the always-emergency colony.
3. Criteria S1-S3 unchanged (S1: adequate >= 0.95 on each grid).

## Amendment 2 (before any test on seeds 430-439)

Dev on primed onsets (30-bus, training seeds, latest signal): the tree head with tau fell below the
plain forecast rule (rule adequate 0.977, exact 0.821; tree at the tau that met 0.98 on CV: exact 0.20).
Adding a safety margin to the rule (loadings x (1 + m) before classifying) gave adequate 0.994 at m = 1%.
**Primary decision:** the safety-margin rule, m = smallest value in {0, 0.5, 1, 1.5, 2, 3, 5, 8}% with
adequate provisioning >= 0.98 from the latest signal on training seeds 200-219, chosen per grid.
Also reported: hybrid = max(margin rule, tree argmax); the tree head; the plain rule; first signal.
S1 (adequate >= 0.95 per grid, primary decision) and S2 (fewer B-cells than always-emergency) unchanged.

## Test result (fresh seeds 430-439, as amended; `results/severity_case*.csv`)

| Grid | Primed onsets | Margin (train) | S1 adequate (latest signal) | Worst seed | First signal | Exact, margin rule | Exact, trees (argmax) | B-cells dispensed / needed / emergency (S2) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 30-bus | 896 | 0.5% | **1.000** | 1.000 | 0.994 | 0.801 | 0.945 | 22.6 / 21.0 / 28 |
| 57-bus | 1620 | 0% | **0.993** | 0.978 | 0.990 | 0.835 | 0.934 | 18.1 / 17.4 / 21 |
| 118-bus | 4979 | 0% | **0.999** | 0.992 | 0.994 | 0.716 | 0.952 | 19.4 / 18.5 / 21 |

S1 met on all three grids; S2 met on all three. Retrained SHELM reproduced the saved test scores
(max abs diff 0 / 0 / 4.7e-10). Exact class stays below 0.96 for every method: the class at the onset
step is not fully predictable, so the bone marrow is built to over-produce slightly rather than fall short.
