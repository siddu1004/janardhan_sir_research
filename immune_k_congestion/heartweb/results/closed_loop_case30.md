# Closed loop — case30: SHELM decides when, Immune-KS decides how

Synthetic case30 (`body.py`, per-line ratings); last 7 days of test seeds 400-409 (n = 10); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 37.32 +/- 37.71 | 0.0% | 0% | 374.7 | 0.0 | 0.0 | 0.0 |
| Reactive Immune-KS | 22.46 +/- 17.11 | 39.8% | 54% | 309.3 | 33.5 | 29.1 | 9.7 |
| Always preventive | 20.59 +/- 19.01 | 44.8% | 61% | 142.5 | 106.5 | 95.9 | 9.3 |
| Heart-triggered | 19.82 +/- 19.18 | 46.9% | 64% | 145.8 | 85.5 | 34.2 | 17.3 |
| SHELM-triggered | 19.87 +/- 19.18 | 46.7% | 63% | 146.7 | 87.0 | 34.4 | 15.9 |
| SHELM + dendritic memory | 19.90 +/- 19.17 | 46.7% | 63% | 146.2 | 94.3 | 24.2 | 104.3 |
| SHELM + intensity dimmer | 19.86 +/- 19.17 | 46.8% | 63% | 145.9 | 85.3 | 34.3 | 16.1 |
| SHELM + dimmer + memory (full) | 19.89 +/- 19.18 | 46.7% | 63% | 145.3 | 92.3 | 24.2 | 104.6 |
| Oracle (actual next load) | 9.80 +/- 11.56 | 73.7% | 100% | 118.9 | 28.4 | 95.9 | 0.9 |

*(ED − policy) / (ED − oracle): the part of the overload that redispatch with perfect foresight can remove. The rest needs load shedding or topology action, which no policy here uses.

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| Reactive Immune-KS | 0.0 | 0.0 | 1005 |
| Always preventive | 0.0 | 0.0 | 2492 |
| Heart-triggered | 0.0 | 0.0 | 2042 |
| SHELM-triggered | 0.0 | 0.0 | 2024 |
| SHELM + dendritic memory | 1.5 | 8.8 | 1950 |
| SHELM + intensity dimmer | 0.0 | 0.0 | 2112 |
| SHELM + dimmer + memory (full) | 1.8 | 8.3 | 1969 |
| Oracle (actual next load) | 0.0 | 0.0 | 1118 |

Paired two-sided Wilcoxon over seeds, SHELM + dimmer + memory (full) vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -17.421 | 10 / 0 | 0.00195 | +24.2 | +92.3 |
| vs Reactive Immune-KS | -2.568 | 9 / 1 | 0.0488 | -4.9 | +58.9 |
| vs Always preventive | -0.700 | 7 / 3 | 0.193 | -71.6 | -14.2 |
| vs Heart-triggered | +0.070 | 5 / 5 | 0.846 | -10.0 | +6.9 |
| vs SHELM-triggered | +0.021 | 6 / 4 | 0.695 | -10.2 | +5.3 |
| vs SHELM + dendritic memory | -0.002 | 7 / 3 | 0.432 | +0.0 | -2.0 |
| vs SHELM + intensity dimmer | +0.029 | 5 / 3 | 0.734 | -10.1 | +7.0 |
| vs Oracle (actual next load) | +10.098 | 0 / 10 | 0.00195 | -71.6 | +63.9 |
