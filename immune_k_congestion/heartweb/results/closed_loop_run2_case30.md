# Closed loop Run 2 — case30: SHELM decides when, Immune-KS decides how

Synthetic case30 (`body.py`, per-line ratings); last 7 days of test seeds 410-419 (n = 10); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 68.15 +/- 52.30 | 0.0% | 0% | 485.4 | 0.0 | 0.0 | 0.0 |
| Reactive Immune-KS | 41.57 +/- 28.99 | 39.0% | 59% | 450.0 | 62.2 | 31.4 | 24.4 |
| Reactive Immune-KS (3% margin) | 41.03 +/- 32.52 | 39.8% | 60% | 253.4 | 134.4 | 31.2 | 221.7 |
| Always preventive | 41.32 +/- 32.27 | 39.4% | 60% | 227.4 | 152.4 | 95.9 | 17.4 |
| Heart-triggered | 41.19 +/- 32.59 | 39.6% | 60% | 225.8 | 138.6 | 35.2 | 214.3 |
| SHELM-triggered | 41.19 +/- 32.56 | 39.6% | 60% | 227.1 | 140.8 | 35.9 | 214.2 |
| SHELM + dendritic memory | 41.13 +/- 32.56 | 39.6% | 60% | 227.1 | 142.9 | 30.0 | 224.9 |
| SHELM + intensity dimmer | 41.16 +/- 32.57 | 39.6% | 60% | 226.6 | 139.6 | 35.9 | 213.8 |
| SHELM + dimmer + memory (full) | 41.11 +/- 32.57 | 39.7% | 60% | 226.7 | 141.4 | 30.0 | 228.5 |
| Oracle (actual next load) | 23.12 +/- 24.85 | 66.1% | 100% | 196.4 | 57.1 | 95.9 | 1.9 |

*(ED − policy) / (ED − oracle): the part of the overload that redispatch with perfect foresight can remove. The rest needs load shedding or topology action, which no policy here uses.

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| Reactive Immune-KS | 0.0 | 0.0 | 3033 |
| Reactive Immune-KS (3% margin) | 0.0 | 0.0 | 6091 |
| Always preventive | 0.0 | 0.0 | 6982 |
| Heart-triggered | 0.0 | 0.0 | 5800 |
| SHELM-triggered | 0.0 | 0.0 | 5938 |
| SHELM + dendritic memory | 1.6 | 4.0 | 5556 |
| SHELM + intensity dimmer | 0.0 | 0.0 | 6032 |
| SHELM + dimmer + memory (full) | 1.7 | 3.8 | 6248 |
| Oracle (actual next load) | 0.0 | 0.0 | 3342 |

Paired two-sided Wilcoxon over seeds, SHELM + dimmer + memory (full) vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -27.037 | 10 / 0 | 0.00195 | +30.0 | +141.4 |
| vs Reactive Immune-KS | -0.457 | 7 / 3 | 0.557 | -1.4 | +79.2 |
| vs Reactive Immune-KS (3% margin) | +0.085 | 5 / 5 | 0.922 | -1.2 | +7.1 |
| vs Always preventive | -0.209 | 6 / 4 | 0.232 | -65.8 | -10.9 |
| vs Heart-triggered | -0.084 | 7 / 3 | 0.375 | -5.2 | +2.8 |
| vs SHELM-triggered | -0.076 | 10 / 0 | 0.00195 | -5.9 | +0.7 |
| vs SHELM + dendritic memory | -0.022 | 9 / 1 | 0.0645 | +0.0 | -1.4 |
| vs SHELM + intensity dimmer | -0.046 | 7 / 2 | 0.0391 | -5.8 | +1.9 |
| vs Oracle (actual next load) | +17.988 | 0 / 10 | 0.00195 | -65.8 | +84.3 |
