"""Extra Paper 1 figures, drawn only from the result CSVs in immune_k_congestion/results."""
import sys, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
R, OUT = sys.argv[1], sys.argv[2]
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6, "grid.linewidth": 0.4, "grid.color": "#dddddd",
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#257de0", "#f47230", "#00b894", "#f2a600", "#9c9c9c"

# ---- 1. closed loop, 30 fresh seeds: per-seed forward overload ----
d = pd.read_csv(f"{R}/q1_dyn_e25.csv")
order = ["Immune-KS full", "SLP + forecast + 5% margin (SCOPF-style)", "SLP + forecast",
         "MPC-style SLP (4-step, ramp 10%)", "Immune-KS reactive", "SLP reactive"]
short = {"Immune-KS full": "Immune-KS full", "SLP + forecast + 5% margin (SCOPF-style)": "SLP + forecast + 5%",
         "SLP + forecast": "SLP + forecast", "MPC-style SLP (4-step, ramp 10%)": "MPC-style SLP",
         "Immune-KS reactive": "Immune-KS reactive", "SLP reactive": "SLP reactive"}
fig, axs = plt.subplots(1, 2, figsize=(7.16, 2.5), sharey=True)
rng = np.random.default_rng(0)
for ax, tag, title in zip(axs, ["30-bus synthetic", "30-bus real"], ["(a) Synthetic load", "(b) Real load"]):
    s = d[d.tag == tag].groupby(["method", "seed"]).fwd_over.mean().unstack(0)
    for i, m in enumerate(order):
        v = s[m].values; c = BLUE if m.startswith("Immune-KS full") else (ORANGE if "SLP" in m else GRAY)
        ax.boxplot(v, positions=[i], widths=0.5, showfliers=False, patch_artist=True,
                   boxprops=dict(facecolor="white", edgecolor="#555555", linewidth=0.6),
                   medianprops=dict(color="#222222", linewidth=1), whiskerprops=dict(linewidth=0.6), capprops=dict(linewidth=0.6))
        ax.scatter(i + rng.uniform(-0.17, 0.17, len(v)), v, s=7, color=c, alpha=0.75, lw=0, zorder=3)
        ax.plot(i, v.mean(), marker="D", ms=4, color="#222222", zorder=4)
    ax.set_xticks(range(len(order))); ax.set_xticklabels([short[m] for m in order], rotation=30, ha="right")
    ax.set_title(title, loc="left"); ax.grid(axis="y")
axs[0].set_ylabel("Mean forward overload per seed (MW)")
fig.savefig(f"{OUT}/q1_closedloop_seeds.pdf"); plt.close(fig)

# ---- 2. effort and cost gap against system size ----
slp = pd.read_csv(f"{R}/q1_e1_slp.csv"); sev = pd.read_csv(f"{R}/q1_e8_severity.csv")
sev = sev[sev.severity == 1.1]
rows = []
for _, r in slp.iterrows():
    nb = int(r.system.split("-")[0]); rows.append((str(nb), nb, r.ik_flows, r.slp_flows, r.ik_ms, r.slp_ms))
for _, r in sev[sev.system == "300-bus"].iterrows():
    rows.append(("300", 300, np.nan, r.slp_flows, r.ik_ms, np.nan))
