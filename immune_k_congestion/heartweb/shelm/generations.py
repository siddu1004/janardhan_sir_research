"""Three generations in one closed loop (Run 3 conditions: ramp limits, 1% margin, seeds 410-419, 7 days):

  Base paper   PSO redispatch, reactive (after an overload is seen)
  Paper 1      Immune-KS, reactive
  Paper 2      Immune-KS + lymph node (SHELM early dispatch + dendritic memory)

Runs the PSO policy (closed_loop3.EXTRA) and merges it with results/closed_loop_run3_{case}{tag}.csv.
  python -m heartweb.shelm.generations case30 [--ramp 0.075] [--tag ""] [--procs 2] [--merge-only]
"""
from __future__ import annotations

import argparse
import csv
import os
from multiprocessing import Pool

import numpy as np
from scipy.stats import wilcoxon

from .closed_loop3 import run_cached, EXTRA, RES, RAMP

GEN = [("ED only (no control)", "ED only"),
       ("Base paper: PSO, reactive", "PSO reactive (1% margin)"),
       ("Paper 1: Immune-KS, reactive", "Reactive Immune-KS (1% margin)"),
       ("Paper 2: Immune-KS + HLM lymph node (early dispatch + memory)", "SHELM early dispatch + memory"),
       ("Oracle (actual next hour)", "Oracle (actual next hour)")]


def read(path):
    with open(path) as fh:
        return list(csv.DictReader(fh))


def table(case, tag=""):
    rows = read(os.path.join(RES, f"closed_loop_run3_{case}{tag}.csv")) + \
        read(os.path.join(RES, f"generations_{case}{tag}.csv"))
    col = lambda p, k: np.array([float(r[k]) for r in sorted(rows, key=lambda r: int(r["seed"])) if r["policy"] == p])
    seeds = sorted({int(r["seed"]) for r in rows})
    L = [f"# Three generations — {case}{tag}: base paper (PSO) vs paper 1 (Immune-KS) vs paper 2 (+ lymph node)", "",
         f"Closed loop Run 3 conditions (ramp-limited redispatch, 1% margin, do-no-harm), seeds {seeds[0]}-{seeds[-1]} "
         f"(n = {len(seeds)}), last 7 days. Synthetic data.", "",
         "| Generation | Overload energy (MWh / 7 d) | Reduction vs ED | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | "
         "Solver calls / day |", "|---|---:|---:|---:|---:|---:|"]
    base = col("ED only", "overload_MWh").mean()
    for name, p in GEN:
        o = col(p, "overload_MWh")
        L.append(f"| {name} | {o.mean():.2f} +/- {o.std(ddof=1):.2f} | {(1 - o.mean() / base) * 100:.1f}% | "
                 f"{col(p, 'overload_line_steps').mean():.1f} | {col(p, 'extra_cost').mean():.1f} | "
                 f"{col(p, 'presentations_per_day').mean():.1f} |")
    L += ["", "| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |", "|---|---:|---:|---:|"]
    comparisons = dict.fromkeys([(GEN[2][1], GEN[1][1]), (GEN[3][1], GEN[2][1]), (GEN[3][1], GEN[1][1])])
    for a, b in comparisons:
        x, y = col(a, "overload_MWh"), col(b, "overload_MWh")
        d = x - y
        p = wilcoxon(x, y).pvalue if np.any(np.abs(d) > 1e-9) else 1.0
        L.append(f"| {a} vs {b} | {d.mean():+.2f} | {(d < -1e-9).sum()} / {(d > 1e-9).sum()} | {p:.3g} |")
    out = os.path.join(RES, f"generations_{case}{tag}.md")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--seeds", default="410-419")
    ap.add_argument("--ramp", type=float, default=RAMP)
    ap.add_argument("--tag", default="")
    ap.add_argument("--procs", type=int, default=2)
    ap.add_argument("--merge-only", action="store_true")
    a = ap.parse_args()
    if not a.merge_only:
        lo, hi = map(int, a.seeds.split("-"))
        jobs = [(a.case, s, p, a.ramp) for s in range(lo, hi + 1) for p in EXTRA]
        with Pool(a.procs) as pool:
            rows = pool.map(run_cached, jobs, chunksize=1)
        with open(os.path.join(RES, f"generations_{a.case}{a.tag}.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    if os.path.exists(os.path.join(RES, f"closed_loop_run3_{a.case}{a.tag}.csv")):
        table(a.case, a.tag)


if __name__ == "__main__":
    main()
