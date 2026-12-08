# Closed loop Run 2 — case118: SHELM decides when, Immune-KS decides how

Synthetic case118 (`body.py`, per-line ratings); last 7 days of test seeds 410-419 (n = 10); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 2400.01 +/- 1401.31 | 0.0% | 0% | 3079.0 | 0.0 | 0.0 | 0.0 |
| Reactive Immune-KS | 64.37 +/- 30.73 | 97.3% | 98% | 312.9 | -103951.5 | 42.4 | 752.5 |
| Reactive Immune-KS (3% margin) | 48.06 +/- 36.56 | 98.0% | 98% | 140.2 | -37510.3 | 41.6 | 1069.2 |
| Always preventive | 28.69 +/- 27.58 | 98.8% | 99% | 111.7 | -48800.2 | 95.9 | 42.2 |
| Heart-triggered | 28.99 +/- 26.22 | 98.8% | 99% | 116.7 | -56555.6 | 44.4 | 1053.9 |
| SHELM-triggered | 30.69 +/- 27.13 | 98.7% | 99% | 119.9 | -54874.7 | 43.8 | 1030.2 |
| SHELM + dendritic memory | 29.42 +/- 27.01 | 98.8% | 99% | 111.3 | -45270.1 | 33.3 | 1064.9 |
| SHELM + intensity dimmer | 30.68 +/- 27.14 | 98.7% | 99% | 119.6 | -54570.7 | 43.8 | 1032.8 |
| SHELM + dimmer + memory (full) | 29.61 +/- 27.07 | 98.8% | 99% | 110.7 | -45593.4 | 33.0 | 1059.0 |
| Oracle (actual next load) | 4.70 +/- 7.90 | 99.8% | 100% | 72.5 | -107618.2 | 95.9 | 25.1 |

*(ED − policy) / (ED − oracle): the part of the overload that redispatch with perfect foresight can remove. The rest needs load shedding or topology action, which no policy here uses.

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| Reactive Immune-KS | 0.0 | 0.0 | 56554 |
| Reactive Immune-KS (3% margin) | 0.0 | 0.0 | 57247 |
| Always preventive | 0.0 | 0.0 | 94404 |
| Heart-triggered | 0.0 | 0.0 | 59252 |
| SHELM-triggered | 0.0 | 0.0 | 59403 |
| SHELM + dendritic memory | 0.6 | 9.1 | 103762 |
| SHELM + intensity dimmer | 0.0 | 0.0 | 54480 |
| SHELM + dimmer + memory (full) | 0.5 | 9.5 | 43203 |
| Oracle (actual next load) | 0.0 | 0.0 | 54501 |

Paired two-sided Wilcoxon over seeds, SHELM + dimmer + memory (full) vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -2370.394 | 10 / 0 | 0.00195 | +33.0 | -45593.4 |
| vs Reactive Immune-KS | -34.752 | 9 / 1 | 0.00391 | -9.4 | +58358.2 |
| vs Reactive Immune-KS (3% margin) | -18.443 | 8 / 2 | 0.0371 | -8.6 | -8083.1 |
| vs Always preventive | +0.919 | 3 / 7 | 0.193 | -62.9 | +3206.8 |
| vs Heart-triggered | +0.629 | 5 / 5 | 0.625 | -11.4 | +10962.2 |
| vs SHELM-triggered | -1.078 | 6 / 4 | 0.846 | -10.8 | +9281.4 |
| vs SHELM + dendritic memory | +0.197 | 3 / 4 | 0.922 | -0.3 | -323.3 |
| vs SHELM + intensity dimmer | -1.069 | 6 / 4 | 0.846 | -10.8 | +8977.4 |
| vs Oracle (actual next load) | +24.918 | 0 / 10 | 0.00195 | -62.9 | +62024.9 |
