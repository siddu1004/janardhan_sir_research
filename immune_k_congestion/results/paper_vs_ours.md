# IEEE 30-bus: paper vs. our Newton-Raphson (same input)
Input: PyPower `case30()`, 100 MVA base, 30 MW line limit, Table 1 costs. Q-limits enforced (none violated); with Q free the max |dV| is 0.0e+00 pu.
| Quantity | Paper | Our code (v2) |
|---|---|---|
| Buses / Generators / Branches | 30 / 6 / 41 | 30 / 6 / 41 |
| Loads / Shunts / Transformers (Table 3) | 20 / 2 / 0 | 20 / 2 / 0 |
| Inter-ties / Areas | 7 / 3 | 7 / 3 |
| Total gen capacity P (MW) | 335.0 | 335.0 |
| Total gen capacity Q (MVAr) | -95.0 to 405.9 | -95.0 to 405.9 |
| Generation actual P (MW) | 191.6 | 191.644 |
| Generation actual Q (MVAr) | 100.4 | 100.415 |
| Load P (MW) | 189.2 | 189.200 |
| Load Q (MVAr) | 107.2 | 107.200 |
| Shunt injection P / Q | -0.0 / 0.2 | -0.000 / 0.222 |
| Losses I^2Z  P (MW) | 2.44 | 2.4438 |
| Losses I^2Z  Q (MVAr) | 8.99 | 8.9899 |
| Branch charging (MVAr) | 15.6 | 15.553 |
| Total inter-tie flow P / Q | 33.2 / 27.1 | 33.18 / 27.08 |
| Min |V| | 0.961 pu @ bus 8 | 0.9606 pu @ bus 8 |
| Max |V| | 1.000 pu @ bus 1 | 1.0000 pu @ bus 1 |
| Min angle | -3.96 deg @ bus 19 | -3.958 deg @ bus 19 |
| Max angle | 1.48 deg @ bus 13 | 1.476 deg @ bus 13 |
| Max P loss | 0.29 MW @ line 2-6 | 0.2892 MW @ line 2-6 |
| Max Q loss | 2.10 MVAr @ line 12-13 | 2.0970 MVAr @ line 12-13 |
| Congested lines (>30 MW) (Table 4) | [15] | [15] |
| Line 15 flow (Table 4) | 37.00 MW | 37.0000 MW (bus 12-13) |
| Line 15 ATC before (Fig. 3b) | about -7 MW | -7.0000 MW |
| NR iterations | 5-10 (tol about 1e-6) | 4 (tol 1e-10) |
| Gen cost before re-dispatch (Table 4) | 854.76 $ | 854.76 $ with case-file slack 23.54 MW; 862.04 $ with solved slack 25.974 MW |

## Fig. 3a line flows (paper values read off the plot, +/-1 MW) vs ours

| Line idx | From-To | Paper (approx.) | Ours P_ft MW | ATC ours |
|---|---|---|---|---|
| 0 | 1-2 | ~11 | 10.891 | 19.109 |
| 1 | 1-3 | ~15 | 15.083 | 14.917 |
| 2 | 2-4 | ~16 | 16.067 | 13.933 |
| 3 | 3-4 | ~12.5 | 12.557 | 17.443 |
| 4 | 2-5 | ~14 | 13.792 | 16.208 |
| 5 | 2-6 | ~20 | 20.275 | 9.725 |
| 6 | 4-6 | ~22.5 | 22.499 | 7.501 |
| 7 | 5-7 | ~14 | 13.682 | 16.318 |
| 8 | 6-7 | ~9.5 | 9.270 | 20.730 |
| 9 | 6-8 | ~25 | 24.822 | 5.178 |
| 10 | 6-9 | ~6 | 5.789 | 24.211 |
| 15 | 12-13 | ~37 | 37.000 | -7.000 |
| 28 | 21-22 | ~20 | 19.778 | 10.222 |
