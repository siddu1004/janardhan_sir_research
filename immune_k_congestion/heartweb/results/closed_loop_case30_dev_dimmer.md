# Closed loop — case30: SHELM decides when, Immune-KS decides how

Synthetic case30 (`body.py`, per-line ratings); last 7 days of test seeds 220-224 (n = 5); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 85.30 +/- 46.48 | 0.0% | 429.0 | 0.0 | 0.0 | 0.0 |
| SHELM-triggered (fixed 3%) | 45.78 +/- 44.53 | 46.3% | 160.4 | 129.4 | 36.9 | 15.5 |
| Dimmer a_min 0.25 | 45.76 +/- 44.54 | 46.4% | 160.0 | 127.9 | 36.9 | 17.5 |
| Dimmer a_min 0.5 | 45.74 +/- 44.55 | 46.4% | 160.0 | 128.3 | 36.9 | 19.8 |
| Dimmer 0.5 + memory | 45.80 +/- 44.53 | 46.3% | 159.2 | 145.7 | 27.7 | 105.3 |

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| SHELM-triggered (fixed 3%) | 0.0 | 0.0 | 2472 |
| Dimmer a_min 0.25 | 0.0 | 0.0 | 2491 |
| Dimmer a_min 0.5 | 0.0 | 0.0 | 2485 |
| Dimmer 0.5 + memory | 1.9 | 7.3 | 2437 |

Paired two-sided Wilcoxon over seeds, Dimmer 0.5 + memory vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -39.497 | 5 / 0 | 0.0625 | +27.7 | +145.7 |
| vs SHELM-triggered (fixed 3%) | +0.018 | 3 / 2 | 1 | -9.2 | +16.3 |
| vs Dimmer a_min 0.25 | +0.038 | 2 / 3 | 0.625 | -9.2 | +17.8 |
| vs Dimmer a_min 0.5 | +0.053 | 1 / 4 | 0.438 | -9.2 | +17.3 |
