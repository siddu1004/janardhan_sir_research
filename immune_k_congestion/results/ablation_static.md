# Static Component Ablation Study (Task A)

All runs: single BLAS thread (`OMP/OPENBLAS/MKL/NUMEXPR=1`), serial execution, 1 warm-up solve per `(case, variant)`.

## 1. Core Component Ablation Across Standard and Hard Cases

| Case | Variant | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean ms | Median ms | Shed (MW) |
|---|---|---|---:|---:|---:|---:|---:|
| 30-bus 1.00x | Full (all ON) | 30/30 | 806.46 ± 0.00 | 4.0 | 17.51 | 15.53 | 0.00 |
| 30-bus 1.00x | Without recall | 30/30 | 806.46 ± 0.00 | 4.0 | 19.99 | 18.70 | 0.00 |
| 30-bus 1.00x | Without fallback search | 30/30 | 806.46 ± 0.00 | 4.0 | 19.45 | 19.10 | 0.00 |
| 30-bus 1.00x | Without load shedding | 30/30 | 806.46 ± 0.00 | 4.0 | 17.66 | 15.72 | 0.00 |
| 30-bus 1.00x | Without QP refinement | 30/30 | 808.52 ± 1.46 | 87.0 | 54.88 | 56.50 | 0.00 |
| 57-bus 1.00x | Full (all ON) | 10/10 | 42,015.73 ± 0.00 | 5.0 | 28.62 | 27.46 | 0.00 |
| 57-bus 1.00x | Without recall | 10/10 | 42,015.73 ± 0.00 | 5.0 | 33.53 | 27.79 | 0.00 |
| 57-bus 1.00x | Without fallback search | 10/10 | 42,015.73 ± 0.00 | 5.0 | 30.85 | 29.48 | 0.00 |
| 57-bus 1.00x | Without load shedding | 10/10 | 42,015.73 ± 0.00 | 5.0 | 26.10 | 24.86 | 0.00 |
| 57-bus 1.00x | Without QP refinement | 10/10 | 42,700.81 ± 0.00 | 3.0 | 21.27 | 19.99 | 0.00 |
| 57-bus 1.05x | Full (all ON) | 10/10 | 45,844.07 ± 307.89 | 115.0 | 153.94 | 151.08 | 0.00 |
| 57-bus 1.05x | Without recall | 10/10 | 45,844.07 ± 307.89 | 115.0 | 126.53 | 113.69 | 0.00 |
| 57-bus 1.05x | Without fallback search | 0/10 | 44,968.17 ± 0.00 | 5.0 | 23.17 | 20.99 | 0.00 |
| 57-bus 1.05x | Without load shedding | 10/10 | 45,844.07 ± 307.89 | 115.0 | 124.83 | 118.58 | 0.00 |
| 57-bus 1.05x | Without QP refinement | 10/10 | 47,189.62 ± 0.00 | 3.0 | 22.25 | 22.36 | 0.00 |
| 30-bus valve-point | Full (all ON) | 10/10 | 835.05 ± 10.92 | 114.0 | 91.47 | 87.04 | 0.00 |
| 30-bus valve-point | Without recall | 10/10 | 835.05 ± 10.92 | 114.0 | 96.92 | 93.98 | 0.00 |
| 30-bus valve-point | Without fallback search | 10/10 | 882.34 ± 0.00 | 14.0 | 31.74 | 28.59 | 0.00 |
| 30-bus valve-point | Without load shedding | 10/10 | 835.05 ± 10.92 | 114.0 | 76.71 | 78.83 | 0.00 |
| 30-bus valve-point | Without QP refinement | 10/10 | 835.05 ± 10.92 | 114.0 | 68.03 | 63.53 | 0.00 |
| 30-bus POZ | Full (all ON) | 10/10 | 808.40 ± 0.92 | 100.0 | 73.37 | 74.94 | 0.00 |
| 30-bus POZ | Without recall | 10/10 | 808.40 ± 0.92 | 100.0 | 81.05 | 77.67 | 0.00 |
| 30-bus POZ | Without fallback search | 10/10 | 817.68 ± 0.00 | 11.0 | 23.65 | 23.58 | 0.00 |
| 30-bus POZ | Without load shedding | 10/10 | 808.40 ± 0.92 | 100.0 | 65.49 | 64.56 | 0.00 |
| 30-bus POZ | Without QP refinement | 10/10 | 808.40 ± 0.92 | 100.0 | 63.81 | 58.13 | 0.00 |
| 30-bus VP+POZ (S7) | Full (all ON) | 10/10 | 829.94 ± 5.13 | 114.0 | 66.13 | 66.83 | 0.00 |
| 30-bus VP+POZ (S7) | Without recall | 10/10 | 829.94 ± 5.13 | 114.0 | 66.14 | 60.81 | 0.00 |
| 30-bus VP+POZ (S7) | Without fallback search | 10/10 | 881.47 ± 0.00 | 14.0 | 18.73 | 15.48 | 0.00 |
| 30-bus VP+POZ (S7) | Without load shedding | 10/10 | 829.94 ± 5.13 | 114.0 | 62.75 | 57.81 | 0.00 |
| 30-bus VP+POZ (S7) | Without QP refinement | 10/10 | 829.94 ± 5.13 | 114.0 | 69.64 | 72.37 | 0.00 |
| 30-bus crisis (S6) | Full (all ON) | 10/10 | 1,029.10 ± 0.02 | 239.0 | 147.82 | 133.60 | 15.43 |
| 30-bus crisis (S6) | Without recall | 10/10 | 1,029.10 ± 0.02 | 239.0 | 137.74 | 144.11 | 15.43 |
| 30-bus crisis (S6) | Without fallback search | 0/10 | 1,095.85 ± 0.00 | 7.0 | 16.39 | 16.25 | 0.00 |
| 30-bus crisis (S6) | Without load shedding | 0/10 | 1,080.53 ± 5.57 | 237.0 | 147.80 | 151.33 | 0.00 |
| 30-bus crisis (S6) | Without QP refinement | 10/10 | 1,029.10 ± 0.02 | 239.0 | 145.45 | 150.02 | 15.43 |

