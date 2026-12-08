"""Figures for paper 2 from the result CSVs and caches (no number here that a script did not produce).
    python -m heartweb.shelm.make_figs  ->  ../paper2/figures/*.png
"""
from __future__ import annotations

import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
OUT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "paper2", "figures"))
CASES = [("case30", "IEEE 30-bus"), ("case57", "IEEE 57-bus"), ("case118", "IEEE 118-bus")]
C = {"Loading now": "#9aa0a6", "Heart 1 h": "#4c78a8", "Heart multi-horizon + per-line": "#72b7b2",
     "SHELM v3 (MIL + per-line, 10 calibration seeds)": "#e45756"}
LBL = {"Loading now": "Loading now", "Heart 1 h": "Heart forecast (1 h)",
       "Heart multi-horizon + per-line": "Heart multi-horizon + per-line",
       "SHELM v3 (MIL + per-line, 10 calibration seeds)": "SHELM (lymph node)"}
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 200})


def rd(p):
    p = os.path.join(RES, p)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def save(fig, name):
    fig.tight_layout(); fig.savefig(os.path.join(OUT, name), bbox_inches="tight"); plt.close(fig)


def recall_budget():
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.4), sharey=True)
    for a, (c, t) in zip(ax, CASES):
        R = rd(f"shelm_v3_{c}_test.csv")
        for m in C:
            b = sorted({float(r["budget"]) for r in R})
            y = [np.mean([float(r["recall"]) for r in R if r["method"] == m and float(r["budget"]) == x]) for x in b]
            e = [np.std([float(r["recall"]) for r in R if r["method"] == m and float(r["budget"]) == x]) for x in b]
            a.errorbar(b, y, yerr=e, marker="o", ms=3, lw=1.4, capsize=2, color=C[m], label=LBL[m])
        a.set_xscale("log", base=2); a.set_xticks([0.5, 1, 2]); a.set_xticklabels(["0.5", "1", "2"])
        a.set_title(t); a.set_xlabel("False alarms per day"); a.grid(alpha=.3)
    ax[0].set_ylabel("Onsets warned 15-60 min ahead\n(right line)"); ax[0].legend(frameon=False, fontsize=6.5)
    save(fig, "fig_recall_budget.png")


def causes():
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=True)
    ks = ["rhythm", "heatwave", "topology"]
    for a, (c, t) in zip(ax, CASES):
        R = [r for r in rd(f"shelm_v3_{c}_test.csv") if float(r["budget"]) == 1.0]
        ms = list(C)
        for i, m in enumerate(ms):
            v = [sum(float(r[f"hit_{k}"]) for r in R if r["method"] == m) / max(sum(float(r[f"n_{k}"]) for r in R if r["method"] == m), 1) for k in ks]
            a.bar(np.arange(3) + (i - 1.5) * 0.2, v, 0.2, color=C[m], label=LBL[m])
        a.set_xticks(range(3)); a.set_xticklabels(["Load rhythm", "Heatwave", "Topology\n(trip/outage)"]); a.set_title(t)
    ax[0].set_ylabel("Recall at 1 FA/day"); ax[0].legend(frameon=False, fontsize=6)
    save(fig, "fig_causes.png")


POL = ["ED only", "Reactive Immune-KS", "Reactive Immune-KS (3% margin)", "Always preventive", "Heart-triggered",
       "SHELM-triggered", "SHELM + dendritic memory", "SHELM + intensity dimmer", "SHELM + dimmer + memory (full)",
       "Oracle (actual next load)"]
PL = ["ED only", "Reactive", "Reactive 3%", "Always prev.", "Heart-trig.", "SHELM-trig.", "+ memory", "+ dimmer",
      "Full (lymph node)", "Oracle"]


def closed_loop():
    fig, ax = plt.subplots(2, 3, figsize=(7.2, 4.4))
    for j, (c, t) in enumerate(CASES):
        R = rd(f"closed_loop_run2_{c}.csv")
        if not R:
            for i in range(2):
                ax[i, j].text(.5, .5, "not run", ha="center"); ax[i, j].set_axis_off()
            continue
        ps = [p for p in POL if any(r["policy"] == p for r in R)]
        col = lambda p, k: np.array([float(r[k]) for r in R if r["policy"] == p])
        clr = ["#9aa0a6" if p in ("ED only", "Oracle (actual next load)") else "#e45756" if "SHELM" in p else "#4c78a8" for p in ps]
        ax[0, j].bar(range(len(ps)), [col(p, "overload_MWh").mean() for p in ps],
                     yerr=[col(p, "overload_MWh").std() / np.sqrt(len(col(p, "overload_MWh"))) for p in ps], color=clr, capsize=1.5)
        ax[1, j].bar(range(len(ps)), [col(p, "presentations_per_day").mean() for p in ps], color=clr)
        for i in range(2):
            ax[i, j].set_xticks(range(len(ps))); ax[i, j].set_xticklabels([PL[POL.index(p)] for p in ps], rotation=70, fontsize=6)
        ax[0, j].set_title(t)
    ax[0, 0].set_ylabel("Overload energy, 7 days (MWh)"); ax[1, 0].set_ylabel("Solver presentations / day")
    save(fig, "fig_closed_loop.png")


