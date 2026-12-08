# Clean Single-Process Serial Timing Table

Measured sequentially in one otherwise idle process (`OMP/OPENBLAS/MKL/NUMEXPR=1`, no workers, 1 warm-up per method/case). Absolute latencies and speedup ratios in the manuscript quote only this table.

| Suite | Method | Samples | Feasible | Cost ($/hr) | Mean (ms) | Median (ms) |
|---|---|---:|---|---:|---:|---:|
| 30-bus 1.00x (static) | Immune-KS | 30 | 30/30 | 806.46 | 15.00 | 13.87 |
| 30-bus 1.00x (static) | Corrected PSO (serial) | 30 | 30/30 | 806.46 | 836.44 | 861.84 |
| 30-bus 1.00x (static) | AC-OPF (fixed V) | 5 | True | 806.46 | 200.23 | 188.38 |
| 30-bus 1.00x (static) | AC-OPF (free V) | 5 | True | 804.91 | 236.98 | 225.38 |
| 57-bus 1.00x (static) | Immune-KS | 10 | 10/10 | 42,023.28 | 59.51 | 57.60 |
| 57-bus 1.00x (static) | Corrected PSO (serial) | 10 | 10/10 | 42,029.87 | 4469.69 | 4282.98 |
| 57-bus 1.00x (static) | AC-OPF (fixed V) | 5 | True | 42,022.65 | 734.09 | 719.31 |
| 57-bus 1.00x (static) | AC-OPF (free V) | 5 | True | 41,907.52 | 212.62 | 222.82 |
| 30-bus dynamic (per step, 5 seeds) | Full method | 70 | all | - | 46.56 | 30.67 |
| 30-bus dynamic (per step, 5 seeds) | Without recall | 70 | all | - | 58.12 | 33.28 |
| 30-bus dynamic (per step, 5 seeds) | With hold (calm-period hold) | 70 | all | - | 35.33 | 29.55 |
| 30-bus dynamic (per step, 5 seeds) | Immune-KS (reactive) | 70 | all | - | 15.14 | 13.93 |
| 30-bus dynamic (per step, 5 seeds) | Corrected PSO, reactive | 70 | all | - | 616.58 | 598.45 |
| 30-bus dynamic (per step, 5 seeds) | Corrected PSO + forecast envelope | 70 | all | - | 766.00 | 621.01 |
| 30-bus dynamic (per step, 5 seeds) | Corrected PSO + envelope + uniform margin | 70 | all | - | 622.52 | 609.92 |

## Speedup Ratios (Clean Serial)

- Static 30-bus 1.00x: Corrected PSO / Immune-KS = `62.1x` median (`55.8x` mean).
- Static 57-bus 1.00x: Corrected PSO / Immune-KS = `74.4x` median (`75.1x` mean).
- Static 30-bus 1.00x: AC-OPF (fixed V) / Immune-KS = `13.6x` median.
- Static 57-bus 1.00x: AC-OPF (fixed V) / Immune-KS = `12.5x` median.
- Dynamic 30-bus (per step): Corrected PSO+env+unif / Full method = `19.9x` median (`13.4x` mean).
- Dynamic 30-bus (per step): Corrected PSO+env / Full method = `20.2x` median (`16.5x` mean).
