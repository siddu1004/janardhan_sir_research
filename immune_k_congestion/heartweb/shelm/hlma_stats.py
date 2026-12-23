"""HLM-A vs every other policy: paired Wilcoxon over test seeds, Holm-corrected within each case."""
import os, numpy as np, pandas as pd
from scipy.stats import wilcoxon
R = "heartweb/results"; HA = "HLM-A preventive + memory (learned from Immune-KS)"
CMP = [("SHELM early dispatch + memory", "full (HLM + memory)"), ("SHELM early dispatch", "HLM early"),
       ("Heart early dispatch", "Heart early"), ("Kalman point early dispatch (no learner, no alarm)", "Kalman early (no alarm)"),
       ("Kalman point forecast, every step", "Kalman point, every step"), ("Reactive Immune-KS (1% margin)", "Reactive Immune-KS")]
out = ["# HLM-A paired comparisons (overload MWh per 7 days; Wilcoxon signed-rank, Holm over the 6 comparisons per case)\n"]
for c in ("30", "57", "118"):
    fs = [f"{R}/closed_loop_run3_case{c}_agent_{r}.csv" for r in ("410-419", "450-469")]
    if not all(os.path.exists(f) for f in fs): out.append(f"\n## case{c}: not available yet\n"); continue
    d = pd.concat(map(pd.read_csv, fs)); s = d.pivot_table(index="seed", columns="policy", values="overload_MWh")
    pr = d.pivot_table(index="seed", columns="policy", values="presentations_per_day").mean()
    rows = []
    for p, lab in CMP:
        if p not in s: continue
        x = (s[HA] - s[p]).dropna(); rows.append([lab, x.mean(), int((x < 0).sum()), int((x > 0).sum()), wilcoxon(x).pvalue])
    ps = np.array([r[4] for r in rows]); o = np.argsort(ps); m = len(ps); holm = np.empty(m); run = 0
    for k, i in enumerate(o): run = max(run, min(1, (m - k) * ps[i])); holm[i] = run
    out.append(f"\n## case{c} (n = {s[HA].notna().sum()}); HLM-A {s[HA].mean():.2f} MWh, {pr[HA]:.1f} presentations/day\n")
    out.append("| HLM-A vs | Mean diff | Better/worse | p | Holm p |\n|---|---:|---:|---:|---:|")
    for r, h in zip(rows, holm): out.append(f"| {r[0]} | {r[1]:.3f} | {r[2]}/{r[3]} | {r[4]:.2g} | {h:.2g} |")
open(f"{R}/hlma_stats.md", "w").write("\n".join(out) + "\n"); print("\n".join(out))
