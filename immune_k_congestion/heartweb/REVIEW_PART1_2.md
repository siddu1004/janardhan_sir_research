# HeartWeb Parts 1–2 review (branch `paper-2`, merge `319aa29`)

Tests: 24/24 passed before the fix below; after it, `test_web.py::test_repeat_event_recall_accuracy` fails (see Web).

## Heart — canonical `heart.py` (use this one for the paper)

- Forecast and drift term use only data up to step `s` (`Pd[:s+1]`, residuals over the last day). No look-ahead found.
- Run 1 (pre-declared, k = 1) lost to seasonal naive (31.9% vs 44.8%, p = 0.014). Run 2 picked k on calibration seeds 100–104 and was scored on fresh seeds 30–49: 83.0% of episodes warned 1 h ahead vs 43–50% for baselines, 19–20 of 20 seeds better. The protocol is sound, but the paper must report Run 1 as well and say that k was re-chosen after it.
- Most of the Run 2 gain comes from the drift term: "Heart, no drift" with the same k = 0 warns 46.8%.

## Heart — Graph-Fourier variant `heart_modes.py`

- n = 5 seeds: the smallest possible two-sided Wilcoxon p is 0.0625, so no comparison in `heart_eval.md` can be significant at 0.05.
- Lead time is averaged over detected episodes only. Heart detects fewer isolated episodes than persistence (0.767 vs 0.876), so its longer lead time (84 vs 69 min) is partly a survivorship effect. Compare lead time on episodes both methods detect, or count misses as 0.
- Weaker than canonical `heart.py`; treat as a side experiment unless rerun on 20 seeds with the canonical episode definition.

## Web — `web.py` (label leak, fixed)

- `_eval_packets` built each query packet with `persist_steps=min(dur, 4)`, where `dur` is the event's true duration from the labels. Wind is 1 step by construction, so this feature revealed the class and gave Real-vs-Wind AUROC = 1.000.
- Fixed: query packets now measure persistence causally (`persist_steps=None`). Writes still use the true outcome, which is fine once an event has ended.
- Leave-one-seed-out, persistence-weighted, before → after: AUROC 1.000 → 0.688; wind false-real rate 0.172 → 0.784; real-event accuracy 0.867 → 0.917.
- After the fix, persistence-weighted writing separates wind from real events worse than unweighted (AUROC 0.688 vs 0.839). The "wind written weakly" mechanism, as built, does not deliver its claim.
- `test_repeat_event_recall_accuracy` asserts all-class accuracy >= 0.75, which only held because of the leak (now 0.39 on seed 0). Left failing on purpose until the Web is redesigned; do not lower the threshold to make it pass.
- Events are located from the label list (oracle segmentation), so Part 2 measures classification of known events, not detection.

## Next

1. Redesign wind-vs-real separation using only causal signals (e.g. wait 2–3 steps before writing, or a learned persistence predictor), then re-run.
2. Report both Heart runs in the paper; drop or re-run `heart_modes.py` at 20 seeds.
3. Extend `body.py` to IEEE 118-bus (prompt already in `PROMPT_ANTIGRAVITY_BODY118.md`).
