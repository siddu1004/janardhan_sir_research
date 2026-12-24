# HeartWeb Part 1 — the heart: 1-hour congestion warning (IEEE 30-bus, synthetic load rhythms)

Score = max line loading 1 h ahead, from a power flow at the method's forecast load raised by k standard deviations of its own past 1-h errors. Thresholds (and in Run 2 also k) are chosen on calibration seeds 100-104 at <= 1 h of false alarm per day. Episode = >= 30 min of congestion after >= 2 h without any; warned = alarm 1 to 1.5 h before onset. 23 scored days per body. Paired two-sided Wilcoxon over seeds on the share of episodes warned.

## Run 1 (pre-declared): k = 1 for every method, test seeds 10-29

This was the protocol fixed before any test result was seen.

| Method | k | Threshold | Episodes warned 1 h ahead | Share | False-alarm h / day | Median lead (h) | 1-h area load error, RMSE % (res / ind / com) | Heart better / worse (seeds) | p |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Heart (rhythm + drift) | 1 | 1.0200 | 86/270 | 31.9% | 0.84 | 1.25 | 1.66 / 1.13 / 1.82 | - | - |
| Heart, no drift | 1 | 1.0300 | 86/270 | 31.9% | 1.03 | 1.50 | 4.60 / 3.51 / 4.48 | 6 / 9 | 0.82 |
| Seasonal naive | 1 | 1.0150 | 121/270 | 44.8% | 0.96 | 1.50 | 4.43 / 2.96 / 4.47 | 3 / 14 | 0.0138 |
| Kalman (Paper 1) | 1 | 1.0850 | 90/270 | 33.3% | 0.95 | 1.25 | 5.59 / 8.49 / 18.85 | 9 / 7 | 0.816 |
| Persistence (loading now) | 1 | 1.0575 | 102/270 | 37.8% | 1.05 | 1.50 | 9.31 / 7.50 / 16.11 | 7 / 12 | 0.398 |

Per-seed share warned:

| Method | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Heart (rhythm + drift) | 0.50 | 0.23 | 0.14 | 0.50 | 0.31 | 0.29 | 0.14 | 0.07 | 0.48 | 0.22 | 0.40 | 0.35 | 0.46 | 0.43 | 0.30 | 0.39 | 0.27 | 0.50 | 0.14 | 0.18 |
| Heart, no drift | 0.62 | 0.15 | 0.14 | 0.33 | 0.44 | 0.29 | 0.07 | 0.13 | 0.52 | 0.33 | 0.10 | 0.41 | 0.46 | 0.43 | 0.30 | 0.50 | 0.45 | 0.12 | 0.07 | 0.27 |
| Seasonal naive | 0.38 | 0.15 | 0.43 | 0.61 | 0.62 | 0.50 | 0.36 | 0.53 | 0.57 | 0.44 | 0.10 | 0.59 | 0.46 | 0.50 | 0.30 | 0.39 | 0.36 | 0.62 | 0.21 | 0.55 |
| Kalman (Paper 1) | 0.25 | 0.23 | 0.14 | 0.39 | 0.62 | 0.50 | 0.36 | 0.47 | 0.30 | 0.22 | 0.30 | 0.18 | 0.31 | 0.43 | 0.40 | 0.28 | 0.36 | 0.38 | 0.36 | 0.09 |
| Persistence (loading now) | 0.50 | 0.62 | 0.50 | 0.39 | 0.38 | 0.36 | 0.57 | 0.27 | 0.35 | 0.11 | 0.20 | 0.53 | 0.31 | 0.14 | 0.50 | 0.50 | 0.36 | 0.38 | 0.21 | 0.27 |

![Run 1 (pre-declared): k = 1 for every method, test seeds 10-29](heart_part1_run1.png)

## Run 2 (after Run 1): k chosen per method on calibration seeds, fresh test seeds 30-49

Run 1 showed that the +1 sigma band hurts the heart (its error sigma is small except around events, so the band mostly adds noise). Each method now picks its own k from [0.0, 1.0, 2.0, 3.0] and its threshold on the calibration seeds only; the result is measured on seeds never used before.

| Method | k | Threshold | Episodes warned 1 h ahead | Share | False-alarm h / day | Median lead (h) | 1-h area load error, RMSE % (res / ind / com) | Heart better / worse (seeds) | p |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Heart (rhythm + drift) | 0 | 0.9875 | 220/265 | 83.0% | 0.92 | 1.50 | 1.64 / 1.15 / 1.79 | - | - |
| Heart, no drift | 0 | 0.9950 | 124/265 | 46.8% | 1.01 | 1.50 | 4.03 / 3.04 / 4.16 | 20 / 0 | 8.83e-05 |
| Seasonal naive | 1 | 1.0150 | 127/265 | 47.9% | 0.93 | 1.50 | 3.94 / 2.71 / 4.22 | 20 / 0 | 8.84e-05 |
| Kalman (Paper 1) | 0 | 1.0150 | 115/265 | 43.4% | 1.00 | 1.25 | 5.55 / 8.49 / 18.77 | 20 / 0 | 8.83e-05 |
| Persistence (loading now) | 0 | 0.9875 | 132/265 | 49.8% | 0.96 | 1.75 | 9.30 / 7.51 / 16.11 | 19 / 0 | 0.000131 |

Per-seed share warned:

| Method | 30 | 31 | 32 | 33 | 34 | 35 | 36 | 37 | 38 | 39 | 40 | 41 | 42 | 43 | 44 | 45 | 46 | 47 | 48 | 49 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Heart (rhythm + drift) | 0.94 | 0.89 | 0.83 | 0.64 | 0.77 | 0.86 | 0.69 | 0.70 | 0.71 | 0.88 | 0.93 | 0.92 | 1.00 | 0.86 | 0.85 | 0.70 | 0.85 | 0.88 | 0.79 | 0.86 |
| Heart, no drift | 0.71 | 0.56 | 0.17 | 0.45 | 0.23 | 0.43 | 0.38 | 0.30 | 0.59 | 0.69 | 0.64 | 0.46 | 0.50 | 0.14 | 0.46 | 0.50 | 0.46 | 0.56 | 0.43 | 0.43 |
| Seasonal naive | 0.59 | 0.61 | 0.50 | 0.18 | 0.46 | 0.43 | 0.31 | 0.40 | 0.65 | 0.44 | 0.29 | 0.46 | 0.40 | 0.64 | 0.62 | 0.60 | 0.54 | 0.50 | 0.43 | 0.36 |
| Kalman (Paper 1) | 0.53 | 0.28 | 0.58 | 0.27 | 0.38 | 0.14 | 0.23 | 0.30 | 0.59 | 0.31 | 0.36 | 0.46 | 0.50 | 0.43 | 0.54 | 0.50 | 0.54 | 0.69 | 0.57 | 0.29 |
| Persistence (loading now) | 0.76 | 0.50 | 0.33 | 0.64 | 0.38 | 0.71 | 0.46 | 0.40 | 0.35 | 0.56 | 0.57 | 0.54 | 0.30 | 0.50 | 0.62 | 0.40 | 0.62 | 0.50 | 0.43 | 0.36 |

![Run 2 (after Run 1): k chosen per method on calibration seeds, fresh test seeds 30-49](heart_part1_run2.png)

