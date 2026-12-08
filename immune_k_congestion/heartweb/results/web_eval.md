# HeartWeb Part 2 (Web) Evaluation — 5 seeds x 30 days

Synthetic data disclosure: all trajectories come from `heartweb/body.py` on IEEE 30-bus (`case30`, synthetic area rhythms and events). Observer-only (zero extra AC power-flow calls).

## 1. Single-Seed Online Replay (days 0..14 write -> days 15..29 recall)

| Mode | All-Class Acc | Real-Event Acc | Macro-F1 (all) | Macro-F1 (real) | Real-vs-Wind AUROC | Wind False-Real Rate | Write Ratio `w_wind/w_real` | Real Trace Energy Frac |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Persistence-weighted | 0.797 +/- 0.034 | 0.681 +/- 0.201 | 0.476 +/- 0.160 | 0.614 +/- 0.253 | 1.000 +/- 0.000 | 0.096 +/- 0.052 | 0.025 | 0.959 +/- 0.010 |
| Unweighted (ablation) | 0.912 +/- 0.053 | 0.612 +/- 0.169 | 0.586 +/- 0.183 | 0.595 +/- 0.274 | 0.976 +/- 0.021 | 0.061 +/- 0.043 | 1.000 | 0.015 +/- 0.004 |

## 2. Leave-One-Seed-Out Across Grids (4 train seeds -> 1 held-out seed)

| Mode | All-Class Acc | Real-Event Acc | Macro-F1 (all) | Macro-F1 (real) | Real-vs-Wind AUROC | Wind False-Real Rate | Write Ratio `w_wind/w_real` | Real Trace Energy Frac |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Persistence-weighted | 0.686 +/- 0.056 | 0.867 +/- 0.135 | 0.556 +/- 0.057 | 0.869 +/- 0.136 | 1.000 +/- 0.000 | 0.172 +/- 0.046 | 0.025 | 0.954 +/- 0.003 |
| Unweighted (ablation) | 0.936 +/- 0.029 | 0.867 +/- 0.135 | 0.770 +/- 0.114 | 0.869 +/- 0.136 | 0.997 +/- 0.001 | 0.058 +/- 0.020 | 1.000 | 0.013 +/- 0.001 |

![web_eval](web_eval.png)