## 2. Stress-Weighted Margins vs Equal-Headroom Uniform Margins

Each `heal()` call uses reflex mode (`escalate=False`). `Uniform (equal headroom)` sets every line's margin to the headroom-weighted mean of the stress-weighted margins (`sum(rate*m)/sum(rate)`), matching total network headroom tightening directly; `Uniform (full budget)` applies `max_margin` to all branches.

| Case | Budget | Margin Mode | Max / Mean (%) | Cost ($/hr) | Extra ($/hr) | Feasible | Over @ +5% (MW) | Flows | Mean / Med ms |
|---|---:|---|---|---:|---:|---|---:|---:|---:|
| IEEE 30-bus (30 MW) | 0% | No margin (pure cure) | 0.0 / 0.0 | 806.46 | +0.00 | True | 0.06 | 4 | 62.2 / 62.2 |
| IEEE 30-bus (30 MW) | 5% | Damage-based (stress-weighted) | 2.50 / 0.19 | 806.88 | +0.42 | True | 0.00 | 4 | 48.9 / 50.9 |
| IEEE 30-bus (30 MW) | 5% | Uniform (equal headroom) | 0.18 / 0.18 | 806.49 | +0.03 | True | 0.01 | 4 | 42.2 / 37.0 |
| IEEE 30-bus (30 MW) | 5% | Uniform (full budget) | 5.00 / 5.00 | 808.78 | +2.32 | True | 0.00 | 4 | 47.6 / 50.5 |
| IEEE 30-bus (30 MW) | 10% | Damage-based (stress-weighted) | 5.00 / 0.40 | 807.60 | +1.13 | True | 0.00 | 4 | 69.3 / 68.3 |
| IEEE 30-bus (30 MW) | 10% | Uniform (equal headroom) | 0.35 / 0.35 | 806.53 | +0.07 | True | 0.00 | 4 | 43.7 / 41.4 |
| IEEE 30-bus (30 MW) | 10% | Uniform (full budget) | 10.00 / 10.00 | 811.82 | +5.36 | True | 0.39 | 4 | 42.2 / 37.3 |
| IEEE 30-bus (30 MW) | 15% | Damage-based (stress-weighted) | 7.50 / 0.61 | 808.36 | +1.90 | True | 0.00 | 4 | 62.6 / 59.3 |
| IEEE 30-bus (30 MW) | 15% | Uniform (equal headroom) | 0.53 / 0.53 | 806.57 | +0.11 | True | 0.00 | 4 | 36.5 / 36.6 |
| IEEE 30-bus (30 MW) | 15% | Uniform (full budget) | 15.00 / 15.00 | 818.22 | +11.76 | True | 0.00 | 4 | 35.9 / 34.3 |
| IEEE 30-bus (30 MW) | 20% | Damage-based (stress-weighted) | 10.00 / 0.82 | 809.16 | +2.69 | True | 0.00 | 4 | 76.7 / 79.9 |
| IEEE 30-bus (30 MW) | 20% | Uniform (equal headroom) | 0.71 / 0.71 | 806.62 | +0.16 | True | 0.00 | 4 | 48.0 / 49.9 |
| IEEE 30-bus (30 MW) | 20% | Uniform (full budget) | 20.00 / 20.00 | 833.90 | +27.44 | True | 0.00 | 4 | 42.1 / 37.9 |
| IEEE 57-bus (140 MW) | 0% | No margin (pure cure) | 0.0 / 0.0 | 42,020.68 | +0.00 | False | 0.00 | 5 | 74.6 / 74.6 |
| IEEE 57-bus (140 MW) | 5% | Damage-based (stress-weighted) | 3.73 / 0.07 | 42,069.76 | +49.08 | True | 0.00 | 5 | 70.9 / 69.2 |
| IEEE 57-bus (140 MW) | 5% | Uniform (equal headroom) | 0.07 / 0.07 | 42,021.56 | +0.87 | False | 0.00 | 5 | 60.2 / 61.7 |
| IEEE 57-bus (140 MW) | 5% | Uniform (full budget) | 5.00 / 5.00 | 42,089.00 | +68.32 | True | 0.00 | 5 | 46.0 / 50.6 |
| IEEE 57-bus (140 MW) | 10% | Damage-based (stress-weighted) | 7.47 / 0.14 | 42,130.90 | +110.21 | True | 0.00 | 5 | 67.1 / 62.5 |
| IEEE 57-bus (140 MW) | 10% | Uniform (equal headroom) | 0.14 / 0.14 | 42,022.43 | +1.75 | False | 0.00 | 5 | 66.0 / 65.9 |
| IEEE 57-bus (140 MW) | 10% | Uniform (full budget) | 10.00 / 10.00 | 42,180.36 | +159.68 | True | 0.00 | 5 | 74.4 / 64.6 |

