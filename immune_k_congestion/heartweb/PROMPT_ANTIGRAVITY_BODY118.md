# Prompt for Antigravity — HeartWeb Part 0b: the body on the IEEE 118-bus grid

Paper 2 (HeartWeb) is on branch `paper-2`. Read `heartweb/SPEC.md` first (one-line idea, rules), then
`heartweb/body.py` (Part 0, the 30-bus simulator) and `heartweb/test_body.py`.

Your task: make the same body simulator run on the **IEEE 118-bus** system, so every later part can be
tested on a larger grid. Claude is building Part 1 (`heartweb/heart.py`, `heartweb/run_heart.py`) at the
same time: **do not edit those two files**.

---

## 0. Branch

1. `git fetch`, then create `exp/heartweb-118` from `origin/paper-2`.
2. Merge (no rebase, no force-push) `origin/exp/ablation-largecases` into it. You need its
   `load_case118()` in `loadflow_nr.py` and the final Immune-KS (no hold by default). Resolve conflicts by
   keeping both sides; `heartweb/` does not exist on that branch, so it should not conflict.
3. `pytest test_immune_k_suite.py heartweb/test_body.py -q` must pass before you change anything.

## 1. Generalise `body.py` (30-bus behaviour must not change)

- `BodyConfig` gets `case: str = "case30"` and `n_areas: int = 3`. Everything that now hard-codes the
  30-bus case (`load_case30()`, `PAPER_COST`, 6 generators, `AREA_TYPES` of length 3) reads from the
  chosen case instead.
- **Areas on 118-bus:** use the existing `find_areas(case, k)` (spectral clustering of the susceptance
  Laplacian). Pick k from the eigengap of the normalised Laplacian (report the first 8 eigenvalues) and
  give each area one of the three rhythm types (residential, industrial, commercial) so that each type is
  used at least once. Write the rule you used in the results file.
- **Costs and dispatch:** use the 118-bus case's own generator cost data. Some generators have linear
  costs (quadratic coefficient 0): `economic_dispatch` must handle them without dividing by zero (merit
  order at equal incremental cost). Add a test that dispatch balances demand and respects limits on 118-bus.
- **Line limits:** one uniform MW limit (both ends), chosen so that **4 to 6 % of steps are congested**
  on seeds 0, 1, 2 at the default `peak_scale`. Report the limit, the % per seed and which lines congest.
  If a uniform limit makes a single line take almost all congestion, say so and also try limits set to a
  fixed multiple of each line's base flow; report both, recommend one, and use it as the default.
- **Events:** outage lines are chosen with `_safe_outage_lines` (keeps the grid connected and the power
  flow converging). On 118 buses that check is slow: cache the safe list per case in
  `heartweb/data/` (gitignored) or compute it once per process.
- Generator trips: never trip the slack generator (as now).

## 2. Outputs and checks

- `python -m heartweb.body --case case118 --seed 0` writes `heartweb/data/body118_s0.npz` and
  `heartweb/results/body118_s0.md` plus a one-week plot `body118_s0_week.png` (same content as the 30-bus
  ones: area rhythms, max loading, congestion steps, events).
- 30 days at 15 minutes = 2,880 power flows. Report the run time. If a power flow fails to converge, keep
  the current behaviour (NaN row, `converged = 0`) and report how many steps failed; target zero.
- Tests in `heartweb/test_body.py` (new ones, keep the old ones unchanged):
  (a) 118-bus run of 2 days is reproducible by seed; (b) areas cover all 118 buses; (c) every power flow
  converged on that 2-day run; (d) the 30-bus `body_s0` summary is byte-for-byte what it was before your
  change (regression guard).

## 3. Finish

- `pytest test_immune_k_suite.py heartweb/test_body.py -q` passes.
- Commit (Conventional Commits, e.g. `feat(heartweb): run the body simulator on IEEE 118-bus`) and push
  `exp/heartweb-118`. Do not merge into `paper-2` or `main`.
- Final message: the area count and how you chose it, the line-limit rule, % congested per seed, run time,
  failed power flows, and anything you could not do.

## Rules

- No number in a report that a script in the repo did not produce.
- Synthetic load rhythms are disclosed as synthetic.
- The 30-bus results must not change.
- Never expand or explain the "KS" in Immune-KS.
- If something cannot be done, write what you tried and stop; do not fake values.
