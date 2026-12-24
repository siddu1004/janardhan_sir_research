# HLM-A paired comparisons (overload MWh per 7 days; Wilcoxon signed-rank, Holm over the 6 comparisons per case)


## case30 (n = 30); HLM-A 29.43 MWh, 136.6 presentations/day

| HLM-A vs | Mean diff | Better/worse | p | Holm p |
|---|---:|---:|---:|---:|
| full (HLM + memory) | -0.333 | 18/12 | 0.084 | 0.084 |
| HLM early | -0.390 | 24/6 | 0.00046 | 0.0014 |
| Heart early | -0.400 | 24/6 | 0.00055 | 0.0014 |
| Kalman early (no alarm) | -1.763 | 29/1 | 3.7e-09 | 1.9e-08 |
| Kalman point, every step | -1.343 | 28/2 | 1e-07 | 4.1e-07 |
| Reactive Immune-KS | -1.345 | 30/0 | 1.9e-09 | 1.1e-08 |

## case57 (n = 30); HLM-A 454.32 MWh, 136.3 presentations/day

| HLM-A vs | Mean diff | Better/worse | p | Holm p |
|---|---:|---:|---:|---:|
| full (HLM + memory) | -2.684 | 17/13 | 0.11 | 0.33 |
| HLM early | -2.849 | 17/13 | 0.11 | 0.33 |
| Heart early | -3.636 | 17/13 | 0.11 | 0.33 |
| Kalman early (no alarm) | -10.101 | 24/6 | 0.0047 | 0.019 |
| Kalman point, every step | -36.801 | 28/2 | 9.3e-09 | 4.7e-08 |
| Reactive Immune-KS | -40.314 | 29/1 | 3.7e-09 | 2.2e-08 |

## case118 (n = 30); HLM-A 56.18 MWh, 156.9 presentations/day

| HLM-A vs | Mean diff | Better/worse | p | Holm p |
|---|---:|---:|---:|---:|
| full (HLM + memory) | -24.902 | 27/3 | 1.3e-07 | 5.2e-07 |
| HLM early | -26.112 | 28/2 | 9.3e-09 | 4.7e-08 |
| Heart early | -25.099 | 26/4 | 2.6e-07 | 7.7e-07 |
| Kalman early (no alarm) | 2.649 | 11/19 | 0.21 | 0.21 |
| Kalman point, every step | -34.955 | 26/4 | 3.1e-07 | 7.7e-07 |
| Reactive Immune-KS | -60.216 | 29/1 | 3.7e-09 | 2.2e-08 |

# Real load, seeds 500-509 (same tests)

## case30 real (n = 10); HLM-A 188.78 MWh

| HLM-A vs | Mean diff | Better/worse | p | Holm p |
|---|---:|---:|---:|---:|
| full (HLM + memory) | -0.173 | 5/5 | 0.77 | 0.77 |
| Heart early | -0.259 | 6/4 | 0.38 | 0.75 |
| Kalman early (no alarm) | -3.471 | 10/0 | 0.002 | 0.0098 |
| Kalman point, every step | -2.944 | 9/1 | 0.0039 | 0.012 |
| Reactive Immune-KS | -3.965 | 10/0 | 0.002 | 0.0098 |

## case57 real (n = 10); HLM-A 1149.43 MWh

| HLM-A vs | Mean diff | Better/worse | p | Holm p |
|---|---:|---:|---:|---:|
| full (HLM + memory) | 0.107 | 4/6 | 0.62 | 1 |
| Heart early | -0.733 | 5/5 | 0.62 | 1 |
| Kalman early (no alarm) | -17.511 | 10/0 | 0.002 | 0.0098 |
| Kalman point, every step | -17.053 | 10/0 | 0.002 | 0.0098 |
| Reactive Immune-KS | -12.265 | 10/0 | 0.002 | 0.0098 |

## case118 real (n = 10); HLM-A 22.05 MWh

| HLM-A vs | Mean diff | Better/worse | p | Holm p |
|---|---:|---:|---:|---:|
| full (HLM + memory) | 0.080 | 6/4 | 1 | 1 |
| Heart early | -0.908 | 6/4 | 0.7 | 1 |
| Kalman early (no alarm) | -2.678 | 7/3 | 0.16 | 0.48 |
| Kalman point, every step | -15.907 | 9/1 | 0.0059 | 0.023 |
| Reactive Immune-KS | -22.786 | 9/1 | 0.0039 | 0.02 |
