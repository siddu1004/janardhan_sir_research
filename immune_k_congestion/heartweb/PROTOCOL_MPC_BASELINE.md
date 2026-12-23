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
