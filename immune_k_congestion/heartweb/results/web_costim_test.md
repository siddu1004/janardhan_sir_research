# Web co-stimulation evaluation — test seeds 10..29 (n = 20, leave-one-seed-out)

Protocol and parameters fixed in `PROTOCOL_WEB_COSTIM.md` before the test run. Synthetic IEEE 30-bus data (`body.py`). Oracle event segmentation (classification of known events).

| Mode | Real-vs-Wind AUROC | Wind false-real rate | Real-event acc | All-class acc |
|---|---:|---:|---:|---:|
| Unweighted | 0.706 +/- 0.057 | 0.459 +/- 0.039 | 0.746 +/- 0.104 | 0.560 +/- 0.040 |
| Persistence-weighted | 0.621 +/- 0.050 | 0.782 +/- 0.046 | 0.812 +/- 0.114 | 0.295 +/- 0.053 |
| Co-stimulation | 0.919 +/- 0.026 | 0.351 +/- 0.042 | 0.812 +/- 0.114 | 0.295 +/- 0.053 |

Paired two-sided Wilcoxon over folds, Co-stimulation vs each old mode (better / worse folds):

| Comparison | auroc_real_vs_wind | wind_false_real_rate | acc_real | acc_all |
|---|---:|---:|---:|---:|
| Co-stim vs Unweighted | +0.213 (20/0, p = 1.91e-06) | -0.107 (20/0, p = 8.84e-05) | +0.067 (12/0, p = 0.00198) | -0.265 (0/20, p = 1.91e-06) |
| Co-stim vs Persistence-weighted | +0.298 (20/0, p = 1.91e-06) | -0.431 (20/0, p = 8.84e-05) | +0.000 (0/0, p = 1) | +0.000 (0/0, p = 1) |
