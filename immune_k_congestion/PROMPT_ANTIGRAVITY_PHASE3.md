# Prompt for Antigravity — Phase 3: fix three issues, rerun the dynamic study, rewrite the numbers honestly

Follows `PROMPT_ANTIGRAVITY_PHASE2.md` (Part 1 done; Part 2, the antigen packet, stays deferred).

Your Phase 1 output (`exp/ablation-largecases`, commit `3c8c4cf`) was reviewed. The static, 118-bus and
300-bus results were reproduced independently (same costs, all pass a fresh AC power flow). Good work.
Three code issues and several write-up problems were found. Fix them on the same branch, in this order.

---

## 0. Sync first

1. `git fetch` and **merge** (no rebase, no force-push) `origin/claude/congestion-algorithm-questions-bd444d`
   into `exp/ablation-largecases`. It now contains the real fix commit `14176fd` (you copied it by hand
   before) plus `immune_router.py`.
2. Conflicts:
   - `immune_cells.py`: keep your switches (`use_recall`, `use_qp`, `use_swarm`, `use_shed`, all default
     `True`) **and** the fix code (`_fresh_audit`, `cold`, `v_guard`). They should be identical apart from
     your switches.
   - `baseline_acopf.py`: **take the incoming version** (see fix 1).
3. `pytest test_immune_k_suite.py -q` must pass before you continue.

---

## 1. Fix: restore the independent check in `baseline_acopf.py`

You replaced the fresh verification of the proposed method's row with a copy of the solver's own flag:

```python
"gate_feasible": bool(ik.feasible), "gate_cost": float(ik.cost),
```

Restore the original: build a new `ThymusGate(case, line_limit=limit, limit_mode="MW", coeffs=coeffs,
load_scale=ls)`, call `verify(ik.pg_full[g.ctrl_pos])` with **no** `v_init`, and report its `feasible` and
`cost`. The point of the column is that it does **not** trust the solver. Apply the same independent check
to the Immune-KS rows of `large_cases` (add a `Fresh check` column).

## 2. Fix: immune memory (recall) is never used in the dynamic study

`AdaptiveImmuneExecutor` passes `ln_server=None` to `heal()`, so `heal()` builds a new empty
`LymphNodeServer` at every step. Recall can never hit, so "Without recall = Full" is a wiring bug, not a
result.

Do:
- In `AdaptiveImmuneExecutor.__init__`, if `ln_server is None`, create **one**
  `LymphNodeServer(db_path=":memory:", cosine_threshold=0.995, load_existing=False)` and keep it for the
  whole trajectory. Pass it to every `heal()` call.
- One vault **per seed/trajectory** (create a new executor per seed), so seeds stay independent and
  paired tests stay valid.
- Recall must never skip verification: a recalled dispatch is still checked by the gate (it already is;
  add a test that a recalled dispatch is re-verified).
- Report recall hits per run (count, mean cosine) in the dynamic tables.
- Report whatever happens. If recall still gives no benefit, say so plainly.

## 3. Change: make "no hold" the default

Your ablation showed hold makes forward overload 2.5x worse (10.35 vs 4.13 MW) at the same cost
(849.67 vs 848.36 \$/hr) and the same total generator movement (257.8 vs 260.8 MW). It only reduces the
number of steps with any redispatch (9.40 vs 14.00 /14).

Do:
- `AdaptiveImmuneExecutor(use_hold=False)` becomes the default. "Full method" = forecast + stress-weighted
  margins + anomaly adaptation + recall (persistent) + **no hold**.
- Keep hold as an ablation row: "With hold (calm-period hold)".
- In every write-up, state that the default was changed **after** the first ablation (post-hoc), and give
  the original with-hold numbers beside it.

## 4. Rerun

All with the `.venv` interpreter (it has pandapower), single BLAS thread, warm-up, `--no-llm`:

1. `ablation.py dynamic 30 --no-llm --workers 8` (new default; ablation rows: without recall, with hold,
   without forecast, equal-headroom margins, uniform 5% margins, without anomaly adaptation).
2. The forecast-PSO comparison on the same 30 trajectories (`forecast_pso`), against the new Full method.
3. `ablation.py static` is unaffected except for the new `Fresh check` column; rerun only if it is cheap.
4. **Clean timing table, last:** with the machine otherwise idle (no other runs, no workers), run all
   timed methods serially in **one** process: Immune-KS, corrected PSO, AC-OPF fixed V and free V, on
   30-bus and 57-bus at 1.00x. Absolute times move 2–4x between runs (10.7 ms, 25 ms and 46 ms were all
   measured for the same 30-bus solve), so the paper uses only this one table and quotes ratios from it.

## 5. Statistics you must report

For every comparison a sentence relies on: mean ± std, number of seeds where one method is better
(e.g. 19/30), and the paired Wilcoxon p-value (Holm-adjusted inside a family of ablation rows). Required
comparisons:

- New Full vs corrected PSO reactive.
- New Full vs PSO + forecast envelope.
- New Full vs PSO + forecast envelope + uniform 5% margin. Last time the no-hold variant beat this only on
  19/30 seeds (p = 0.041); report the new result, whatever it is.
- New Full vs every ablation row.
- Step time (median) for each, from the same run.

## 6. Rewrite `results/REVISION_NUMBERS.md`

Rules:
- No spin words: drop "justifies itself", "fails", "statistically matching", "beats" unless a test supports
  it. A non-significant difference is "no significant difference (p = …)", not a match.
- State these findings plainly:
  - **Forecasting is the main source of the dynamic gain.** PSO with the same forecast reached
    10.02 MW vs our 10.35 MW (p = 0.096). Our method's clear advantage in the dynamic study is
    **speed per step** (report the ratio from the clean run).
  - **Margins are a cost-risk trade-off, not a win.** Static: equal-headroom uniform margins were as safe
    (0.01 vs 0.00 MW at +5% load) and cheaper (+\$0.03 vs +\$0.42/hr). Dynamic: stress-weighted beat
    equal-headroom (10.35 vs 13.64 MW) but a flat 5% margin gave less overload (8.98 MW) for +\$7.53/hr.
    Rerun these numbers under the new default and write the trade-off honestly.
  - The manuscript sentence "+5% load growth for +\$0.42/hr versus +\$2.32/hr for uniform margins" must
    name which uniform margin (full 5% budget) and also give the equal-headroom result.
  - 300-bus: generator Q limits off **and** voltage band widened to [0.87, 1.09] pu, for all methods.
- Do not quote timings from runs that had parallel workers; use only the clean timing table.

## 7. Finish

- Tests: add (a) recall persists across steps within one trajectory and is re-verified, (b) the
  default executor has `use_hold=False`, (c) the `baseline_acopf` proposed row uses a fresh gate.
- `pytest test_immune_k_suite.py -q` passes.
- Commit (Conventional Commits) and push `exp/ablation-largecases`. Do not merge into `main`.
- Final message: list every number that changed from Phase 1, and anything you could not do.

## Rules (unchanged)

- No number in any report that a script in the repo did not produce.
- No change to static solver results (regression guard must pass unchanged).
- If something cannot be done, write what you tried and stop; do not fake values.
- Never expand or explain the "KS" in Immune-KS.
