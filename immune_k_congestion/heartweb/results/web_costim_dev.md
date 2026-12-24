# Web co-stimulation evaluation — dev seeds 0..4 (n = 5, leave-one-seed-out)

Protocol and parameters fixed in `PROTOCOL_WEB_COSTIM.md` before the test run. Synthetic IEEE 30-bus data (`body.py`). Oracle event segmentation (classification of known events).

| Mode | Real-vs-Wind AUROC | Wind false-real rate | Real-event acc | All-class acc |
|---|---:|---:|---:|---:|
| Unweighted | 0.839 +/- 0.049 | 0.444 +/- 0.076 | 0.850 +/- 0.122 | 0.583 +/- 0.075 |
| Persistence-weighted | 0.688 +/- 0.036 | 0.784 +/- 0.046 | 0.917 +/- 0.075 | 0.290 +/- 0.033 |
| Co-stimulation | 0.922 +/- 0.029 | 0.355 +/- 0.044 | 0.917 +/- 0.075 | 0.290 +/- 0.033 |

Paired two-sided Wilcoxon over folds, Co-stimulation vs each old mode (better / worse folds):

| Comparison | auroc_real_vs_wind | wind_false_real_rate | acc_real | acc_all |
|---|---:|---:|---:|---:|
| Co-stim vs Unweighted | +0.084 (5/0, p = 0.0625) | -0.088 (4/1, p = 0.312) | +0.067 (3/0, p = 0.25) | -0.294 (0/5, p = 0.0625) |
| Co-stim vs Persistence-weighted | +0.234 (5/0, p = 0.0625) | -0.429 (5/0, p = 0.0625) | +0.000 (0/0, p = 1) | +0.000 (0/0, p = 1) |
