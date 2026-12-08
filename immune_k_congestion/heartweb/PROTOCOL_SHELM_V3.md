# Pre-declared protocol: SHELM v3 + Immune-KS closed loop (paper 2)

Written and committed **before** calibration seeds 240–249 or test seeds 400–429 were run on any case.

## Scope

Paper 2 = Immune-KS (how to redispatch) + SHELM (when to act). Two new features, both requested for paper 2:
1. **Dendritic memory (Immune-KS side):** a learned antigen (congestion pattern) is not presented to the solver again. Tolerance: the security dispatch in force is kept if it still holds on the new forecast (one power flow). Memory: a pattern already solved (same lines at risk, same topology, load within ±2% of base) reuses its stored cure after one power-flow check. Only feasible cures are stored.
2. **Intensity-dimmed preventive dispatch (SHELM side, photoelectric analogy):** the gate (score above the per-line work function θ) decides *whether* to act; the intensity I = (score − θ)/(1 − θ) of the strongest alarm decides *how much*: dispatch = ED + α(I)·(remedy − ED), α = 0.5 + 0.5·I; an overload already seen is full intensity.

## Test systems (dataset change)

`body.py` now runs IEEE 30, 57 and 118 (PyPower cases; 57/118 use their own quadratic costs). Per-line ratings from a separate reference run per case (seed 999). Same events, rhythms and episode definition as v1/v2. Synthetic data.

## Dev findings that fixed v3 (30-bus dev seeds 200–224 only)

- Predictor: neighbour-line forecast input (+0.001), small MLP core (−0.012), 3-model ensemble (−0.007) vs v2 (0.718 at 1 FA/day per-line, in-sample thresholds). None adopted; **the v3 predictor is the v2 model**. The v3 change is calibration on **10** seeds instead of 5 (v2 overshot to 1.13 FA/day on test).
- Closed loop (dev, n = 5, 7 days each): ED 85.3 MWh overload, reactive 49.3, SHELM-triggered 45.8, always-preventive 46.1. Dendritic memory cut solver presentations 36.9 → 27.5/day at equal overload, with +$19/week extra cost. Intensity-scaled **margins** were worse (up to 65 MWh) and were dropped; the **dimmer** form changed cost by −$1.5/week (no effect on 30-bus). About half of the overload energy is not removable by redispatch alone (oracle floor added to measure this).

## Prediction evaluation (each case)

- Train 200–219 (early stopping 220–224); thresholds on **calibration 240–249**; **test 400–429 (n = 30)**.
- Methods: Loading now; Heart 1 h; Heart multi-horizon (global, + per-line); SHELM (global); SHELM per-line with 5 calibration seeds (v2 rule); **SHELM v3 (per-line, 10 calibration seeds)**.
- Primary: right-line recall at 1 FA/day; Holm over Loading now, Heart 1 h, Heart multi-horizon + per-line.

## Closed-loop evaluation (each case, test seeds 400–409, last 7 days)

Policies: ED only; Reactive Immune-KS; Always preventive; Heart-triggered; SHELM-triggered; SHELM + dendritic memory; SHELM + intensity dimmer; **SHELM + dimmer + memory (full)**; Oracle (actual next load). Redispatch only, 3% margin for forecast-triggered solves. Paired two-sided Wilcoxon over the 10 seeds.

## Success criteria

| | Criterion |
|---|---|
| P1 | SHELM v3 > Loading now and > Heart 1 h at 1 FA/day, Holm p < 0.05, on each case |
| P2 | SHELM v3 > Heart multi-horizon + per-line, Holm p < 0.05, on each case |
| P3 | SHELM v3 test FA/day within 0.8–1.2 on each case (calibration fix) |
| C1 | SHELM-triggered overload energy < Reactive Immune-KS, p < 0.05, on each case |
| C2 | Dendritic memory: presentations/day < SHELM-triggered (p < 0.05) with overload energy ≤ +2% |
| C3 | Dimmer: extra cost < SHELM-triggered (p < 0.05) with overload energy ≤ +2% (dev suggests this fails on 30-bus) |
| C4 | Full system: fewer presentations/day than Always preventive (p < 0.05); overload difference reported |

## Known limits

Synthetic data; redispatch only (no shedding or switching); one model per case (per-line parameters do not transfer between cases); 10 seeds in the closed loop because of solver time on 118-bus.
