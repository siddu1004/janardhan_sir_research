# Paper 2: parallel task briefs (Antigravity, GitHub Copilot)

Paper 2 = Immune-KS + HLM (Harmonious Learning Model, code name `shelm`), a lymph node that
predicts congestion and primes the bone marrow early. Main working branch: `paper-2`.

## Shared rules (paste these with every prompt)

1. Work on your own branch (named per task below), branched from `paper-2`. Open a PR into `paper-2`. Never push to `paper-2` directly.
2. Every number in the paper comes from a script. Never type a result number into `paper2/main.tex` or any `.md`. Numbers reach the paper only through `immune_k_congestion/heartweb/shelm/fill_numbers.py` -> `paper2/numbers.tex` macros.
3. Do not change pre-declared protocols (`immune_k_congestion/heartweb/PROTOCOL_*.md`) or test seeds (410-419 closed loop, 430-449 prediction). Dev seeds are 200-209.
4. Do not change the behaviour of `heartweb/shelm/closed_loop3.py`, `heartweb/shelm/actuator.py` or `immune_k_congestion/baselines.py`. Report suspected bugs in the PR description instead of silently fixing them.
5. Data are synthetic (load profiles and outages generated from seeded models on IEEE 30/57/118-bus cases). Say so wherever results are described.
6. Never expand or explain the abbreviation "KS" in Immune-KS. Write "Immune-KS" only.
7. Report failures and ties honestly; do not reword a non-significant result as a win.
8. Run from `immune_k_congestion/`: `PYTHONPATH=. python -m heartweb.shelm.<module>`.

Key results files (`immune_k_congestion/heartweb/results/`):
- `closed_loop_run3_case{30,57,118}.csv`: one row per (seed, policy). Columns: `case,seed,policy,ramp,overload_MWh,overload_line_steps,extra_cost,presentations_per_day,ramp_MW_per_day,memory_hits_per_day,tolerance_per_day,targets_per_day,rejected_per_day`.
- `generations_case{30,57,118}.csv`: same columns, PSO baseline rows.
- Three generations = `PSO reactive (1% margin)` (base paper), `Reactive Immune-KS (1% margin)` (Paper 1), `SHELM early dispatch + memory` (Paper 2); plus `ED only` and `Oracle (actual next hour)` as bounds.
- The 118-bus files appear once the running job finishes; code must skip a case whose files are missing.

---

## Task A (Antigravity): Related Work section

Branch: `paper2-related-work`. Files: `paper2/main.tex` (only the `\section{Related Work}` block, line ~55), `paper2/refs.bib`.

Prompt:
> Expand the Related Work section of `paper2/main.tex` (IEEE conference style, LaTeX) to about 0.75 page in four short paragraphs: (1) congestion management by generator redispatch and optimal power flow, including security-constrained and preventive approaches; (2) metaheuristic redispatch (PSO, GA, ACO) and immune-inspired optimisation, ending with Immune-KS (`\cite{siddardh2026immuneks}`) as our previous work; (3) short-term line-loading and congestion forecasting with machine learning (gradient-boosted trees, neural nets, probabilistic forecasts), and alarm/false-alarm trade-offs; (4) look-ahead and early dispatch under generator ramp limits (multi-period OPF, model predictive control). End with one sentence on the gap: no prior work couples a learned congestion predictor to an immune-inspired redispatcher that starts ramping before the overload. Use only real, verifiable references; add BibTeX entries to `paper2/refs.bib` with DOIs where they exist, and list every new reference in the PR description with its DOI or URL so it can be checked. Keep the existing citations. Do not touch other sections. Follow the shared rules in `paper2/PARALLEL_TASKS.md`. The paper must compile with `pdflatex main && bibtex main && pdflatex main && pdflatex main` from `paper2/`.

Done when: compiles with no errors, no undefined citations, every new reference verifiable.

---

## Task B (Antigravity): three-generation figure

Branch: `paper2-fig-generations`. Files: new `immune_k_congestion/heartweb/shelm/fig_generations.py`, output `paper2/figures/generations.pdf`.

