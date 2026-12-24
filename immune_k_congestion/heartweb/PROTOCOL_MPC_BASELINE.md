# Run 3 addendum: ramp-coupled multi-period (MPC) baseline, 30-bus (declared before test seeds)

Why: the paper calls early dispatch a lighter alternative to multi-period OPF / MPC; a reviewer asked for
that comparison. Code: `shelm/mpc_baseline.py`, policy "Multi-period MPC (ramp-coupled, Heart forecast)"
in `shelm/closed_loop3.py` (EXTRA, kind "mpc").

## Design (fixed; no parameter tuned)
- Every 15-min step: plan redispatch offsets for the next H = 4 steps in one LP coupled by the same ramp
  limit R = 0.075 Pmax per step, on the same Heart forecast and 1% rating margin as early dispatch, apply
  the first step (receding horizon). AC flows linearised by finite-difference sensitivities, up to 3
  sequential-LP iterations, trust region 0.3 Pmax halved on no improvement, overload penalty 1e4 $/MW,
  marginal cost at ED. Same do-no-harm idea: plan used only if its AC overload over the horizon is below
  that of ramping back to ED. No LP when doing nothing violates no limit on the forecast.
- Only redispatch (no shedding), same simulator, ratings, window (last 7 days) as Run 3.

## Dev check (training seeds 200-203, 30-bus; smoke test only, nothing changed after it)
Mean overload MWh / 7 d: MPC 7.24, HLM early dispatch + memory 6.46, reactive Immune-KS (1%) 7.41.
Controller time s/day: 3.97, 5.20, 1.19.

## Test
- 30-bus, seeds 410-419 and 450-469 (n = 30), ramp 0.075.
- Timing: controller wall time per simulated day (`controller_s_per_day`, single-threaded BLAS, 4 workers)
  for MPC and, in a rerun under cache prefix `timed_`, for the comparison policies (their overload must
  reproduce the stored Run 3 values exactly).
- Primary comparisons, paired Wilcoxon on overload MWh, Holm over these 3:
  M1 full controller (HLM early dispatch + memory) vs MPC;
  M2 MPC vs reactive Immune-KS (1% margin);
  M3 MPC vs Kalman point early dispatch (no learner, no alarm).
- Secondary: controller s/day, full controller vs MPC (Wilcoxon); extra cost vs ED reported, not tested.
All results are reported whatever they show.

## Test results (30-bus, seeds 410-419 + 450-469, n = 30; `results/closed_loop_run3_case30_mpc.csv`)
Mean overload MWh / 7 d (extra cost vs ED $/7 d; controller s/day):
HLM early dispatch + memory 29.76 (67.3; 8.64), Heart early dispatch 29.83 (63.5; 8.68),
MPC 30.67 (227.2; 4.46; 122.7 LPs and 3813 AC power flows per day), reactive Immune-KS 1% 30.77 (64.0; 2.09),
Kalman point early dispatch 31.19 (73.4; 13.79).
- M1 full controller < MPC: yes, -0.91 MWh, 24/6 seeds, p 3.4e-4, Holm 0.0010.
- M2 MPC < reactive: not significant, -0.10, 19/11, p 0.043, Holm 0.085.
- M3 MPC < Kalman point early dispatch: not significant, -0.52, 21/9, p 0.043, Holm 0.085.
- Secondary: MPC needs less controller time than the full controller (4.46 vs 8.64 s/day, 25/30 seeds, p 2.3e-6).
Timed reruns reproduced the stored Run 3 overload values on 118 of 120 runs exactly and on 2 within 0.004 MWh
(floating-point differences in the solver).

## Addendum: 57- and 118-bus (declared before any 57/118 test seed was run with the MPC)
- Same MPC, unchanged (no parameter tuned), same seeds 410-419 + 450-469, ramp 0.075, same comparisons
  M1-M3 per system, Holm over the three per system; controller time secondary.
- 57-bus: MPC and timed reruns of the four comparison policies on one machine (as for 30-bus).
- 118-bus: the MPC needs ~650 AC power flows per active step (~8 s), so seeds are split over several
  identical cloud containers; each runs, for its own seeds, the MPC and a timed rerun of the full
  controller, so the time comparison is paired within a machine. Overload of reactive Immune-KS and
  Kalman point early dispatch is taken from the stored Run 3 results (same code, deterministic).
- Smoke checks only: 118-bus, three decisions on training seed 200 (8 s per active step);
  57-bus, training seeds 200-201.

## Test results, 57-bus (n = 30; `results/closed_loop_run3_case57_mpc.csv`, one machine)
Mean overload MWh / 7 d (extra cost $/7 d; controller s/day): full controller 457.0 (10994; 38.6), Heart early
457.96 (10874; 38.3), MPC 492.7 (29245; 17.3; 113 LPs, 3987 AC power flows per day), reactive 494.6 (11545; 9.4),
Kalman point early 464.4 (11968; 74.8). Timed reruns reproduced all 120 stored values exactly.
- M1 full controller vs MPC: significant in favour of the MPC by ranks: MPC lower on 18/30 seeds, median
  difference 13.9 MWh, W+ 329 vs W- 136, p 0.047, Holm 0.047. The mean favours the full controller (-35.7 MWh)
  because of seed 419, where the MPC leaves 3229 MWh against 1638 (all other policies 1638-1694); without
  seed 419 the means are MPC 398.4, full 416.3.
