"""Table VI (three generations + paper-1 Kalman executor) with Holm-corrected Wilcoxon p-values.

Reads results/closed_loop_run3_{case}{tag}.csv and results/generations_{case}{tag}.csv for case30/57/118,
applies Holm over every comparison in the table (all systems together) and writes results/table_vi_holm{tag}.md.
Usage: python -m heartweb.shelm.table_vi_holm [--tag _real]
"""
import argparse
import csv
import os

import numpy as np
from scipy.stats import wilcoxon

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
CASES = ["case30", "case57", "case118"]
ROWS = ["ED only", "PSO reactive (1% margin)", "Reactive Immune-KS (1% margin)",
        "Paper 1 executor (Kalman, every step)", "SHELM-triggered (15 min)",
        "Kalman point forecast, every step", "Kalman early dispatch (no learner, no alarm)",
        "Kalman point early dispatch (no learner, no alarm)", "Heart early dispatch", "SHELM early dispatch",
        "SHELM early dispatch + memory", "Oracle (actual next hour)"]
FULL, EARLY = "SHELM early dispatch + memory", "SHELM early dispatch"
COMP = [(FULL, "Reactive Immune-KS (1% margin)"), (FULL, "PSO reactive (1% margin)"),
        (FULL, "Paper 1 executor (Kalman, every step)"), (FULL, "Kalman point forecast, every step"),
        (EARLY, "SHELM-triggered (15 min)"), (EARLY, "Heart early dispatch"),
        (EARLY, "Kalman point early dispatch (no learner, no alarm)")]


def load(case, tag):
    rows = []
    for f in (f"closed_loop_run3_{case}{tag}.csv", f"generations_{case}{tag}.csv"):
        p = os.path.join(RES, f)
        if os.path.exists(p):
            rows += list(csv.DictReader(open(p)))
    return rows


def col(rows, pol, k="overload_MWh"):
    r = sorted((x for x in rows if x["policy"] == pol), key=lambda x: int(x["seed"]))
    return np.array([float(x[k]) for x in r])