## 3. Cold Single-Shot vs Warm Sequential Recall (IEEE 30-bus)

Note: On cold single-shot solves with an empty vault, `Without recall` matches `Full` identically (0 memory hits). Across sequential operating points sharing a memory vault, `cos >= 0.995` recall hits on repeated/similar load vectors (`1.00x -> 1.02x -> 1.05x -> 1.002x`).

| Mode | Step (Load) | Cost ($/hr) | Feasible | Memory Hit | Cosine | AC Flows | Time (ms) |
|---|---|---:|---|---|---:|---:|---:|
| Recall ON (shared vault) | S1_1.00 (1.000x) | 806.46 | True | False | 0.0000 | 4 | 21.21 |
| Recall ON (shared vault) | S2_1.02 (1.020x) | 821.34 | True | True | 1.0000 | 4 | 10.00 |
| Recall ON (shared vault) | S3_1.05 (1.050x) | 844.14 | True | True | 1.0000 | 4 | 11.45 |
| Recall ON (shared vault) | S4_1.002 (1.002x) | 807.94 | True | True | 1.0000 | 3 | 6.66 |
| Without recall | S1_1.00 (1.000x) | 806.46 | True | False | 0.0000 | 4 | 28.91 |
| Without recall | S2_1.02 (1.020x) | 821.34 | True | False | 0.0000 | 4 | 23.12 |
| Without recall | S3_1.05 (1.050x) | 844.14 | True | False | 0.0000 | 4 | 20.31 |
| Without recall | S4_1.002 (1.002x) | 807.94 | True | False | 0.0000 | 4 | 12.84 |

## 4. Clean Single-Threaded Serial Timing Hygiene Check (Cases 1 & 2)

Warmed (`1` throwaway solve), single BLAS thread (`OMP/OPENBLAS/MKL/NUMEXPR=1`), serial execution.

| Case | Method | Seeds | Feasible | Cost ($/hr) | Flows | Mean ms | Median ms |
|---|---|---:|---|---:|---:|---:|---:|
| 30-bus 1.00x | Immune-KS | 30 | 30/30 | 806.46 | 4.0 | 15.14 | 12.92 |
| 30-bus 1.00x | Corrected PSO (serial) | 30 | 30/30 | 806.46 | 1301 | 539.9 | 519.9 |
| 30-bus 1.00x | AC-OPF (fixed V) | 1 | n/a | n/a | - | n/a | n/a |
| 30-bus 1.00x | AC-OPF (free V) | 1 | n/a | n/a | - | n/a | n/a |
| 57-bus 1.00x | Immune-KS | 10 | 10/10 | 42,015.73 | 5.0 | 16.08 | 15.42 |
| 57-bus 1.00x | Corrected PSO (serial) | 10 | 10/10 | 42,029.87 | 1301 | 2421.3 | 2210.2 |
| 57-bus 1.00x | AC-OPF (fixed V) | 1 | n/a | n/a | - | n/a | n/a |
| 57-bus 1.00x | AC-OPF (free V) | 1 | n/a | n/a | - | n/a | n/a |

![ablation_static](ablation_static.png)
