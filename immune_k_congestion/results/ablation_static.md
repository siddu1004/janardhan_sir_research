# Static Component Ablation Study (Task A)

All runs: single BLAS thread (`OMP/OPENBLAS/MKL/NUMEXPR=1`), serial execution, 1 warm-up solve per `(case, variant)`.

## 1. Core Component Ablation Across Standard and Hard Cases

| Case | Variant | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean ms | Median ms | Shed (MW) |
|---|---|---|---:|---:|---:|---:|---:|
| 30-bus 1.00x | Full (all ON) | 30/30 | 806.46 ± 0.00 | 5.0 | 51.09 | 49.84 | 0.00 |
| 30-bus 1.00x | Without recall | 30/30 | 806.46 ± 0.00 | 5.0 | 57.17 | 51.79 | 0.00 |
| 30-bus 1.00x | Without fallback search | 30/30 | 806.46 ± 0.00 | 5.0 | 55.79 | 54.84 | 0.00 |
| 30-bus 1.00x | Without load shedding | 30/30 | 806.46 ± 0.00 | 5.0 | 56.96 | 52.94 | 0.00 |
| 30-bus 1.00x | Without QP refinement | 30/30 | 808.52 ± 1.46 | 88.0 | 180.80 | 178.61 | 0.00 |
| 57-bus 1.00x | Full (all ON) | 10/10 | 42,023.28 ± 0.00 | 13.0 | 162.75 | 162.59 | 0.00 |
| 57-bus 1.00x | Without recall | 10/10 | 42,023.28 ± 0.00 | 13.0 | 157.28 | 156.37 | 0.00 |
| 57-bus 1.00x | Without fallback search | 10/10 | 42,023.28 ± 0.00 | 13.0 | 160.92 | 159.50 | 0.00 |
| 57-bus 1.00x | Without load shedding | 10/10 | 42,023.28 ± 0.00 | 13.0 | 161.89 | 160.47 | 0.00 |
| 57-bus 1.00x | Without QP refinement | 10/10 | 42,700.81 ± 0.00 | 4.0 | 50.35 | 49.47 | 0.00 |
| 57-bus 1.05x | Full (all ON) | 10/10 | 46,569.66 ± 153.74 | 148.1 | 454.45 | 403.63 | 0.00 |
| 57-bus 1.05x | Without recall | 10/10 | 46,569.66 ± 153.74 | 148.1 | 389.36 | 381.86 | 0.00 |
| 57-bus 1.05x | Without fallback search | 0/10 | 44,968.17 ± 0.00 | 5.0 | 36.92 | 37.70 | 0.00 |
| 57-bus 1.05x | Without load shedding | 10/10 | 46,569.66 ± 153.74 | 148.1 | 378.62 | 363.36 | 0.00 |
| 57-bus 1.05x | Without QP refinement | 10/10 | 47,189.62 ± 0.00 | 4.0 | 31.43 | 30.85 | 0.00 |
| 30-bus valve-point | Full (all ON) | 10/10 | 835.05 ± 10.92 | 115.0 | 131.57 | 131.05 | 0.00 |
| 30-bus valve-point | Without recall | 10/10 | 835.05 ± 10.92 | 115.0 | 101.37 | 100.71 | 0.00 |
| 30-bus valve-point | Without fallback search | 10/10 | 882.34 ± 0.00 | 15.0 | 27.56 | 26.67 | 0.00 |
| 30-bus valve-point | Without load shedding | 10/10 | 835.05 ± 10.92 | 115.0 | 119.88 | 120.43 | 0.00 |
| 30-bus valve-point | Without QP refinement | 10/10 | 835.05 ± 10.92 | 115.0 | 122.31 | 119.63 | 0.00 |
| 30-bus POZ | Full (all ON) | 10/10 | 808.40 ± 0.92 | 101.0 | 119.08 | 115.79 | 0.00 |
| 30-bus POZ | Without recall | 10/10 | 808.40 ± 0.92 | 101.0 | 116.20 | 116.33 | 0.00 |
| 30-bus POZ | Without fallback search | 10/10 | 817.68 ± 0.00 | 12.0 | 37.77 | 37.45 | 0.00 |
| 30-bus POZ | Without load shedding | 10/10 | 808.40 ± 0.92 | 101.0 | 105.82 | 111.42 | 0.00 |
| 30-bus POZ | Without QP refinement | 10/10 | 808.40 ± 0.92 | 101.0 | 95.03 | 96.98 | 0.00 |
| 30-bus VP+POZ (S7) | Full (all ON) | 10/10 | 829.94 ± 5.13 | 115.0 | 109.72 | 115.82 | 0.00 |
| 30-bus VP+POZ (S7) | Without recall | 10/10 | 829.94 ± 5.13 | 115.0 | 105.98 | 105.59 | 0.00 |
| 30-bus VP+POZ (S7) | Without fallback search | 10/10 | 881.47 ± 0.00 | 15.0 | 30.47 | 31.55 | 0.00 |
| 30-bus VP+POZ (S7) | Without load shedding | 10/10 | 829.94 ± 5.13 | 115.0 | 97.91 | 98.38 | 0.00 |
| 30-bus VP+POZ (S7) | Without QP refinement | 10/10 | 829.94 ± 5.13 | 115.0 | 135.24 | 131.23 | 0.00 |
| 30-bus crisis (S6) | Full (all ON) | 10/10 | 1,029.10 ± 0.02 | 239.0 | 201.59 | 211.09 | 15.43 |
| 30-bus crisis (S6) | Without recall | 10/10 | 1,029.10 ± 0.02 | 239.0 | 234.54 | 232.60 | 15.43 |
| 30-bus crisis (S6) | Without fallback search | 0/10 | 1,095.85 ± 0.00 | 7.0 | 25.40 | 24.83 | 0.00 |
| 30-bus crisis (S6) | Without load shedding | 0/10 | 1,080.53 ± 5.57 | 237.0 | 198.51 | 198.47 | 0.00 |
| 30-bus crisis (S6) | Without QP refinement | 10/10 | 1,029.10 ± 0.02 | 239.0 | 235.66 | 236.44 | 15.43 |