- M2 MPC < reactive: yes, 27/3 seeds, median -56.3, Holm 4.8e-5.
- M3 MPC vs Kalman point early dispatch: MPC lower on 24/30 seeds (median -20.5, Holm 0.0021); mean +28.3
  because of seed 419.
- Controller time: full 38.6 vs MPC 17.3 s/day (MPC less on 30/30, p 1.9e-9).

## Test results, 118-bus (n = 30; `results/closed_loop_run3_case118_mpc_w1..w5.csv`, five containers)
MPC 73.04 MWh (387.1 s/day; 139 LPs, 30938 AC power flows per day); full controller, rerun on the same
container and seed, 81.75 (130.4 s/day). Stored Run 3 values: full 81.08, reactive 116.40, Kalman point early 53.53.
- M1 full vs MPC: not significant: MPC lower on 17/30, mean -8.7 MWh, p 0.23, Holm 0.23.
- M2 MPC < reactive: yes, 28/2, Holm 1.8e-5.
- M3 MPC vs Kalman point early dispatch: MPC worse on 27/30, +19.5 MWh, Holm 5.1e-4.
- Controller time: full controller less on 30/30 (130 vs 387 s/day, p 1.9e-9).
- Reproducibility: the rerun of the full controller on other containers matched the stored value exactly on
  15/30 seeds; on the others it differs by floating-point effects amplified over the week (mean |diff| 1.0 MWh,
  max 17.1, seed 464). Comparisons with the MPC use the same-container rerun.
- Cost: not compared on the 118-bus system (ED reference ignores the network; Section "Limitations").

## Amendment, 2026-12-24 (after the test runs): fix of infeasible plans
A reviewer asked why the MPC roughly doubled the overload on 57-bus seed 419. A per-step trace (CL3_TRACE)
showed that during the day-2 outage 43 of 286 LPs were infeasible; on infeasibility the controller returned
"no plan" and ramped back to ED, dropping about 260 MW of redispatch at the overload peak while the full
controller held about 400 MW. Re-solving the failed LPs showed that the ramp limits and the generator limits
are each feasible alone but not together: when ED moves within the hour, a unit's planned output lies beyond
its limit with no ramp-feasible way back. This is a defect of the formulation, not of the method.
Fix (in mpc_baseline.py, committed before any rerun): generator limits become soft constraints with penalty
1e6 $/MW (the plant clips dispatch to its limits); the trust region stays a hard bound. With an exact penalty
the plan is unchanged wherever the old LP was feasible. Nothing else changes (no tuning).
Plan: rerun the MPC on all 30 test seeds of all three systems with the fix, recompute M1-M3 and controller
time as declared above, and report both the original and the fixed results; the fixed MPC is the baseline
in the paper. The full controller, reactive and Kalman results are not rerun (same machine-paired values as
before; on the 118-bus system the same-container full-controller reruns are reused).

### Correction and results of the fixed MPC, 30- and 57-bus (`results/closed_loop_run3_case{30,57}_mpc_fix.csv`)
Correction: the amendment said the plan is unchanged wherever the old LP was feasible. In practice every
30-bus seed changed slightly (|change| at most 0.4 MWh per week), because the reformulated LP (limits as
penalised rows instead of bounds) can return a different optimal vertex; the claim holds only in exact
arithmetic with a unique optimum.
Fixed MPC, n = 30, Holm over M1-M3 per system; the other policies are the same-machine values above.
- 30-bus: MPC 30.66 MWh ($226/wk, 3.9 s/day). M1 full vs MPC: full better on 24/30, mean -0.90, Holm 9.4e-4.
  M2 MPC vs reactive: 19/11, Holm 0.062. M3 MPC vs Kalman early (no alarm): 21/9, Holm 0.062. Time: MPC less on 27/30.
- 57-bus: MPC 411.7 MWh ($35,988/wk, 14.7 s/day; seed 419: 1676.7 against 3228.9 before the fix).
  M1: MPC better on 28/30, mean +45.3 (full - MPC), median +41.6, Holm 2.6e-7.
  M2: MPC better than reactive on 29/30, Holm 1.1e-8. M3: MPC better than Kalman early on 29/30, Holm 1.9e-8.
  Time: MPC less on 30/30 (14.7 against 38.6 s/day).

### Results of the fixed MPC, 118-bus (`results/closed_loop_run3_case118_mpc_fix_w1..w5.csv`, five containers)
MPC 74.26 MWh (402.7 s/day; 139 LPs, 30924 AC power flows per day); full controller rerun in the same container
81.06 (134.8 s/day). Reactive (116.40) and Kalman early dispatch, no alarm (53.53) are the stored Run 3 values.
- M1 full vs MPC: not significant, 15/15 seeds, mean -6.8 MWh for the MPC, median +0.6 for the full controller, Holm 0.48.
- M2 MPC < reactive: 28/30, Holm 1.3e-5. M3 MPC vs Kalman early: Kalman better on 27/30, +20.7 MWh, Holm 5.1e-4.
- Time: full controller less on 30/30 (p 1.9e-9). Full-controller reruns matched the earlier container reruns
  exactly on 8/30 seeds (mean |diff| 1.05 MWh): the same floating-point sensitivity as before.
Summary of the fixed MPC: early dispatch leaves less overload on the 30-bus system, more on the 57-bus system,
and the same on the 118-bus system; its redispatch cost is about a third of the MPC's on the 30- and 57-bus
systems; the MPC needs less controller time on the 30- and 57-bus systems and about three times more on the 118-bus system.
