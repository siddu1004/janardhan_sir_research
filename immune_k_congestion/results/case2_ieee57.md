# Case 2 — IEEE 57-bus multi-line congestion: Immune-KS vs paper PSO

PyPower `case57` with its own costs, uniform 140 MW limit, NR load flow, slack billed, voltage band 0.93-1.07 pu for all methods (standard case57 already sits at 0.936 pu on bus 31). Paper PSO uses Table-2 settings (swarm 50, 25 iters, w=0.5, c1=1.5, c2=2, lambda=20).

Before re-dispatch: cost $51,348.21/hr, congested lines: 8-9 (127%), 1-15 (106%)

## Static case (10 seeds)

| Method | Feasible | Mean cost ($/hr) | Std | AC load flows | Time (ms) | Note |
|---|---:|---:|---:|---:|---:|---|
| Paper PSO - as published (claimed objective) | n/a | 18,251.85 | 285.30 | 1301 | 4,624.3 | unbilled slack, sending-end only |
| Paper PSO - as published (true AC check) | 0/10 | 86,048.60 | 2286.34 | 1301 | 4,624.3 | max loading 201% (mean) |
| Paper PSO - corrected physics | 10/10 | 42,029.87 | 16.58 | 1301 | 5,664.2 | Table-2 settings |
| Immune-KS (ours) | 10/10 | 42,023.28 | 0.00 | 13 | 98.8 | load shed 0.00 MW max |

## Varying load (3 seeds per level; 1.00x uses the static runs)

| Load | Immune-KS feasible | Immune-KS cost | Immune-KS AC flows | Immune-KS ms | PSO feasible | PSO cost | PSO AC flows | PSO ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.95x | 3/3 | 39,260.45 | 13 | 82 | 3/3 | 39,302.44 | 1301 | 4,106 |
| 1.00x | 10/10 | 42,023.28 | 13 | 99 | 10/10 | 42,029.87 | 1301 | 5,664 |
| 1.05x | 3/3 | 46,456.56 | 142 | 436 | 1/3 | 47,182.83 | 1301 | 4,634 |

PSO seeds ran in parallel processes (wall-clock per run may be inflated by contention); Immune-KS ran serially.

![case2](case2_ieee57.png)
