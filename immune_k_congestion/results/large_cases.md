# Large-Scale Evaluation: IEEE 118- and 300-Bus Systems (Task C)

Single BLAS thread, serial execution, 1 warm-up solve per method/case. Table-2 PSO settings: swarm=50, iters=25, w=0.5, c1=1.5, c2=2.0, lambda=20, corrected physics (slack billed, both-end limits).

## IEEE 118-bus

- **NR vs pandapower match (`trafo_model='pi'`):** max |dPf| = `4.11e-12 MW`, max |dPt| = `3.24e-12 MW`, max |dVm| = `2.46e-14 pu` (< 0.1 MW threshold verified).
- **Voltage band:** case default [0.94, 1.06] (base Vm=[0.9430, 1.0500]).
- **Reactive policy:** Q-limits enforced (`enforce_q_limits=True`).
- **Base dispatch:** cost = `$131,215.87/hr`, max branch flow = `450.00 MW`.

| Case | Severity X | Limit (MW) | Congested Branches | Method | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean Time (s) | Median Time (s) | Note |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| IEEE 118-bus | 110% | 409.09 | 2 | Immune-KS | 10/10 | 130,175.94 ± 0.00 | 8.0 | 0.165 | 0.169 | shed max 0.00 MW |
| IEEE 118-bus | 110% | 409.09 | 2 | Corrected PSO | 10/10 | 135,386.74 ± 1270.01 | 1301 | 11.93 | 12.06 | feasible-only mean (10/10) |
| IEEE 118-bus | 110% | 409.09 | 2 | AC-OPF (fixed V) | True | 130,141.21 ± 0.00 | - | 1.215 | 1.215 | MATPOWER PIPS (pandapower 3.5.4) converged |
| IEEE 118-bus | 125% | 360.00 | 2 | Immune-KS | 10/10 | 130,222.73 ± 0.00 | 8.0 | 0.198 | 0.178 | shed max 0.00 MW |
| IEEE 118-bus | 125% | 360.00 | 2 | Corrected PSO | 10/10 | 134,587.23 ± 1540.17 | 1301 | 11.87 | 11.98 | feasible-only mean (10/10) |
| IEEE 118-bus | 125% | 360.00 | 2 | AC-OPF (fixed V) | True | 130,183.39 ± 0.00 | - | 0.720 | 0.720 | MATPOWER PIPS (pandapower 3.5.4) converged |

## IEEE 300-bus (Q-limits OFF)

- **NR vs pandapower match (`trafo_model='pi'`):** max |dPf| = `4.88e-08 MW`, max |dPt| = `4.88e-08 MW`, max |dVm| = `5.23e-11 pu` (< 0.1 MW threshold verified).
- **Voltage band:** widened equally from [0.94, 1.06] to [0.87, 1.09] (base Vm=[0.8890, 1.0735]).
- **Reactive policy:** Q-limits disabled (`enforce_q_limits=False`, matching `pandapower.runpp` on case300; AC-OPF widens Qmin=-1e6, Qmax=1e6 Mvar for like-for-like comparison).
- **Base dispatch:** cost = `$725,491.04/hr`, max branch flow = `1292.00 MW`.

| Case | Severity X | Limit (MW) | Congested Branches | Method | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean Time (s) | Median Time (s) | Note |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| IEEE 300-bus (Q-limits OFF) | 110% | 1174.55 | 2 | Immune-KS | 10/10 | 722,019.85 ± 0.00 | 9.0 | 0.681 | 0.681 | Q-limits off; shed max 0.00 MW |
| IEEE 300-bus (Q-limits OFF) | 110% | 1174.55 | 2 | Corrected PSO | 0/10 | inf | 1301 | 273.95 | 304.32 | Q-limits off; 0 feasible (evaluated best) |
| IEEE 300-bus (Q-limits OFF) | 110% | 1174.55 | 2 | AC-OPF (fixed V) | True | 720,776.86 ± 0.00 | - | 0.855 | 0.855 | Q-limits off (widened); MATPOWER PIPS (pandapower 3.5.4) converged |
| IEEE 300-bus (Q-limits OFF) | 125% | 1033.60 | 2 | Immune-KS | 10/10 | 722,128.78 ± 0.00 | 9.0 | 0.523 | 0.516 | Q-limits off; shed max 0.00 MW |
| IEEE 300-bus (Q-limits OFF) | 125% | 1033.60 | 2 | Corrected PSO | 0/10 | inf | 1301 | 206.17 | 218.63 | Q-limits off; 0 feasible (evaluated best) |
| IEEE 300-bus (Q-limits OFF) | 125% | 1033.60 | 2 | AC-OPF (fixed V) | True | 721,214.84 ± 0.00 | - | 0.611 | 0.611 | Q-limits off (widened); MATPOWER PIPS (pandapower 3.5.4) converged |

![large_cases](large_cases.png)
