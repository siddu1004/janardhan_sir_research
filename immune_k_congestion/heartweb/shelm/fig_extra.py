"""Extra Paper 2 figures (real load, HLM-A), drawn only from result CSVs and gate JSONs.
Run from immune_k_congestion:  python -m heartweb.shelm.fig_extra <outdir>"""
import json, os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from heartweb.shelm.closed_loop3 import GATE_FEATS
R = "heartweb/results"; OUT = sys.argv[1]; C = "heartweb/shelm/cache"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6, "grid.linewidth": 0.4, "grid.color": "#dddddd",
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
BLUE, ORANGE, AQUA, YELLOW, GRAY, DARK = "#257de0", "#f47230", "#00b894", "#f2a600", "#9c9c9c", "#333333"
CASES = [("30", "30-bus"), ("57", "57-bus"), ("118", "118-bus")]

# ---------- 1. real-load prediction: recall vs achieved false alarms ----------
M = [("Heart 1 h", "1-h forecast", GRAY, "s"),
     ("Heart multi-horizon + per-line", "Forecast + per-line allocator", ORANGE, "^"),
     ("SHELM v3 (MIL + per-line, 10 calibration seeds)", "HLM", BLUE, "o")]
fig, axs = plt.subplots(2, 3, figsize=(7.16, 4.0), sharey="row")
for r, (tag, rowname) in enumerate([("", "Synthetic thresholds"), ("_recal", "Recalibrated on real load")]):
    for k, (c, cname) in enumerate(CASES):
        ax = axs[r, k]; d = pd.read_csv(f"{R}/shelm_v3_case{c}_test_real{tag}.csv")
        for m, lab, col, mk in M:
            g = d[d.method == m].groupby("budget")
            mu, sd, fa = g.recall.mean(), g.recall.std(), g.fa_day.mean()
            ax.errorbar(fa, mu, yerr=sd, color=col, marker=mk, ms=4.5, lw=1.5, capsize=2, elinewidth=0.6, label=lab)
        ax.axvline(1.0, color=DARK, lw=0.6, ls=":")
        ax.set_title(f"({'abcdef'[3*r+k]}) {cname}, {rowname.lower()}", loc="left", fontsize=7.5)
        ax.grid(); ax.set_xlim(0, None)
        if k == 0: ax.set_ylabel("Recall of onsets")
        if r == 1: ax.set_xlabel("False alarms per day (achieved)")
axs[0, 0].legend(frameon=False, loc="lower right")
fig.tight_layout(h_pad=0.8, w_pad=0.6); fig.savefig(f"{OUT}/fig_real_prediction.pdf"); plt.close(fig)

# ---------- 2. real-load closed loop ----------
P = [("Reactive Immune-KS (1% margin)", "Paper 1: reactive", GRAY),
     ("Kalman point forecast, every step", "Kalman point, every step", GRAY),
     ("Kalman point early dispatch (no learner, no alarm)", "Kalman early, no alarm", GRAY),
     ("Heart early dispatch", "Heart early (no learner)", ORANGE),
     ("SHELM early dispatch + memory", "Paper 2: full", BLUE),
     ("HLM-A preventive + memory (learned from Immune-KS)", "HLM-A", "#1757ac"),
     ("Oracle (actual next hour)", "Oracle", AQUA)]
fig, axs = plt.subplots(1, 3, figsize=(7.16, 2.4), sharey=True)
for ax, (c, cname) in zip(axs, CASES):
    fs = [f"{R}/closed_loop_run3_case{c}_agent_real.csv", f"{R}/closed_loop_run3_case{c}_real.csv"]
    d = pd.concat([pd.read_csv(f) for f in fs if os.path.exists(f)]).dropna(subset=["overload_MWh"]).drop_duplicates(["seed", "policy"])
    s = d.pivot_table(index="seed", columns="policy", values="overload_MWh")
    base = s["Reactive Immune-KS (1% margin)"]
    for i, (p, lab, col) in enumerate(P):
        if p not in s: continue
        rel = (s[p] / base - 1) * 100
        ax.barh(i, rel.mean(), color=col, height=0.62, edgecolor="white")
        ax.scatter(rel.values, np.full(len(rel), i) + np.random.default_rng(i).uniform(-0.2, 0.2, len(rel)), s=5, color=DARK, lw=0, zorder=3)
    ax.axvline(0, color=DARK, lw=0.6); ax.set_title(f"{cname} (n = {len(s)})", loc="left"); ax.grid(axis="x")
    ax.set_xlabel("Overload vs reactive (%)")
