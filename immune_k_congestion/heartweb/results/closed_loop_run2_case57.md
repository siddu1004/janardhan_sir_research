# Closed loop Run 2 — case57: SHELM decides when, Immune-KS decides how

Synthetic case57 (`body.py`, per-line ratings); last 7 days of test seeds 410-419 (n = 10); triggers at the 1 FA/day operating point from `run_v3.py`; Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.

| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ED only | 964.31 +/- 1641.09 | 0.0% | 0% | 1074.6 | 0.0 | 0.0 | 0.0 |
| Reactive Immune-KS | 551.42 +/- 417.62 | 42.8% | 71% | 1013.2 | 9258.0 | 31.4 | 378.3 |
| Reactive Immune-KS (3% margin) | 506.38 +/- 420.09 | 47.5% | 78% | 902.9 | 16163.1 | 31.5 | 332.8 |
| Always preventive | 443.83 +/- 407.48 | 54.0% | 89% | 791.4 | 15521.4 | 95.9 | 272.4 |
| Heart-triggered | 442.71 +/- 408.26 | 54.1% | 89% | 783.6 | 15312.2 | 33.3 | 342.4 |
| SHELM-triggered | 442.55 +/- 408.18 | 54.1% | 89% | 783.6 | 15346.5 | 33.8 | 335.4 |
| SHELM + dendritic memory | 442.12 +/- 408.00 | 54.2% | 89% | 779.9 | 15549.9 | 32.2 | 331.8 |
| SHELM + intensity dimmer | 442.85 +/- 408.50 | 54.1% | 89% | 783.2 | 15145.4 | 33.8 | 343.4 |
| SHELM + dimmer + memory (full) | 442.42 +/- 408.32 | 54.1% | 89% | 779.5 | 15345.3 | 32.3 | 361.3 |
| Oracle (actual next load) | 378.90 +/- 360.66 | 60.7% | 100% | 710.8 | 7777.4 | 95.9 | 134.8 |

*(ED − policy) / (ED − oracle): the part of the overload that redispatch with perfect foresight can remove. The rest needs load shedding or topology action, which no policy here uses.

| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |
|---|---:|---:|---:|
| ED only | 0.0 | 0.0 | 0 |
| Reactive Immune-KS | 0.0 | 0.0 | 14513 |
| Reactive Immune-KS (3% margin) | 0.0 | 0.0 | 11346 |
| Always preventive | 0.0 | 0.0 | 26727 |
| Heart-triggered | 0.0 | 0.0 | 12150 |
| SHELM-triggered | 0.0 | 0.0 | 12068 |
| SHELM + dendritic memory | 0.1 | 1.3 | 11622 |
| SHELM + intensity dimmer | 0.0 | 0.0 | 12018 |
| SHELM + dimmer + memory (full) | 0.1 | 1.2 | 12202 |
| Oracle (actual next load) | 0.0 | 0.0 | 23792 |

Paired two-sided Wilcoxon over seeds, SHELM + dimmer + memory (full) vs each (overload energy; presentations/day):

| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |
|---|---:|---:|---:|---:|---:|
| vs ED only | -521.884 | 10 / 0 | 0.00195 | +32.3 | +15345.3 |
| vs Reactive Immune-KS | -108.993 | 10 / 0 | 0.00195 | +0.9 | +6087.2 |
| vs Reactive Immune-KS (3% margin) | -63.954 | 10 / 0 | 0.00195 | +0.8 | -817.9 |
| vs Always preventive | -1.408 | 9 / 1 | 0.00977 | -63.6 | -176.1 |
| vs Heart-triggered | -0.282 | 7 / 3 | 0.0645 | -1.0 | +33.1 |
| vs SHELM-triggered | -0.126 | 6 / 4 | 0.492 | -1.5 | -1.3 |
| vs SHELM + dendritic memory | +0.303 | 3 / 7 | 0.105 | +0.1 | -204.6 |
| vs SHELM + intensity dimmer | -0.425 | 10 / 0 | 0.00195 | -1.5 | +199.9 |
| vs Oracle (actual next load) | +63.525 | 0 / 10 | 0.00195 | -63.6 | +7567.8 |