## 2. Stress-Weighted Margins vs Equal-Headroom Uniform Margins

Each `heal()` call uses reflex mode (`escalate=False`). `Uniform (equal headroom)` sets every line's margin to the headroom-weighted mean of the stress-weighted margins (`sum(rate*m)/sum(rate)`), matching total network headroom tightening directly; `Uniform (full budget)` applies `max_margin` to all branches.

| Case | Budget | Margin Mode | Max / Mean (%) | Cost ($/hr) | Extra ($/hr) | Feasible | Over @ +5% (MW) | Flows | Mean / Med ms |
|---|---:|---|---|---:|---:|---|---:|---:|---:|
| IEEE 30-bus (30 MW) | 0% | No margin (pure cure) | 0.0 / 0.0 | 806.46 | +0.00 | True | 0.06 | 5 | 63.5 / 63.5 |
| IEEE 30-bus (30 MW) | 5% | Damage-based (stress-weighted) | 2.50 / 0.19 | 806.88 | +0.42 | True | 0.00 | 5 | 102.2 / 105.6 |
| IEEE 30-bus (30 MW) | 5% | Uniform (equal headroom) | 0.18 / 0.18 | 806.49 | +0.03 | True | 0.01 | 5 | 64.7 / 64.4 |
| IEEE 30-bus (30 MW) | 5% | Uniform (full budget) | 5.00 / 5.00 | 808.78 | +2.32 | True | 0.00 | 5 | 65.2 / 63.9 |
| IEEE 30-bus (30 MW) | 10% | Damage-based (stress-weighted) | 5.00 / 0.40 | 807.60 | +1.13 | True | 0.00 | 5 | 122.6 / 125.5 |
| IEEE 30-bus (30 MW) | 10% | Uniform (equal headroom) | 0.35 / 0.35 | 806.53 | +0.07 | True | 0.00 | 5 | 108.3 / 108.1 |
| IEEE 30-bus (30 MW) | 10% | Uniform (full budget) | 10.00 / 10.00 | 811.82 | +5.36 | True | 0.39 | 5 | 115.3 / 115.6 |
| IEEE 30-bus (30 MW) | 15% | Damage-based (stress-weighted) | 7.50 / 0.61 | 808.36 | +1.90 | True | 0.00 | 5 | 160.5 / 157.6 |
| IEEE 30-bus (30 MW) | 15% | Uniform (equal headroom) | 0.53 / 0.53 | 806.57 | +0.11 | True | 0.00 | 5 | 105.1 / 105.4 |
| IEEE 30-bus (30 MW) | 15% | Uniform (full budget) | 15.00 / 15.00 | 818.22 | +11.76 | True | 0.00 | 5 | 83.3 / 94.9 |
| IEEE 30-bus (30 MW) | 20% | Damage-based (stress-weighted) | 10.00 / 0.82 | 809.16 | +2.69 | True | 0.00 | 5 | 68.0 / 64.6 |
| IEEE 30-bus (30 MW) | 20% | Uniform (equal headroom) | 0.71 / 0.71 | 806.62 | +0.16 | True | 0.00 | 5 | 54.3 / 53.0 |
| IEEE 30-bus (30 MW) | 20% | Uniform (full budget) | 20.00 / 20.00 | 833.90 | +27.44 | True | 0.00 | 5 | 40.3 / 43.2 |
| IEEE 57-bus (140 MW) | 0% | No margin (pure cure) | 0.0 / 0.0 | 42,023.28 | +0.00 | True | 0.00 | 13 | 118.0 / 118.0 |
| IEEE 57-bus (140 MW) | 5% | Damage-based (stress-weighted) | 3.72 / 0.07 | 42,072.98 | +49.70 | True | 0.00 | 13 | 111.5 / 115.0 |
| IEEE 57-bus (140 MW) | 5% | Uniform (equal headroom) | 0.07 / 0.07 | 42,024.16 | +0.88 | True | 0.00 | 13 | 105.1 / 102.7 |
| IEEE 57-bus (140 MW) | 5% | Uniform (full budget) | 5.00 / 5.00 | 42,092.74 | +69.46 | True | 0.00 | 13 | 114.2 / 110.5 |
| IEEE 57-bus (140 MW) | 10% | Damage-based (stress-weighted) | 7.43 / 0.14 | 42,134.50 | +111.23 | True | 0.00 | 13 | 103.8 / 102.2 |
| IEEE 57-bus (140 MW) | 10% | Uniform (equal headroom) | 0.14 / 0.14 | 42,025.04 | +1.77 | True | 0.00 | 13 | 157.2 / 104.7 |
| IEEE 57-bus (140 MW) | 10% | Uniform (full budget) | 10.00 / 10.00 | 42,184.80 | +161.53 | True | 0.00 | 13 | 353.2 / 354.9 |

