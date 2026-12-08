# SHELM v3 + Immune-KS: pre-declared criteria

From `shelm_v3_<case>_test.csv` and `closed_loop_<case>.csv` (Run 1, seeds 400–409), `closed_loop_run2_<case>.csv` (Run 2, seeds 410–419).

| Case | Criterion | Result | Met? |
|---|---|---|---|
| case30 | P1 > Loading now, Heart 1 h | 0.751 vs 0.148, 0.707; Holm p 5.6e-09, 1.3e-05 | Yes |
| case30 | P2 > Heart multi-horizon + per-line | 0.751 vs 0.722; Holm p 2.3e-05 | Yes |
| case30 | P3 test FA/day in 0.8-1.2 | 1.29 (Heart 1 h 1.17) | No |
| case30 Run 1 | C1 SHELM-triggered < Reactive (overload MWh) | 19.87 vs 22.46; 9/1 seeds; p 0.049 | Yes |
| case30 Run 1 | C2 memory: fewer presentations, overload ≤ +2% | 24.2 vs 34.4/day (p 0.002); overload 19.90 vs 19.87 MWh | Yes |
| case30 Run 1 | C3 dimmer: lower extra cost, overload ≤ +2% | $85.3 vs $87.0 (p 0.002); overload 19.86 vs 19.87 MWh | Yes |
| case30 Run 1 | C4 full vs Always preventive: fewer presentations | 24.2 vs 95.9/day (p 0.002); overload 19.89 vs 20.59 MWh (p 0.19) | Yes |
| case30 Run 2 | C1 SHELM-triggered < Reactive (overload MWh) | 41.19 vs 41.57; 7/3 seeds; p 0.56 | No |
| case30 Run 2 | C2 memory: fewer presentations, overload ≤ +2% | 30.0 vs 35.9/day (p 0.002); overload 41.13 vs 41.19 MWh | Yes |
| case30 Run 2 | C3 dimmer: lower extra cost, overload ≤ +2% | $139.6 vs $140.8 (p 0.0039); overload 41.16 vs 41.19 MWh | Yes |
| case30 Run 2 | C4 full vs Always preventive: fewer presentations | 30.0 vs 95.9/day (p 0.002); overload 41.11 vs 41.32 MWh (p 0.23) | Yes |
| case30 Run 2 | C1b SHELM-triggered < Reactive (3% margin) | 41.19 vs 41.03; 5/5 seeds; p 0.77 | No |
| case57 | P1 > Loading now, Heart 1 h | 0.594 vs 0.059, 0.476; Holm p 5.6e-09, 5.6e-09 | Yes |
| case57 | P2 > Heart multi-horizon + per-line | 0.594 vs 0.539; Holm p 5.6e-09 | Yes |
| case57 | P3 test FA/day in 0.8-1.2 | 1.08 (Heart 1 h 1.05) | Yes |
| case57 Run 1 | C1 SHELM-triggered < Reactive (overload MWh) | 334.53 vs 518.16; 10/0 seeds; p 0.002 | Yes |
| case57 Run 1 | C2 memory: fewer presentations, overload ≤ +2% | 28.2 vs 29.8/day (p 0.002); overload 333.72 vs 334.53 MWh | Yes |
| case57 Run 1 | C3 dimmer: lower extra cost, overload ≤ +2% | $10862.8 vs $10999.9 (p 0.0039); overload 334.86 vs 334.53 MWh | Yes |
| case57 Run 1 | C4 full vs Always preventive: fewer presentations | 28.2 vs 95.9/day (p 0.002); overload 334.04 vs 344.22 MWh (p 0.0039) | Yes |
| case57 Run 2 | C1 SHELM-triggered < Reactive (overload MWh) | 442.55 vs 551.42; 10/0 seeds; p 0.002 | Yes |
| case57 Run 2 | C2 memory: fewer presentations, overload ≤ +2% | 32.2 vs 33.8/day (p 0.002); overload 442.12 vs 442.55 MWh | Yes |
| case57 Run 2 | C3 dimmer: lower extra cost, overload ≤ +2% | $15145.4 vs $15346.5 (p 0.002); overload 442.85 vs 442.55 MWh | Yes |
| case57 Run 2 | C4 full vs Always preventive: fewer presentations | 32.3 vs 95.9/day (p 0.002); overload 442.42 vs 443.83 MWh (p 0.0098) | Yes |
| case57 Run 2 | C1b SHELM-triggered < Reactive (3% margin) | 442.55 vs 506.38; 10/0 seeds; p 0.002 | Yes |
| case118 | P1 > Loading now, Heart 1 h | 0.629 vs 0.023, 0.502; Holm p 5.6e-09, 5.6e-09 | Yes |
| case118 | P2 > Heart multi-horizon + per-line | 0.629 vs 0.610; Holm p 3.2e-06 | Yes |
| case118 | P3 test FA/day in 0.8-1.2 | 1.11 (Heart 1 h 1.12) | Yes |
| case118 Run 2 | C1 SHELM-triggered < Reactive (overload MWh) | 30.69 vs 64.37; 9/1 seeds; p 0.0059 | Yes |
| case118 Run 2 | C2 memory: fewer presentations, overload ≤ +2% | 33.3 vs 43.8/day (p 0.002); overload 29.42 vs 30.69 MWh | Yes |
| case118 Run 2 | C3 dimmer: lower extra cost, overload ≤ +2% | $-54570.7 vs $-54874.7 (p 0.002); overload 30.68 vs 30.69 MWh | No |
| case118 Run 2 | C4 full vs Always preventive: fewer presentations | 33.0 vs 95.9/day (p 0.002); overload 29.61 vs 28.69 MWh (p 0.19) | Yes |
| case118 Run 2 | C1b SHELM-triggered < Reactive (3% margin) | 30.69 vs 48.06; 8/2 seeds; p 0.064 | No |
