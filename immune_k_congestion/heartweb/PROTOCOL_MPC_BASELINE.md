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