## 3. Cold Single-Shot vs Warm Sequential Recall (IEEE 30-bus)

Note: On cold single-shot solves with an empty vault, `Without recall` matches `Full` identically (0 memory hits). Across sequential operating points sharing a memory vault, `cos >= 0.995` recall hits on repeated/similar load vectors (`1.00x -> 1.02x -> 1.05x -> 1.002x`).

| Mode | Step (Load) | Cost ($/hr) | Feasible | Memory Hit | Cosine | AC Flows | Time (ms) |
|---|---|---:|---|---|---:|---:|---:|
| Recall ON (shared vault) | S1_1.00 (1.000x) | 806.46 | True | False | 0.0000 | 5 | 49.30 |
| Recall ON (shared vault) | S2_1.02 (1.020x) | 821.34 | True | True | 1.0000 | 5 | 32.27 |
| Recall ON (shared vault) | S3_1.05 (1.050x) | 844.14 | True | True | 1.0000 | 5 | 36.73 |
| Recall ON (shared vault) | S4_1.002 (1.002x) | 807.94 | True | True | 1.0000 | 4 | 26.02 |
| Without recall | S1_1.00 (1.000x) | 806.46 | True | False | 0.0000 | 5 | 44.40 |
| Without recall | S2_1.02 (1.020x) | 821.34 | True | False | 0.0000 | 5 | 51.58 |
| Without recall | S3_1.05 (1.050x) | 844.14 | True | False | 0.0000 | 5 | 49.00 |
| Without recall | S4_1.002 (1.002x) | 807.94 | True | False | 0.0000 | 5 | 51.86 |

## 4. Clean Single-Threaded Serial Timing Hygiene Check (Cases 1 & 2)

Warmed (`1` throwaway solve), single BLAS thread (`OMP/OPENBLAS/MKL/NUMEXPR=1`), serial execution.

| Case | Method | Seeds | Feasible | Cost ($/hr) | Flows | Mean ms | Median ms |
|---|---|---:|---|---:|---:|---:|---:|
| 30-bus 1.00x | Immune-KS | 30 | 30/30 | 806.46 | 5.0 | 45.76 | 46.52 |
| 30-bus 1.00x | Corrected PSO (serial) | 30 | 30/30 | 806.46 | 1301 | 2564.1 | 2566.4 |
| 30-bus 1.00x | AC-OPF (fixed V) | 1 | True | 806.46 | - | 616.6 | 616.6 |
| 30-bus 1.00x | AC-OPF (free V) | 1 | True | 804.91 | - | 845.3 | 845.3 |
| 57-bus 1.00x | Immune-KS | 10 | 10/10 | 42,023.28 | 13.0 | 180.92 | 181.29 |
| 57-bus 1.00x | Corrected PSO (serial) | 10 | 10/10 | 42,029.87 | 1301 | 6364.8 | 5550.0 |
| 57-bus 1.00x | AC-OPF (fixed V) | 1 | True | 42,022.65 | - | 772.8 | 772.8 |
| 57-bus 1.00x | AC-OPF (free V) | 1 | True | 41,907.52 | - | 368.8 | 368.8 |

![ablation_static](ablation_static.png)
