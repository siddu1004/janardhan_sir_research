# Web Run 2 — consistent label + threshold from calibration seeds 100-104; test seeds 30-49 (n = 20, LOSO)

Declared in `PROTOCOL_WEB_COSTIM.md` before these seeds were run. Synthetic IEEE 30-bus data; oracle event segmentation.

| Mode | θ | All-class acc | Wind false-real | Real recall | Real-type acc | AUROC |
|---|---:|---:|---:|---:|---:|---:|
| Unweighted | 0.65 | 0.731 +/- 0.029 | 0.262 +/- 0.032 | 0.688 +/- 0.105 | 0.846 +/- 0.096 | 0.754 +/- 0.070 |
| Co-stimulation | 0.85 | 0.741 +/- 0.035 | 0.268 +/- 0.041 | 0.971 +/- 0.040 | 0.846 +/- 0.096 | 0.912 +/- 0.025 |

| Co-stim vs Unweighted | acc_all | wind_false_real_rate | real_recall | acc_real_type | auroc |
|---|---:|---:|---:|---:|---:|
| paired Wilcoxon (better/worse folds) | +0.010 (12/6, p = 0.446) | +0.006 (11/9, p = 0.674) | +0.283 (20/0, p = 8.02e-05) | +0.000 (0/0, p = 1) | +0.158 (20/0, p = 1.91e-06) |
