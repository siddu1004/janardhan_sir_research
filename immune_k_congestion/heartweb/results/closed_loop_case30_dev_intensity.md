# Closed loop — case30: SHELM decides when, Immune-KS decides how

Synthetic case30 (`body.py`, per-line ratings); last 7 days of test seeds 220-224 (n = 5); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 85.30 +/- 46.48 | 0.0% | 429.0 | 0.0 | 0.0 | 0.0 |
| SHELM-triggered (fixed 3%) | 45.78 +/- 44.53 | 46.3% | 160.4 | 129.4 | 36.9 | 14.5 |
| I-a base3 alarm3-8 | 45.86 +/- 44.59 | 46.2% | 161.4 | 156.5 | 60.1 | 105.0 |
| I-b base3 alarm1-6 | 45.89 +/- 44.52 | 46.2% | 161.6 | 146.1 | 58.4 | 105.4 |
| I-d base0 alarm1-6 | 46.99 +/- 45.25 | 44.9% | 211.0 | 144.3 | 52.9 | 103.2 |
| I-b + memory | 45.81 +/- 44.39 | 46.3% | 161.2 | 156.1 | 50.5 | 108.1 |

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| SHELM-triggered (fixed 3%) | 0.0 | 0.0 | 2381 |
| I-a base3 alarm3-8 | 0.0 | 0.0 | 5136 |
| I-b base3 alarm1-6 | 0.0 | 0.0 | 5047 |
| I-d base0 alarm1-6 | 0.0 | 0.0 | 3772 |
| I-b + memory | 1.1 | 6.8 | 4982 |

Paired two-sided Wilcoxon over seeds, I-b + memory vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -39.490 | 5 / 0 | 0.0625 | +50.5 | +156.1 |
| vs SHELM-triggered (fixed 3%) | +0.025 | 3 / 2 | 1 | +13.6 | +26.7 |
| vs I-a base3 alarm3-8 | -0.059 | 3 / 2 | 0.625 | -9.6 | -0.4 |
| vs I-b base3 alarm1-6 | -0.086 | 4 / 1 | 0.188 | -8.0 | +10.0 |
| vs I-d base0 alarm1-6 | -1.188 | 5 / 0 | 0.0625 | -2.5 | +11.8 |
