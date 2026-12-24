# AC-OPF yardstick (Sec. VII-E)

Solver: MATPOWER primal-dual interior point (PIPS) bundled in pandapower 3.5.4, run on the same PyPower case data, cost coefficients, load and voltage band as the proposed method. `fixed` pins generator-bus |V| to the case set-points (same decision space as the proposed method); `free` lets them move inside the voltage band (lower bound). Line limit: |Pf| and |Pt| <= rate (OPF_FLOW_LIM=1), identical to the proposed method; an MVA variant is shown at 1.00x. `Gate check` re-runs each OPF dispatch through the proposed method's own AC Newton-Raphson power flow (MW both-ends limit). Gap = (proposed - OPF) / OPF. Times are medians of 5 runs after one warm-up, all serial.

`fixed (PV/PQ)` uses the standard power-flow rule: a generator whose Q reaches a limit holds Q there and its |V| is released; the switched set is seeded from a base-case power flow (not from the proposed method) and iterated until the OPF's own Q-limit pattern is stable. `strict` pins every generator |V| with Q limits enforced, which is stricter than any power flow, and is shown only for transparency.

| Case | Load | Method | Limit | OPF converged | Cost ($/hr) | Gap of proposed (%) | Gate check | Gate cost ($/hr) | AC flows | Time (ms) | PQ-switched gen buses |
|---|---:|---|---|---|---:|---:|---|---:|---:|---:|---|
| IEEE 30-bus (Case 1) | 0.90x | Proposed (Immune-KS) | MW both ends | yes | 735.05 | — | feasible | 735.05 | 5 | 27.7 |  |
| IEEE 30-bus (Case 1) | 0.90x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 735.05 | +0.000 | feasible | 735.05 | n/a | 334.0 |  (seed: base-case PF) |
| IEEE 30-bus (Case 1) | 0.90x | AC-OPF, gen V free | MW both ends | yes | 733.80 | +0.171 | feasible | 733.80 | n/a | 379.0 |  |
| IEEE 30-bus (Case 1) | 0.90x | AC-OPF, all gen V pinned (strict) | MW both ends | yes | 735.05 | +0.000 | feasible | 735.05 | n/a | 316.0 |  |
| IEEE 30-bus (Case 1) | 1.00x | Proposed (Immune-KS) | MW both ends | yes | 806.46 | — | feasible | 806.46 | 5 | 32.0 |  |
| IEEE 30-bus (Case 1) | 1.00x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 806.46 | +0.000 | feasible | 806.46 | n/a | 320.9 |  (seed: base-case PF) |
| IEEE 30-bus (Case 1) | 1.00x | AC-OPF, gen V free | MW both ends | yes | 804.91 | +0.193 | feasible | 804.91 | n/a | 382.0 |  |
| IEEE 30-bus (Case 1) | 1.00x | AC-OPF, all gen V pinned (strict) | MW both ends | yes | 806.46 | +0.000 | feasible | 806.46 | n/a | 333.8 |  |
| IEEE 30-bus (Case 1) | 1.00x | AC-OPF, gen V fixed (PV/PQ), MVA limit | MVA both ends | NO | 941.92 | n/a | VIOLATES | nan | n/a | 868.7 |  (seed: base-case PF) |
| IEEE 30-bus (Case 1) | 1.10x | Proposed (Immune-KS) | MW both ends | yes | 883.28 | — | feasible | 883.28 | 5 | 26.8 |  |
| IEEE 30-bus (Case 1) | 1.10x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 883.26 | +0.002 | feasible | 883.26 | n/a | 303.6 |  (seed: base-case PF) |
| IEEE 30-bus (Case 1) | 1.10x | AC-OPF, gen V free | MW both ends | yes | 880.57 | +0.307 | feasible | 880.57 | n/a | 321.2 |  |
| IEEE 30-bus (Case 1) | 1.10x | AC-OPF, all gen V pinned (strict) | MW both ends | yes | 883.26 | +0.002 | feasible | 883.26 | n/a | 275.0 |  |
| IEEE 30-bus (Case 1) | 1.20x | Proposed (Immune-KS) | MW both ends | yes | 970.61 | — | feasible | 970.61 | 5 | 24.7 |  |
| IEEE 30-bus (Case 1) | 1.20x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 970.56 | +0.006 | feasible | 970.56 | n/a | 359.3 |  (seed: base-case PF) |
| IEEE 30-bus (Case 1) | 1.20x | AC-OPF, gen V free | MW both ends | yes | 963.79 | +0.708 | feasible | 963.79 | n/a | 354.7 |  |
| IEEE 30-bus (Case 1) | 1.20x | AC-OPF, all gen V pinned (strict) | MW both ends | yes | 970.56 | +0.006 | feasible | 970.56 | n/a | 356.7 |  |
| IEEE 57-bus (Case 2) | 0.95x | Proposed (Immune-KS) | MW both ends | yes | 39,260.45 | — | feasible | 39,260.45 | 13 | 77.0 |  |
| IEEE 57-bus (Case 2) | 0.95x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 39,260.05 | +0.001 | feasible | 39,260.05 | n/a | 736.9 | 2 3 6 9 (seed: base-case PF) |
| IEEE 57-bus (Case 2) | 0.95x | AC-OPF, gen V free | MW both ends | yes | 39,163.51 | +0.248 | feasible | 39,163.51 | n/a | 342.9 |  |
| IEEE 57-bus (Case 2) | 0.95x | AC-OPF, all gen V pinned (strict) | MW both ends | NO | 44,794.15 | n/a | VIOLATES | nan | n/a | 796.5 |  |
| IEEE 57-bus (Case 2) | 1.00x | Proposed (Immune-KS) | MW both ends | yes | 42,023.28 | — | feasible | 42,023.28 | 13 | 87.1 |  |
| IEEE 57-bus (Case 2) | 1.00x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 42,022.65 | +0.001 | feasible | 42,022.65 | n/a | 673.4 | 2 3 6 9 (seed: base-case PF) |
| IEEE 57-bus (Case 2) | 1.00x | AC-OPF, gen V free | MW both ends | yes | 41,907.52 | +0.276 | feasible | 41,907.52 | n/a | 348.0 |  |
| IEEE 57-bus (Case 2) | 1.00x | AC-OPF, all gen V pinned (strict) | MW both ends | yes | 44,978.73 | -6.571 | feasible | 44,978.73 | n/a | 352.3 |  |
| IEEE 57-bus (Case 2) | 1.00x | AC-OPF, gen V fixed (PV/PQ), MVA limit | MVA both ends | yes | 42,026.83 | -0.008 | feasible | 42,026.83 | n/a | 687.4 | 2 3 6 9 (seed: base-case PF) |
| IEEE 57-bus (Case 2) | 1.05x | Proposed (Immune-KS) | MW both ends | yes | 46,628.38 | — | feasible | 46,628.38 | 165 | 532.5 |  |
| IEEE 57-bus (Case 2) | 1.05x | AC-OPF, gen V fixed (PV/PQ) | MW both ends | yes | 46,010.85 | +1.342 | feasible | 46,010.85 | n/a | 1058.1 | 2 3 6 9 (seed: PF at free-V OPF dispatch) |
| IEEE 57-bus (Case 2) | 1.05x | AC-OPF, gen V free | MW both ends | yes | 44,812.48 | +4.052 | feasible | 44,812.48 | n/a | 307.6 |  |
| IEEE 57-bus (Case 2) | 1.05x | AC-OPF, all gen V pinned (strict) | MW both ends | NO | 48,791.17 | n/a | VIOLATES | nan | n/a | 329.2 |  |
