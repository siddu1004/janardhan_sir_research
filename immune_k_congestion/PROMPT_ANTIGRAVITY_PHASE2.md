# Prompt for Antigravity — Phase 2: re-run on the fixed solver, then build the Antigen Packet

Two parts, **in this order**. Part 1 blocks delivery of the revised manuscript to the guide; Part 2
is groundwork for the next paper.

---

## Part 1 (URGENT) — re-run your experiments on the fixed solver

### Why
A bug was found and fixed in `ImmuneKSolver.solve()` (branch
`claude/congestion-algorithm-questions-bd444d`, PR siddu1004/janardhan_sir_research#3).
On cases with generators at reactive-power limits (57-bus, 118-bus), the solver accepted dispatches
checked with a **warm-started** power flow; a **fresh** power flow of the same dispatch could land on
a different PV/PQ state and violate limits (57-bus 1.00x: line at 100.21 %; 57-bus 1.05x: 9/10 seeds
below 0.93 pu). The fix adds a final fresh-power-flow audit + repair (`_fresh_audit`), and the
reported dispatch and cost now always come from a fresh power flow.

New reference numbers (all pass an independent fresh power flow):

| Case | Before | After |
|---|---|---|
| 30-bus 1.00x | $806.46, 4 flows | **$806.46, 5 flows** |
| 57-bus 1.00x | $42,015.73, 5 flows (not truly feasible) | **$42,023.28, 13 flows** |
| 57-bus 1.05x | $45,844 mean (9/10 not truly feasible) | **~$46,500, all feasible, ~145–165 flows** |
| 118-bus | reported cost ~$23/hr too low | re-run |
| 300-bus | unaffected (Q limits off) | re-run for consistency |

### Do
1. On `exp/ablation-largecases`: `git fetch` and **merge** (no rebase, no force-push)
   `origin/claude/congestion-algorithm-questions-bd444d`. Resolve conflicts in `immune_cells.py`
   keeping **both** your opt-out switches and the new `_fresh_audit` / `cold` / `v_guard` code.
   Your switches must still default to ON.
2. Update the regression guard in `test_immune_k_suite.py` to the new numbers above, and add a test
   that, for 30-bus 1.00x and 57-bus 1.00x, `ThymusGate.verify(report.pg_full[ctrl])` (fresh, no
   `v_init`) is feasible and its cost equals `report.cost`.
3. Re-run `ablation.py static`, `ablation.py dynamic 30 --no-llm`, `ablation.py static case118 case300`.
   `baseline_acopf.solve_acopf` is now present — fill the AC-OPF column (v_mode `"fixed"` = PV/PQ).
4. Fix: `forecast_pso.png` is a byte-identical copy of `ablation_dynamic.png`. Make a real
   forecast-PSO figure.
5. 300-bus runs with generator Q limits **off**. Keep it, but (a) state it in every 300-bus table and
   in `REVISION_NUMBERS.md`, and (b) for the AC-OPF column use the same relaxation (widen Qmin/Qmax so
   they never bind) so the comparison is like-for-like.
6. Dynamic ablation: add a **generator-movement metric** (total |ΔPg| MW per run, and number of steps
   with any redispatch) to the dynamic tables. "Without hold" currently gives *lower* overload
   (4.13 vs 10.35 MW); hold is only justified if it saves generator movement — measure it and report
   either outcome honestly.
7. Regenerate `results/REVISION_NUMBERS.md`. Report honestly that with forecast + uniform margin, PSO
   reaches lower forward overload than the full method (5.30 vs 10.35 MW) at ~23x the step time, if
   that still holds after the re-run.
8. Commit (Conventional Commits) and push `exp/ablation-largecases`. Do not merge into `main`.

---

## Part 2 (next paper) — Antigen Packet: congestion-event recorder

Spec: **`immune_k_congestion/ANTIGEN_PACKET_SPEC.md`** (read it fully first).

### Do
1. New branch `exp/antigen-packet` from `exp/ablation-largecases` after Part 1 is committed.
2. New module `antigen_packet.py`:
   - `build_self_record(case, gate) -> dict` and `build_event_packet(case, gate, base_ver, sens, history, outcome) -> dict`
     exactly per spec parts A–E.
   - `peptide_vector(packet) -> np.ndarray` (fixed length per case) for similarity matching.
   - Cause classifier (rule-based, v0): outage present → line outage; demand step > 5 % in one step →
     demand spike; generator out of service → generator trip; steady rise → load growth; else unknown.
3. Vault: add tables `self_antigens` and `congestion_events` in `lymph_node_server.py` (new tables
   only; do not change existing ones) with `store_*` / `load_*` / `nearest_events(peptide, k)`.
4. Recording hook: an **observer** called from `ImmuneKSolver.solve()` only when the base dispatch is
   infeasible (a congestion event), and from the adaptive executor with its load history. Must not
   change any solver decision; add a switch `record_events` (default **off** so current results are
   unchanged).
5. Uses only quantities already computed (power flow + `compute_ac_sensitivities`). **No extra power
   flows.** Assert this in a test by comparing `gate.nr_evals` with recording on vs off.
6. Demo: `antigen_demo.py` runs the 30-seed dynamic trajectories with recording on and writes
   `results/antigen_packets.md`: number of events, mean packet size (numbers per event vs full
   snapshot), cause-class counts, and an example packet.
7. Tests in `test_immune_k_suite.py`: packet fields present, size bound (≤ ~100 numbers for
   parts A–C on 30-bus), nr_evals unchanged, nearest-event retrieval returns the same event for an
   identical repeat.
8. Leave the spec's **open question** (near-miss recording) unimplemented except as a flag
   `record_near_miss=False`.

### Rules
- No change to solver results with recording off (regression guard must pass unchanged).
- No numbers in reports that a script in the repo did not produce.
- If something can't be done, write what you tried and stop; don't fake values.