def holm(ps):
    ps = np.asarray(ps, float); m = len(ps); o = np.argsort(ps); adj = np.empty(m); run = 0.0
    for i, j in enumerate(o):
        run = max(run, (m - i) * ps[j]); adj[j] = min(1.0, run)
    return adj


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="")
    ap.add_argument("--fresh-only", action="store_true", help="only fresh seeds 450-469 (n = 20); writes _n20fresh")
    ap.add_argument("--combine", action="store_true", help="seeds 410-419 plus fresh 450-469 (tag _fresh); writes _n30")
    a = ap.parse_args()
    data = {c: (load(c, "") + load(c, "_fresh") + load(c, "_fresh_A") + load(c, "_fresh_B") + load(c, "_fresh_C") + load(c, "_fresh_L") + load(c, "_fresh_K") + load(c, "_fresh_O"))
            if a.combine else load(c, a.tag) for c in CASES}
    if a.fresh_only:
        a.combine = True
        data = {c: [r for r in (load(c, "_fresh") + load(c, "_fresh_A") + load(c, "_fresh_B") + load(c, "_fresh_C") + load(c, "_fresh_L") + load(c, "_fresh_K") + load(c, "_fresh_O"))]
                for c in CASES}
    if a.combine:
        a.tag = "_n20fresh" if a.fresh_only else "_n30"
    N = 20 if a.fresh_only else (30 if a.combine else 10)
    L = [f"# Table VI with Holm correction{a.tag}", "", "| Policy | " + " | ".join(f"{c} MWh | {c} /day" for c in CASES) + " |",
         "|---|" + "---:|" * (2 * len(CASES))]
    for pol in ROWS:
        cells = []
        for c in CASES:
            o, n = col(data[c], pol), col(data[c], pol, "presentations_per_day")
            cells += [f"{o.mean():.2f} (n={len(o)})" if len(o) else "-", f"{n.mean():.1f}" if len(n) else "-"]
        L.append(f"| {pol} | " + " | ".join(cells) + " |")
    tests = []
    for c in CASES:
        for x_, y_ in COMP:
            xs = {int(r["seed"]): float(r["overload_MWh"]) for r in data[c] if r["policy"] == x_}
            ys = {int(r["seed"]): float(r["overload_MWh"]) for r in data[c] if r["policy"] == y_}
            sd = sorted(set(xs) & set(ys))       # pair by seed
            x, y = np.array([xs[k] for k in sd]), np.array([ys[k] for k in sd])
            if len(x) != len(y) or not len(x):
                continue
            d = x - y
            p = wilcoxon(x, y).pvalue if np.any(np.abs(d) > 1e-9) else 1.0
            tests.append((c, x_, y_, d.mean(), (d < -1e-9).sum(), (d > 1e-9).sum(), p, len(sd)))
    adj = holm([t[6] for t in tests])
    L += ["", f"Holm over m = {len(tests)} comparisons.", "",
          "| System | Comparison | Mean diff | Better/worse | raw p | Holm p |", "|---|---|---:|---:|---:|---:|"]
    for t, h in zip(tests, adj):
        L.append(f"| {t[0]} | {t[1]} vs {t[2]} | {t[3]:+.2f} | {t[4]}/{t[5]} | {t[6]:.3g} | {h:.3g} |")
    # LaTeX body for paper 2, Table VI (tab:gen)
    NAMES = [("ED only", "ED only"), ("PSO reactive (1% margin)", "Base paper: PSO, reactive"),
             ("Reactive Immune-KS (1% margin)", "Paper 1: Immune-KS, reactive"),
             ("Paper 1 executor (Kalman, every step)", "Paper 1 Kalman executor, envelope, every step"),
             ("Kalman point forecast, every step", "Kalman point forecast, every step"),
             ("SHELM-triggered (15 min)", "Immune-KS + HLM, 15-min trigger"),
             ("Kalman point early dispatch (no learner, no alarm)", "Kalman early dispatch, no alarm"),
             ("Heart early dispatch", "Heart early dispatch (no learner)"),
             ("SHELM early dispatch", "Immune-KS + HLM, early dispatch"),
             (FULL, "\\textbf{Paper 2: + memory (full)}"), ("Oracle (actual next hour)", "Oracle (actual next hour)")]
    fmt = lambda v: "--" if v is None else (f"{v:.1f}" if v < 100 else f"{v:.0f}")
    T = []
    for pol, nm in NAMES:
        cells = []
        for c in CASES:
            o, n = col(data[c], pol), col(data[c], pol, "presentations_per_day")
            dg = "" if len(o) == N else "$^\\dagger$"
            cells += [(fmt(o.mean()) + dg) if len(o) else "--", f"{n.mean():.0f}" if len(n) else "--"]
        T.append(nm + " & " + " & ".join(cells) + " \\\\")
    T.append("\\midrule")
    SH = {"Reactive Immune-KS (1% margin)": "paper 1", "PSO reactive (1% margin)": "base paper",
          "Paper 1 executor (Kalman, every step)": "Kalman executor", "Kalman point forecast, every step": "Kalman point, every step",
          "SHELM-triggered (15 min)": "15-min trigger", "Heart early dispatch": "Heart early",
          "Kalman point early dispatch (no learner, no alarm)": "Kalman early"}
    for x_, y_ in COMP:
        cells = []
        for c in CASES:
            hit = [(t, h) for t, h in zip(tests, adj) if t[0] == c and t[1] == x_ and t[2] == y_]
            cells.append("\\multicolumn{2}{c}{" + (f"{hit[0][0][4]}/{hit[0][0][5]}, {hit[0][1]:.2g}" + ("" if hit[0][0][7] == N else "$^\\dagger$") if hit else "--") + "}")
        lhs = "Paper 2" if x_ == FULL else "HLM early"
        T.append(f"{lhs} vs {SH[y_]} & " + " & ".join(cells) + " \\\\")
    open(os.path.join(RES, f"table_vi_holm{a.tag}.tex"), "w").write("\n".join(T) + "\n")
    out = os.path.join(RES, f"table_vi_holm{a.tag}.md")
    open(out, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