def priming():
    R = rd("priming.csv")
    if not R:
        return
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.4))
    for (c, t), clr in zip(CASES, ["#4c78a8", "#72b7b2", "#e45756"]):
        p = [int(r["lead_min"]) for r in R if r["case"] == c and r["primed"] == "1"]
        if p:
            v, n = np.unique(p, return_counts=True)
            ax[0].plot(v, n / len(p), marker="o", color=clr, label=t)
    ax[0].set_xlabel("Lead of bone-marrow signal (min)"); ax[0].set_ylabel("Share of primed onsets"); ax[0].legend(frameon=False)
    ax[0].set_xticks([15, 30, 45, 60])
    sv = [(c, t) for c, t in CASES if os.path.exists(os.path.join(RES, f"severity_{c}.csv"))]
    if sv:
        w = 0.8 / 3
        for i, ((c, t), clr) in enumerate(zip(sv, ["#4c78a8", "#72b7b2", "#e45756"])):
            S = rd(f"severity_{c}.csv")
            vals = [float(S[0][k]) for k in ("margin_adequate", "first_signal_margin_adequate", "argmax_exact", "margin_exact")]
            ax[1].bar(np.arange(4) + (i - 1) * w, vals, w, color=clr, label=t)
        ax[1].set_xticks(range(4)); ax[1].set_xticklabels(["Adequate\n(latest signal)", "Adequate\n(first signal)", "Exact class\n(trees)", "Exact class\n(margin rule)"], fontsize=6.5)
        ax[1].axhline(0.95, ls="--", lw=.8, color="k"); ax[1].set_ylim(0.5, 1.0); ax[1].set_ylabel("Share of primed onsets")
    save(fig, "fig_priming.png")


def timeline(case="case30", seed=400):
    from .data import build_many, cdir
    from .features import CI, HEART_CH
    d = build_many([seed], case=case)[seed]
    Z = np.load(os.path.join(cdir(case), f"v3_scores_seed{seed}.npz"))
    A = Z["S_shelm"] > Z["th_shelm"][None]
    best = (-1, 0, 0)
    for l_, e0, _ in d["ev"]:                                # 2-day window with the most caught and missed onsets
        a0 = max(int(d["start"]), int(e0) - 96); a1 = a0 + 192
        ev = [e for e in d["ev"] if e[0] == l_ and a0 <= e[1] < a1]
        hits = sum(A[e[1] - 4:e[1], l_].any() for e in ev)
        if len(ev) >= 2 and hits > best[0] and hits < len(ev) + 1:
            best = (hits, int(l_), a0)
    _, l, t0 = best; t1 = t0 + 192
    tt = (np.arange(t0, t1) - t0) / 4
    X = d["X"]
    fig, ax = plt.subplots(2, 1, figsize=(7.2, 3.2), sharex=True)
    ax[0].plot(tt, X[t0:t1, l, CI["L_now"]], color="k", lw=1.2, label="Measured loading")
    ax[0].plot(tt, X[t0:t1, l, CI["L_heart"]], color="#4c78a8", lw=1, label="Heart forecast for t + 1 h")
    ax[0].axhline(1.0, color="#e45756", ls="--", lw=.8); ax[0].set_ylabel("Loading (p.u. of rating)")
    S = Z["S_shelm"][t0:t1, l]; th = Z["th_shelm"][l]
    ax[1].plot(tt, S, color="#e45756", lw=1.1, label="SHELM score"); ax[1].axhline(th, color="k", ls=":", lw=.8, label="Per-line threshold")
    for a in ax:
        for e in d["ev"]:
            if e[0] == l and t0 <= e[1] < t1:
                a.axvline((e[1] - t0) / 4, color="#f58518", lw=.8)
    ax[0].legend(frameon=False, fontsize=6.5, loc="lower left", ncol=2); ax[1].legend(frameon=False, fontsize=6.5, loc="center left")
    ax[1].set_xlabel(f"Hours (IEEE 30-bus, test seed {seed}, line {l + 1}; orange = congestion onset)"); ax[1].set_ylabel("Score")
    save(fig, "fig_timeline.png")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in (recall_budget, causes, closed_loop, priming, timeline):
        f(); print("ok", f.__name__, flush=True)