sc = pd.read_csv(f"{R}/q1_e6_scaling.csv").iloc[0]
fig, axs = plt.subplots(1, 2, figsize=(7.16, 2.3))
b = np.array([r[1] for r in rows], float)
ax = axs[0]
ik_f = np.array([r[2] for r in rows], float); sl_f = np.array([r[3] for r in rows], float)
ax.plot(b[:3], ik_f[:3], "-o", color=BLUE, ms=5, lw=1.6, label="Immune-KS")
ax.plot(b, sl_f, "-s", color=ORANGE, ms=5, lw=1.6, label="Tuned SLP")
ax.plot([sc.buses], [sc.flows], "o", color=BLUE, ms=5, mfc="white", mew=1.4, label="Immune-KS, 1354-bus")
ax.annotate(f"{sc.flows:g}", (sc.buses, sc.flows), textcoords="offset points", xytext=(5, 3), fontsize=6.5)
for x, y in zip(b[:3], ik_f[:3]): ax.annotate(f"{y:g}", (x, y), textcoords="offset points", xytext=(5, 3), fontsize=6.5)
for x, y in zip(b, sl_f): ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points", xytext=(4, 3), fontsize=6.5)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Buses"); ax.set_ylabel("AC power flows per cure")
ax.set_title("(a) Solver effort", loc="left"); ax.grid(which="major"); ax.legend(frameon=False, loc="center right")
ax = axs[1]
ik_ms = np.array([r[4] for r in rows], float)
sl_ms = np.array([r[5] for r in rows], float)
ax.plot(b, ik_ms, "-o", color=BLUE, ms=5, lw=1.6, label="Immune-KS")
ax.plot(b[:3], sl_ms[:3], "-s", color=ORANGE, ms=5, lw=1.6, label="Tuned SLP")
ax.plot([sc.buses], [sc.median_s * 1000], "o", color=BLUE, ms=5, mfc="white", mew=1.4, label="Immune-KS, 1354-bus")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Buses"); ax.set_ylabel("Median time per cure (ms)")
ax.set_title("(b) Wall-clock time", loc="left"); ax.grid(which="major"); ax.legend(frameon=False, loc="upper left")
fig.savefig(f"{OUT}/q1_scaling.pdf"); plt.close(fig)

# ---- 3. N-1 sweep outcome ----
n = pd.read_csv(f"{R}/q1_e3_n1.csv")
cats = [("Island / no PF", lambda x: x.n0_status == "no-converge", "#dddddd", ""),
        ("No violation", lambda x: x.n0_status == "ok", "#f0f0f0", ""),
        ("IK, no shed", lambda x: (x.n0_status == "violation") & x.ik_feasible & (x.ik_shed_mw <= 1e-6), BLUE, ""),
        ("IK, with shed", lambda x: (x.n0_status == "violation") & x.ik_feasible & (x.ik_shed_mw > 1e-6), "#84b9f3", "////"),
        ("SLP only", lambda x: (x.n0_status == "violation") & ~x.ik_feasible & x.slp_feasible, ORANGE, ""),
        ("Neither", lambda x: (x.n0_status == "violation") & ~x.ik_feasible & ~x.slp_feasible, "#555555", "xxxx")]
n["ik_feasible"] = n.ik_feasible.astype(str).str.lower().eq("true"); n["slp_feasible"] = n.slp_feasible.astype(str).str.lower().eq("true")
systems = ["30-bus", "57-bus", "118-bus"]
fig, ax = plt.subplots(figsize=(3.5, 2.0))
left = np.zeros(3)
for name, f, col, h in cats:
    v = np.array([f(n[n.system == s]).sum() for s in systems], float)
    tot = np.array([(n.system == s).sum() for s in systems], float)
    share = v / tot * 100
    ax.barh(range(3), share, left=left, color=col, hatch=h, edgecolor="white", linewidth=0.8, label=name, height=0.62)
    for i in range(3):
        if share[i] >= 7: ax.text(left[i] + share[i] / 2, i, f"{int(v[i])}", ha="center", va="center", fontsize=6.5,
                                  color="white" if col in (BLUE, "#555555", ORANGE) else "#222222")
    left += share
print("N-1 check", {s: int((n.system == s).sum()) for s in systems})
ax.set_yticks(range(3)); ax.set_yticklabels([f"{s}\n({int((n.system==s).sum())} branches)" for s in systems]); ax.invert_yaxis()
ax.set_xlabel("Share of single-branch outages (%)"); ax.set_xlim(0, 100)
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.32), fontsize=6.3, handlelength=1.2, columnspacing=0.8)
fig.savefig(f"{OUT}/q1_n1.pdf"); plt.close(fig)
print("ok")
