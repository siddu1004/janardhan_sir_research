# Lymph node -> bone marrow priming (SHELM v3, 1 FA/day, test seeds 400-429)

Primed = SHELM alarm on the right line 15-60 min before onset. Severity = Immune-KS bone-marrow class; predicted from the heart forecast at the first alarm, actual from measured loading at onset.

| Case | Onsets | Primed | Lead if primed (min) | Class exact | Under-provisioned | Over-provisioned | Mean B-cells dispensed |
|---|---:|---:|---:|---:|---:|---:|---:|
| case30 | 3297 | 0.750 | 44.5 | 0.894 | 0.047 | 0.059 | 20.9 |

case30 confusion (rows predicted, columns actual):

| pred \ actual | NORMAL | MODERATE | SEVERE | VIRUS_EMERGENCY |
|---|---:|---:|---:|---:|
| NORMAL | 0 | 59 | 0 | 0 |
| MODERATE | 0 | 724 | 55 | 0 |
| SEVERE | 0 | 145 | 1481 | 3 |
| VIRUS_EMERGENCY | 0 | 0 | 0 | 7 |

| case57 | 7624 | 0.595 | 43.0 | 0.897 | 0.012 | 0.090 | 17.7 |

case57 confusion (rows predicted, columns actual):

| pred \ actual | NORMAL | MODERATE | SEVERE | VIRUS_EMERGENCY |
|---|---:|---:|---:|---:|
| NORMAL | 0 | 2 | 0 | 0 |
| MODERATE | 0 | 305 | 48 | 0 |
| SEVERE | 0 | 316 | 3551 | 6 |
| VIRUS_EMERGENCY | 0 | 0 | 93 | 215 |

| case118 | 20258 | 0.634 | 40.0 | 0.815 | 0.004 | 0.181 | 18.9 |

case118 confusion (rows predicted, columns actual):

| pred \ actual | NORMAL | MODERATE | SEVERE | VIRUS_EMERGENCY |
|---|---:|---:|---:|---:|
| NORMAL | 0 | 0 | 0 | 0 |
| MODERATE | 0 | 44 | 9 | 0 |
| SEVERE | 0 | 332 | 8499 | 44 |
| VIRUS_EMERGENCY | 0 | 12 | 1975 | 1923 |

