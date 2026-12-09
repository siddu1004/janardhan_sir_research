# Closed loop Run 3: early dispatch under ramp limits (declared before test seeds)

Code: `shelm/closed_loop3.py`. Question (from the user): the lymph node warns before congestion; does
dispatching early ("getting the agents ready") give better results?

## Why a new run
Runs 1-2 let generators jump to any set-point in one 15-min step, so acting early could not pay off.
Run 3 limits the redispatch offset from ED to R_g = ramp x Pmax_g per step (ED load following assumed
feasible; slack balances).

## Dev findings (training seeds 200-203, 30-bus; `results/closed_loop_run3_case30_dev.md`, sweep log)
- Offsets are measured from ED at the load each remedy was solved for (first version double-counted
  load growth; fixed before any test).
- Targeting the hour's peak load was worse than the 15-min remedy; replaced by a ramp-aware rule: solve
  for each forecast 15-60 min ahead and move now just far enough that every later remedy stays reachable.
- The 3% rating margin was the main loss: with perfect load foresight, 3% margin ~ reactive; 0% far better.
- Margin sweep (mean overload, 4 seeds, ramp 0.075): SHELM 15 min / early at 0%: 7.41 / 7.40; at 1%:
  6.58 / 6.51; at 2%: 8.33 / 8.32; reactive 1%: 7.41; reactive 3%: 11.33. Ramp 0.0375 same ordering.
  -> margin 1% for all forecast and reactive policies; early vs 15-min was a tie on dev.

## Test design
- Seeds 410-419 (same as Run 2; no Run 3 choice used them), last 7 days, grids 30, 57, 118-bus.
- Ramp 0.075 x Pmax per step (0.5 %/min) primary; 0.0375 (0.25 %/min) sensitivity on 30 and 57-bus.
- SHELM v3 alarms at the 1 FA/day point (as Run 2).
- Policies: ED; Reactive 3%; Reactive 1%; SHELM-triggered 15 min (1%); Heart early dispatch (1%);
  SHELM early dispatch (1%); SHELM early dispatch + memory (1%); Oracle (actual next-hour loads and
  topology, ramp-aware, no margin).

## Criteria (paired Wilcoxon on overload MWh, p < 0.05, per grid, primary ramp)
- E1: SHELM early dispatch < Reactive Immune-KS (1% margin).
- E2: SHELM early dispatch < SHELM-triggered 15 min (value of acting early). Dev suggests a tie.
- E3: SHELM early dispatch < Heart early dispatch (value of the learner).
- E4: memory gives fewer presentations/day at no more than +2% overload.
All results are reported whatever they show.
