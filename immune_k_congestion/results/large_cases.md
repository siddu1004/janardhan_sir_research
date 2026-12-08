# Large-Scale Evaluation: IEEE 118- and 300-Bus Systems (Task C)

Single BLAS thread, serial execution, 1 warm-up solve per method/case. Table-2 PSO settings: swarm=50, iters=25, w=0.5, c1=1.5, c2=2.0, lambda=20, corrected physics (slack billed, both-end limits).

## IEEE 118-bus

- **NR vs pandapower match (`trafo_model='pi'`):** max |dPf| = `4.11e-12 MW`, max |dPt| = `3.24e-12 MW`, max |dVm| = `2.46e-14 pu` (< 0.1 MW threshold verified).
- **Voltage band:** case default [0.94, 1.06] (base Vm=[0.9430, 1.0500]).
- **Reactive policy:** Q-limits enforced (`enforce_q_limits=True`).
- **Base dispatch:** cost = `$131,215.87/hr`, max branch flow = `450.00 MW`.

| Severity X | Limit (MW) | Congested Branches | Method | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean Time (s) | Median Time (s) | Note |
|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| 110% | 409.09 | 2 | Immune-KS | 10/10 | 130,152.57 ± 0.00 | 7.0 | 0.124 | 0.124 | shed max 0.00 MW |
| 110% | 409.09 | 2 | Corrected PSO | 10/10 | 135,386.74 ± 1270.01 | 1301 | 8.16 | 8.26 | feasible-only mean (10/10) |
| 110% | 409.09 | 2 | AC-OPF (fixed V) | n/a | n/a | - | n/a | n/a | baseline_acopf.py not present |
| 125% | 360.00 | 2 | Immune-KS | 10/10 | 130,198.49 ± 0.00 | 7.0 | 0.129 | 0.128 | shed max 0.00 MW |
| 125% | 360.00 | 2 | Corrected PSO | 10/10 | 134,587.23 ± 1540.17 | 1301 | 7.94 | 7.92 | feasible-only mean (10/10) |
| 125% | 360.00 | 2 | AC-OPF (fixed V) | n/a | n/a | - | n/a | n/a | baseline_acopf.py not present |

## IEEE 300-bus

- **NR vs pandapower match (`trafo_model='pi'`):** max |dPf| = `4.88e-08 MW`, max |dPt| = `4.88e-08 MW`, max |dVm| = `5.23e-11 pu` (< 0.1 MW threshold verified).
- **Voltage band:** widened equally from [0.94, 1.06] to [0.87, 1.09] (base Vm=[0.8890, 1.0735]).
- **Reactive policy:** Q-limits disabled (`enforce_q_limits=False`, matching `pandapower.runpp` convergence requirement on case300).
- **Base dispatch:** cost = `$725,491.04/hr`, max branch flow = `1292.00 MW`.

| Severity X | Limit (MW) | Congested Branches | Method | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean Time (s) | Median Time (s) | Note |
|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| 110% | 1174.55 | 2 | Immune-KS | 10/10 | 722,019.85 ± 0.00 | 8.0 | 0.491 | 0.488 | shed max 0.00 MW |
| 110% | 1174.55 | 2 | Corrected PSO | 0/10 | inf | 1301 | 113.24 | 114.06 | 0 feasible (evaluated best) |
| 110% | 1174.55 | 2 | AC-OPF (fixed V) | n/a | n/a | - | n/a | n/a | baseline_acopf.py not present |
| 125% | 1033.60 | 2 | Immune-KS | 10/10 | 722,128.78 ± 0.00 | 8.0 | 0.490 | 0.491 | shed max 0.00 MW |
| 125% | 1033.60 | 2 | Corrected PSO | 0/10 | inf | 1301 | 109.15 | 107.96 | 0 feasible (evaluated best) |
| 125% | 1033.60 | 2 | AC-OPF (fixed V) | n/a | n/a | - | n/a | n/a | baseline_acopf.py not present |

![large_cases](large_cases.png)
