# Closed loop — case57: SHELM decides when, Immune-KS decides how

Synthetic case57 (`body.py`, per-line ratings); last 7 days of test seeds 400-409 (n = 10); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 383.30 +/- 482.15 | 0.0% | 0% | 687.4 | 0.0 | 0.0 | 0.0 |
| Reactive Immune-KS | 518.16 +/- 506.87 | -35.2% | -131% | 860.7 | 7312.4 | 31.5 | 203.5 |
| Always preventive | 344.22 +/- 498.74 | 10.2% | 38% | 521.9 | 10029.6 | 95.9 | 123.3 |
| Heart-triggered | 334.46 +/- 489.98 | 12.7% | 48% | 499.1 | 11051.9 | 29.6 | 161.8 |
| SHELM-triggered | 334.53 +/- 489.73 | 12.7% | 47% | 497.6 | 10999.9 | 29.8 | 153.8 |
| SHELM + dendritic memory | 333.72 +/- 489.56 | 12.9% | 48% | 493.9 | 11256.4 | 28.2 | 158.2 |
| SHELM + intensity dimmer | 334.86 +/- 489.44 | 12.6% | 47% | 498.8 | 10862.8 | 29.8 | 152.2 |
| SHELM + dimmer + memory (full) | 334.04 +/- 489.31 | 12.9% | 48% | 495.3 | 11117.3 | 28.2 | 151.0 |
| Oracle (actual next load) | 280.57 +/- 427.96 | 26.8% | 100% | 506.0 | 2667.7 | 95.9 | 59.4 |

*(ED − policy) / (ED − oracle): the part of the overload that redispatch with perfect foresight can remove. The rest needs load shedding or topology action, which no policy here uses.

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| Reactive Immune-KS | 0.0 | 0.0 | 6951 |
| Always preventive | 0.0 | 0.0 | 12965 |
| Heart-triggered | 0.0 | 0.0 | 5296 |
| SHELM-triggered | 0.0 | 0.0 | 5250 |
| SHELM + dendritic memory | 0.1 | 1.5 | 4850 |
| SHELM + intensity dimmer | 0.0 | 0.0 | 5159 |
| SHELM + dimmer + memory (full) | 0.0 | 1.4 | 4833 |
| Oracle (actual next load) | 0.0 | 0.0 | 12471 |

Paired two-sided Wilcoxon over seeds, SHELM + dimmer + memory (full) vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -49.263 | 10 / 0 | 0.00195 | +28.2 | +11117.3 |
| vs Reactive Immune-KS | -184.127 | 10 / 0 | 0.00195 | -3.2 | +3804.9 |
| vs Always preventive | -10.183 | 9 / 1 | 0.00391 | -67.6 | +1087.7 |
| vs Heart-triggered | -0.425 | 6 / 4 | 0.492 | -1.3 | +65.4 |
| vs SHELM-triggered | -0.491 | 6 / 4 | 0.232 | -1.5 | +117.4 |
| vs SHELM + dendritic memory | +0.318 | 3 / 7 | 0.232 | +0.1 | -139.1 |
| vs SHELM + intensity dimmer | -0.822 | 9 / 0 | 0.00391 | -1.5 | +254.5 |
| vs Oracle (actual next load) | +53.467 | 0 / 10 | 0.00195 | -67.6 | +8449.6 |
