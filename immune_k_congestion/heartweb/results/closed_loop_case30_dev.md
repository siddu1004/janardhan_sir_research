# Closed loop — case30: SHELM decides when, Immune-KS decides how

Synthetic case30 (`body.py`, per-line ratings); last 7 days of test seeds 220-224 (n = 5); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|
| ED only | 85.30 +/- 46.48 | 0.0% | 429.0 | 0.0 | 0.0 | 0.0 |
| Reactive Immune-KS | 49.30 +/- 44.17 | 42.2% | 335.2 | 47.9 | 31.8 | 8.8 |
| Always preventive | 46.05 +/- 44.57 | 46.0% | 158.4 | 148.6 | 95.9 | 8.5 |
| Heart-triggered | 45.78 +/- 44.56 | 46.3% | 159.8 | 129.5 | 37.0 | 15.8 |
| SHELM-triggered (fixed 3%) | 45.78 +/- 44.53 | 46.3% | 160.4 | 129.4 | 36.9 | 16.1 |
| SHELM + dendritic memory | 45.84 +/- 44.50 | 46.3% | 159.2 | 148.3 | 27.5 | 101.5 |
| SHELM + intensity dispatch | 55.59 +/- 44.86 | 34.8% | 296.8 | 178.4 | 37.3 | 96.9 |
| SHELM + intensity + memory (full) | 55.29 +/- 44.78 | 35.2% | 293.8 | 213.5 | 26.9 | 105.8 |

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| Reactive Immune-KS | 0.0 | 0.0 | 875 |
| Always preventive | 0.0 | 0.0 | 2641 |
| Heart-triggered | 0.0 | 0.0 | 2276 |
| SHELM-triggered (fixed 3%) | 0.0 | 0.0 | 2306 |
| SHELM + dendritic memory | 1.6 | 7.8 | 2181 |
| SHELM + intensity dispatch | 0.0 | 0.0 | 2162 |
| SHELM + intensity + memory (full) | 1.5 | 8.7 | 2089 |

Paired two-sided Wilcoxon over seeds, SHELM + intensity + memory (full) vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -30.005 | 4 / 1 | 0.188 | +26.9 | +213.5 |
| vs Reactive Immune-KS | +5.995 | 0 / 5 | 0.0625 | -4.9 | +165.7 |
| vs Always preventive | +9.239 | 0 / 5 | 0.0625 | -68.9 | +65.0 |
| vs Heart-triggered | +9.506 | 0 / 5 | 0.0625 | -10.1 | +84.0 |
| vs SHELM-triggered (fixed 3%) | +9.510 | 0 / 5 | 0.0625 | -10.0 | +84.1 |
| vs SHELM + dendritic memory | +9.446 | 0 / 5 | 0.0625 | -0.6 | +65.3 |
| vs SHELM + intensity dispatch | -0.301 | 5 / 0 | 0.0625 | -10.4 | +35.1 |
