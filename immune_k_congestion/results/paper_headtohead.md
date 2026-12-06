# Immune-KS vs Varghese et al. (Franklin Open 2025) — Exact Head-to-Head

Same system and values as the paper: PyPower `case30()`, Table 1 costs, 30 MW line limit, NR load flow; paper PSO with Table 2 settings (swarm 50, 25 iters, w=0.5, c1=1.5, c2=2, lambda=20).

## 1. Static paper case (30 seeds)

| Method | Feasible | Mean cost ($/hr) | Std | Best | Worst | AC load flows | Time (ms) | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Paper PSO - as published (claimed objective) | n/a/30 | 637.88 | 1.39 | 636.62 | 642.02 | 1301 | 1108.0 | unbilled slack, sending-end only |
| Paper PSO - as published (true AC check) | 17/30 | 818.36 | 2.06 | 815.03 | 823.86 | 1301 | 1108.0 | same dispatch, real physics |
| Paper PSO - corrected physics | 30/30 | 806.46 | 0.00 | 806.46 | 806.47 | 1301 | 1077.8 | converged at iter 12.6 (mean) |
| Immune-KS (ours) | 30/30 | 806.46 | 0.00 | 806.46 | 806.46 | 4 | 20.9 | deterministic fast path |

Paper reported: cost $854.76 -> $639.87, converged in 19 iterations, 15.4 s.

## 2. Dispatch and Line 15 (bus 12-13) after re-dispatch (seed 0)

| Generator | Before (case file) | Paper PSO as published (true) | Paper PSO corrected (best) | Immune-KS |
|---|---:|---:|---:|---:|
| G1 (bus 1, slack) | 25.97 | 57.32 | 43.09 | 42.96 |
| G2 (bus 2) | 60.97 | 64.95 | 57.02 | 57.16 |
| G3 (bus 22) | 21.59 | 48.98 | 50.00 | 50.00 |
| G4 (bus 27) | 26.91 | 10.24 | 15.81 | 15.79 |
| G5 (bus 23) | 19.20 | 0.99 | 5.28 | 5.26 |
| G6 (bus 13) | 37.00 | 10.39 | 20.78 | 20.81 |
| **Line 15 flow (MW)** | 37.00 | 10.39 | 20.78 | 20.81 |
| **Line 15 ATC (MW)** | -7.00 | 19.61 | 9.22 | 9.19 |
| **Overloaded lines** | 1 | 1 | 0 | 0 |
| **Max line loading** | 123.3% | 100.1% | 100.0% | 100.0% |
| **Total cost ($/hr, billed slack)** | 862.04 | 817.45 | 806.46 | 806.46 |

Paper reported Line 15 ATC after re-dispatch = 21.11 MW.

## 3. Varying load (paper Sec. 5; PSO given 150 iterations, 10 seeds each)

| Load | Immune-KS feasible | Immune-KS cost | Immune-KS AC flows | Immune-KS ms | PSO feasible | PSO cost | PSO conv. iter | PSO AC flows | PSO ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.90x | 10/10 | 735.05 | 4 | 36.4 | 10/10 | 735.10 | 9.6 | 7551 | 11552 |
| 1.00x | 10/10 | 806.46 | 4 | 38.4 | 10/10 | 806.46 | 13.7 | 7551 | 11355 |
| 1.10x | 10/10 | 883.28 | 4 | 46.3 | 10/10 | 883.42 | 24.9 | 7551 | 12943 |
| 1.20x | 10/10 | 970.61 | 4 | 42.7 | 10/10 | 970.58 | 38.6 | 7551 | 13237 |

![head-to-head](paper_headtohead.png)