axs[0].set_yticks(range(len(P))); axs[0].set_yticklabels([l for _, l, _ in P]); axs[0].invert_yaxis()
fig.tight_layout(w_pad=0.6); fig.savefig(f"{OUT}/fig_real_closed_loop.pdf"); plt.close(fig)

# ---------- 3. HLM-A per-seed gain ----------
HA = "HLM-A preventive + memory (learned from Immune-KS)"
Q = [("SHELM early dispatch + memory", "Paper 2: full"), ("SHELM early dispatch", "HLM early"),
     ("Heart early dispatch", "Heart early"), ("Kalman point early dispatch (no learner, no alarm)", "Kalman early"),
     ("Reactive Immune-KS (1% margin)", "Paper 1: reactive")]
from heartweb.shelm.hlma_stats import load_case
avail = []
for c, cname in CASES:
    d = load_case(c)
    if d is not None and HA in set(d.policy): avail.append((c, cname, d))
fig, axs = plt.subplots(1, len(avail), figsize=(7.16 if len(avail) == 3 else 2.45 * len(avail), 2.3))
axs = np.atleast_1d(axs)
for ax, (c, cname, d) in zip(axs, avail):
    s = d.pivot_table(index="seed", columns="policy", values="overload_MWh")
    if HA not in s: continue
    for i, (p, lab) in enumerate(Q):
        if p not in s: continue
        diff = (s[p] - s[HA]).dropna()
        ax.boxplot(diff, positions=[i], widths=0.5, showfliers=False, orientation="horizontal",
                   medianprops=dict(color=DARK, lw=1), boxprops=dict(lw=0.6), whiskerprops=dict(lw=0.6), capprops=dict(lw=0.6))
        ax.scatter(diff, i + np.random.default_rng(i).uniform(-0.18, 0.18, len(diff)), s=6, lw=0, zorder=3,
                   color=np.where(diff > 0, BLUE, ORANGE))
        ax.text(1.03, i, f"{(diff > 0).sum()}/{len(diff)}", transform=ax.get_yaxis_transform(), clip_on=False, ha="left", va="center", fontsize=6.5)
    ax.axvline(0, color=DARK, lw=0.6); ax.set_title(f"{cname} (n = {s[HA].notna().sum()})", loc="left")
    ax.grid(axis="x")
    ax.set_yticks(range(len(Q))); ax.set_yticklabels([l for _, l in Q] if ax is axs[0] else []); ax.invert_yaxis()
    ax.set_xlabel("Other minus HLM-A (MWh/week)")
fig.tight_layout(w_pad=2.4); fig.savefig(f"{OUT}/fig_hlma_seeds.pdf"); plt.close(fig)

# ---------- 4. learned gate weights ----------
paths = [(f"{C}/agent_gate.json", "30-bus", GRAY), (f"{C}/case57/agent_gate.json", "57-bus", ORANGE), (f"{C}/case118/agent_gate.json", "118-bus", BLUE)]
W = {n: np.array(json.load(open(p))["w"]) for p, n, _ in paths}
nice = {"shelm_margin": "HLM score margin", "heart_margin": "Forecast margin", "n_shelm": "Lines over HLM threshold",
        "n_heart": "Lines over forecast threshold", "load_max": "Peak line loading", "sys_load": "System load",
        "load_trend_1h": "1-h load trend", "tod_sin": "Time of day (sin)", "tod_cos": "Time of day (cos)",
        "overloaded": "Line overloaded now", "offset_share": "Dispatch offset share", "memory_hit": "Memory hit",
        "tolerance_hit": "Tolerance hit"}
order = np.argsort(-np.mean([np.abs(v) for v in W.values()], axis=0))
fig, ax = plt.subplots(figsize=(3.5, 2.9)); h = 0.26
for j, (p, n, col) in enumerate(paths):
    ax.barh(np.arange(len(order)) + (j - 1) * h, W[n][order], height=h, color=col, label=n, edgecolor="white", lw=0.3)
ax.set_yticks(range(len(order))); ax.set_yticklabels([nice[GATE_FEATS[i]] for i in order]); ax.invert_yaxis()
ax.axvline(0, color=DARK, lw=0.6); ax.grid(axis="x"); ax.set_xlabel("Logistic weight (standardized feature)")
ax.legend(frameon=False, loc="lower right")
fig.savefig(f"{OUT}/fig_gate_weights.pdf"); plt.close(fig)
print("cases with HLM-A:", [a[0] for a in avail])
