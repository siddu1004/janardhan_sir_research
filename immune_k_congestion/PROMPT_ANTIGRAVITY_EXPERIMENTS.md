# Prompt for Antigravity — Immune-KS revision experiments (parallel track)

You are extending the Immune-KS congestion-management code in `immune_k_congestion/` so the
revised manuscript (`congestion_manuscript_revised.docx`, yellow "[TO BE RUN]" items) can be
completed. A second agent (Claude) is building the **AC-OPF baseline in parallel** — do not
touch its files (see "Ownership" below).

## Setup

- Branch: create `exp/ablation-largecases` from `main`. Commit there only. Do not push to `main`.
- Python: use the repo venv `C:\Users\saisi\OneDrive\Desktop\janardhan_sir_grid_pricing_agent_reserch\.venv\Scripts\python.exe`
  (numpy 2.4.6, scipy 1.18, pandapower 3.5.4). Do not upgrade pinned packages.
- Before you change anything, run `python -m pytest test_immune_k_suite.py -q` and
  `python paper_headtohead.py` and record the baseline numbers. Regression guard: with every
  component ON, 30-bus base case must still give **$806.46/hr, 4 AC flows, 30/30 feasible**, and
  57-bus (`case2_ieee57.py`) **$42,015.73/hr, 5 flows, 10/10 feasible**.

## Ownership (avoid merge conflicts)

| Yours (create/edit) | Claude's (do NOT edit) |
|---|---|
| `ablation.py` (new), `case118_pypower.py`, `case300_pypower.py` (new), `results/ablation_*`, `results/large_cases*`, `results/forecast_pso*` | `baseline_acopf.py`, `results/baseline_acopf*` |
| Minimal **opt-out switches** in `immune_cells.py`, `adaptive_executor.py`, `tissue_damage.py`, `dynamic_study.py`; `load_case118/300` in `loadflow_nr.py` | — |

Switches must default to the current behaviour (default = ON). Do not refactor or reformat
these files; add keyword arguments only.

## AC-OPF interface you can code against (Claude delivers it)

```python
from baseline_acopf import solve_acopf
r = solve_acopf(case, line_limit=30.0, limit_mode="MW", coeffs=..., load_scale=1.0,
                v_mode="fixed")   # or "free"
# r: dict with keys feasible, cost, pg_full, time_ms, solver, status
```
Until it lands on your branch, guard the import (`try/except ImportError`) and print `n/a` in the
AC-OPF column. Do not write your own AC-OPF.

## Task A — Static component ablation  (`python ablation.py static`)

Switch off ONE component at a time, all others ON:

1. **Recall** (immune memory of past solutions — `use_learning` / vault recall)
2. **Stress-weighted margins** (`tissue_damage.heal`; replace with uniform margin of equal total headroom)
3. **Fallback search** (B-cell swarm / ACO-GA escalation; `escalate=False`)
4. **Load shedding** (CD8 shed LP, `execute_emergency_shed`)
5. **QP refinement** (`_kinetic_slp_converge` / `solve_surrogate_qp`; keep LP result only)

Cases: 30-bus base (30 seeds); 57-bus at 1.00× and **1.05×** (10 seeds each; 1.05× is the hard
case where the fallback fires — the full method uses 115 flows there); 30-bus with valve-point
costs; 30-bus with prohibited operating zones (reuse whatever `run_immune_benchmark.py` /
`run_his_aco_ga_study.py` already define for valve-point and POZ — do not invent new data).

Report per variant × case: feasible n/N, mean/std cost, mean AC flows, mean/median time (ms),
shed MW. **Report components that show no benefit as such** — do not drop them.

## Task B — Dynamic ablation + forecast-equipped PSO  (`python ablation.py dynamic`)

Reuse `dynamic_study.py` trajectories exactly (same `build_trajectory`, same seeds). Add variants:

- Executor with **forecast/hold logic off** (re-solve every step at current load)
- Executor with **anomaly adaptation off** (`adapter=None`)
- Executor with **uniform margins** instead of stress-weighted
- **Corrected PSO + same Kalman envelope** (same forecaster object/noise params as the executor;
  PSO solves on the forecast envelope), with (i) envelope only and (ii) envelope + uniform margin

Metric: forward overload (MW, overload at t+1 under dispatch chosen at t), cost, time per step.
Paired Wilcoxon vs the full executor. Run **30 seeds** (`n_seeds=30`) so p is not floored at
0.00195; also keep the 10-seed numbers for continuity. LLM adapter: run with `--no-llm`.

Goal of the write-up: separate (1) effect of forecasting, (2) effect of the redispatch method,
(3) effect of stress-weighted margins.

## Task C — IEEE 118- and 300-bus  (`python ablation.py static case118 case300`)

- Get data from `pandapower.networks.case118()` / `case300()` and convert with
  `pandapower.converter.to_ppc`, saving MATPOWER-style dicts in `case118_pypower.py` /
  `case300_pypower.py` in the same format as `case57_pypower.py`; add `load_case118/300` in
  `loadflow_nr.py` mirroring `load_case57` (quadratic gencost → `coeffs`). Check that our NR
  power flow reproduces pandapower's base-case flows (max |ΔP| < 0.1 MW) and say so in the report.
- Uniform MW limit: set it so the most loaded branch at base dispatch is at **X = 110 %** of the
  limit (main) and **X = 125 %** (second severity). State in the report why (one congested
  corridor, mild vs severe), and how many branches are congested at each X.
- Compare: Immune-KS, corrected PSO (Table-2 settings, 10 seeds), AC-OPF via `solve_acopf`
  (fixed V). Report feasibility, cost, AC flow count, time. If PSO is infeasible or exceeds 30 min
  per seed on 300-bus, report that honestly rather than tuning it.
- Voltage band: keep case defaults; if the base case already violates them, widen equally for all
  methods (as `case2_ieee57.py` does) and document it.

## Task D — Timing hygiene

Wall-clock times must be comparable: one warm-up solve before timing, report **median and mean**,
run every method serially (no process pool), one BLAS thread (`OMP_NUM_THREADS=1` etc.). This
fixes the 14.4 ms vs 23.2 ms inconsistency at 1.00× and the 57-bus PSO parallel-contention caveat.

## Deliverables

1. `ablation.py` with the three modes above; each writes `results/<name>.{md,csv,png}`.
2. `results/REVISION_NUMBERS.md`: one short paragraph per manuscript slot, ready to paste:
   Sec. VII-F (ablation), VII-G (forecast PSO), VII-H (118/300), the abstract/conclusion
   sentences, and whether the limitations "System scale" / "Dynamic baselines" can be deleted.
3. Tests: add to `test_immune_k_suite.py` a check that every switch defaults to ON and that the
   regression numbers above are unchanged. All tests pass.
4. Commit messages in Conventional Commits style. No numbers in the report that a script in the
   repo did not produce.

## Rules

- Never change the algorithm's default behaviour to make a result look better.
- If a component's ablation shows it does nothing, say so.
- If something can't be run (memory/time), write what you tried and stop; don't fake values.
