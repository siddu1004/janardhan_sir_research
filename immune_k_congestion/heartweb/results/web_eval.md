# HeartWeb Part 2 (Web) Evaluation — 5 seeds x 30 days

Synthetic data disclosure: all trajectories come from `heartweb/body.py` on IEEE 30-bus (`case30`, synthetic area rhythms and events). Observer-only (zero extra AC power-flow calls).

> **Correction (leak fix):** an earlier version of this table built each query packet with the event's true duration from the labels (`persist_steps=min(dur, 4)`). Wind blips are 1 step by construction, so this revealed the answer and gave Real-vs-Wind AUROC = 1.000. Query packets now measure persistence causally at the observation step. Earlier figures (AUROC 1.000, wind false-real rate 0.172) must not be quoted. Writes still use the true outcome, which is known once an event ends.

## 1. Single-Seed Online Replay (days 0..14 write -> days 15..29 recall)

| Mode | All-Class Acc | Real-Event Acc | Macro-F1 (all) | Macro-F1 (real) | Real-vs-Wind AUROC | Wind False-Real Rate | Write Ratio `w_wind/w_real` | Real Trace Energy Frac |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Persistence-weighted | 0.355 +/- 0.052 | 0.758 +/- 0.144 | 0.275 +/- 0.041 | 0.786 +/- 0.158 | 0.766 +/- 0.110 | 0.772 +/- 0.030 | 0.025 | 0.941 +/- 0.022 |
| Unweighted (ablation) | 0.670 +/- 0.088 | 0.634 +/- 0.187 | 0.387 +/- 0.097 | 0.668 +/- 0.184 | 0.721 +/- 0.104 | 0.323 +/- 0.087 | 1.000 | 0.011 +/- 0.004 |

## 2. Leave-One-Seed-Out Across Grids (4 train seeds -> 1 held-out seed)

| Mode | All-Class Acc | Real-Event Acc | Macro-F1 (all) | Macro-F1 (real) | Real-vs-Wind AUROC | Wind False-Real Rate | Write Ratio `w_wind/w_real` | Real Trace Energy Frac |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Persistence-weighted | 0.290 +/- 0.033 | 0.917 +/- 0.075 | 0.329 +/- 0.048 | 0.940 +/- 0.061 | 0.688 +/- 0.036 | 0.784 +/- 0.046 | 0.025 | 0.927 +/- 0.006 |
| Unweighted (ablation) | 0.583 +/- 0.075 | 0.850 +/- 0.122 | 0.515 +/- 0.058 | 0.895 +/- 0.087 | 0.839 +/- 0.049 | 0.444 +/- 0.076 | 1.000 | 0.008 +/- 0.001 |

![web_eval](web_eval.png)