Prompt:
> Write `immune_k_congestion/heartweb/shelm/fig_generations.py` (matplotlib, no seaborn). It reads `heartweb/results/closed_loop_run3_case{30,57,118}.csv` and `heartweb/results/generations_case{30,57,118}.csv` (skip any case whose files are missing) and draws one panel per grid. Each panel shows weekly overload (MWh, column `overload_MWh`) for five policies in this order with these labels: `ED only` -> "ED only", `PSO reactive (1% margin)` -> "Base paper (PSO)", `Reactive Immune-KS (1% margin)` -> "Paper 1 (Immune-KS)", `SHELM early dispatch + memory` -> "Paper 2 (Immune-KS + HLM)", `Oracle (actual next hour)` -> "Oracle". Show the mean over seeds as a bar with each seed as a jittered dot, and a thin grey line linking each seed's Paper 1 and Paper 2 values. Use a colourblind-safe palette with Paper 2 highlighted. Panels have independent y-axes (grids differ by 10x). Save `paper2/figures/generations.pdf` and `.png` at IEEE double-column width (7.16 in). Then add a `figure*` to `paper2/main.tex` inside `\subsection{Early dispatch under ramp limits, and three generations}` (label `fig:gen`) with a caption that states the data are synthetic and n = 10 test seeds (410-419), and describes what is plotted without quoting numbers. Follow the shared rules in `paper2/PARALLEL_TASKS.md`.

Done when: `PYTHONPATH=. python -m heartweb.shelm.fig_generations` runs from `immune_k_congestion/`, the figure renders, the paper compiles.

---

## Task C (Copilot): unit tests for ramp limits and early dispatch

Branch: `paper2-tests-closed-loop`. Files: new `immune_k_congestion/heartweb/test_closed_loop3.py` (tests sit beside the code, like `heartweb/test_heart.py`).

Prompt:
> Add pytest tests in `immune_k_congestion/heartweb/test_closed_loop3.py` for `heartweb/shelm/closed_loop3.py`. Read `run_seed` first: the redispatch offset `delta` from economic dispatch moves at most `R = ramp * Pmax` per 15-minute step (`np.clip(want - delta, -R, R)`), and `ready(offs)` builds an early-dispatch target from remedies for horizons h = 1..4, clipping toward each later remedy (farthest first) so it stays reachable within `(h-1)*R`. Test, without a full simulation: (1) the per-step offset change never exceeds R for random wants; (2) the `ready` rule's output is within `(h-1)*R` of every later remedy, per generator; (3) with no target (`want is None`) the offset moves toward zero by at most R per step; (4) generator output stays within [pmin, pmax] when on and is 0 when off. `ready` and `ed_at` are closures inside `run_seed`: do NOT refactor `closed_loop3.py`; re-implement the two documented rules in a small helper inside the test, test those, and say in the PR that the closures are not tested directly. Add one smoke test that runs `run_seed(("case30", 410, "ED only", 0.075))` only if the score file it reads exists (skip otherwise). Follow the shared rules in `paper2/PARALLEL_TASKS.md`.

Done when: `cd immune_k_congestion && PYTHONPATH=. pytest heartweb/test_closed_loop3.py -q` passes.

---

## Task D (Copilot): duplicated comparison rows in generations tables

Branch: `paper2-fix-generations-table`. Files: `immune_k_congestion/heartweb/shelm/generations.py` (the `table()` function only). Start only after the 118-bus results are on `paper-2`.

Prompt:
> In `immune_k_congestion/heartweb/shelm/generations.py`, `table()` writes `heartweb/results/generations_case57.md` with the paired-comparison rows (Wilcoxon) listed twice. Find why and fix it so each comparison appears once, keeping order and numbers unchanged. Regenerate the markdown for each case whose CSVs exist using only the table step (do not rerun simulations), and show the before/after diff in the PR. Follow the shared rules in `paper2/PARALLEL_TASKS.md`.

Done when: each `generations_case*.md` lists each comparison once and numbers match the previous file.

---

## Task E (your PC, or Copilot with a large runner): slow-ramp sensitivity

Branch: `paper2-slow-ramp`. Needs about 4 CPU cores for 1-3 hours per grid; do not share the machine with another heavy job.

Prompt:
> From `immune_k_congestion/`, run the half-speed-ramp sensitivity: `PYTHONPATH=. python -m heartweb.shelm.closed_loop3 case30 --seeds 410-419 --ramp 0.0375 --tag _slow --procs 4`, then the same for `case57`. Commit only `heartweb/results/closed_loop_run3_case{30,57}_slow.{csv,md}` (not `results/run3_cache/`). Do not edit code or text. Follow the shared rules in `paper2/PARALLEL_TASKS.md`.

Done when: both `_slow` result files are committed; the paper text is updated by the main session through `fill_numbers.py`.

---

## Owned by the main session (do not edit in parallel)

`paper2/main.tex` results sections, abstract and conclusion; `paper2/numbers.tex`; `paper2/ML_WRITEUP.md`; `heartweb/PROTOCOL_*.md`; `heartweb/shelm/fill_numbers.py`; all `heartweb/results/` files from the 118-bus run.
