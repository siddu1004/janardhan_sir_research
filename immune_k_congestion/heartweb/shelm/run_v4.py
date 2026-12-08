"""SHELM v4 test (PROTOCOL_SHELM_V4.md): blend of SHELM v3 and gradient-boosted trees.
    python -m heartweb.shelm.run_v4 case30
"""
from __future__ import annotations

import csv
import os
import sys

import numpy as np
from scipy.stats import wilcoxon

from .data import build_many
from .features import pack, CI, mask, HEART_CH
from .train import fit, predict, tensors
from .run_v3 import TRAIN, VAL, CAL, V3, RES
from .dev4 import lymph_scores
from . import evaluate as E, allocate as A

TEST = list(range(430, 450))
MAIN = "SHELM v4 (SHELM + trees)"


def main(case):
    ds = build_many(sorted(set(TRAIN + VAL + CAL + TEST)), case=case, procs=2)
    nl = ds[TRAIN[0]]["X"].shape[1]
    ev = CAL + TEST
    split = lambda S, P, seeds: {s: np.where(P["m"], S, 0)[i * nl:(i + 1) * nl].T for i, s in enumerate(seeds)}
    Ptr, st = pack(ds, TRAIN, case=case); Pva, _ = pack(ds, VAL, st, case=case)
    model, _, _ = fit(Ptr, Pva, V3, verbose=False)
    Sh = split(predict(model, tensors(Ptr))[0], Ptr, TRAIN); del Ptr, Pva
    for i in range(0, len(ev), 5):
        ch = ev[i:i + 5]; Pc, _ = pack(ds, ch, st, case=case); Sh.update(split(predict(model, tensors(Pc))[0], Pc, ch)); del Pc
    print("SHELM scored", flush=True)
    Lg, _ = lymph_scores(ds, case, TRAIN, ev)
    print("trees scored", flush=True)
    lt = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    a = np.concatenate([Sh[s][mask(ds[s])] for s in TRAIN]); b = lt(np.concatenate([Lg[s][mask(ds[s])] for s in TRAIN]))
    Mx = {s: np.where(mask(ds[s]), 0.5 * (Sh[s] - a.mean()) / a.std() + 0.5 * (lt(Lg[s]) - b.mean()) / b.std(), -1e9)
          for s in TRAIN + ev}
    raw = lambda f: {s: np.where(mask(ds[s]), f(ds[s]), 0) for s in TRAIN + ev}
    methods = {"Heart 1 h": (raw(lambda d: d["X"][..., CI["L_heart"]]), False),
               "Heart multi-horizon + per-line": (raw(lambda d: d["X"][..., [CI[c] for c in HEART_CH]].max(-1)), True),
               "SHELM v3 (per-line)": (Sh, True), "Trees (per-line)": (Lg, True), MAIN: (Mx, True)}
    rows, matched = [], []
    for name, (S, per_line) in methods.items():
        if per_line:
            g, p = A.fit_path([(ds[s], S[s]) for s in TRAIN])
            th = A.thresholds(g, p, A.calibrate_k(g, p, [(ds[s], S[s]) for s in CAL], 1.0))[None, :]
        else:
            th = E.calibrate([(ds[s], S[s]) for s in CAL], 1.0)
        for s in TEST:
            r = E.event_metrics(ds[s], S[s], th)
            rows.append(dict(case=case, method=name, seed=s, recall=r["recall"], recall_any=r["recall_any"],
                             lead_all=r["lead_all"], fa_day=r["fa_day"]))
        # post hoc, not a criterion: thresholds set on the test seeds themselves to exactly 1 FA/day (matched alarms)
        if per_line:
            thm = A.thresholds(g, p, A.calibrate_k(g, p, [(ds[s], S[s]) for s in TEST], 1.0))[None, :]
        else:
            thm = E.calibrate([(ds[s], S[s]) for s in TEST], 1.0)
        for s in TEST:
            r = E.event_metrics(ds[s], S[s], thm)
            matched.append(dict(case=case, method=name, seed=s, recall=r["recall"], fa_day=r["fa_day"]))
    out = os.path.join(RES, f"shelm_v4_{case}_test")
    with open(out + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    col = lambda m, k: np.array([r[k] for r in rows if r["method"] == m], float)
    L = [f"# SHELM v4 — {case}, test seeds 430-449 (n = 20), 1 FA/day, calibration 240-249", "",
         "| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) |", "|---|---:|---:|---:|---:|"]
    for m in methods:
        L.append(f"| {m} | {col(m, 'recall').mean():.3f} +/- {col(m, 'recall').std():.3f} | {col(m, 'recall_any').mean():.3f} | "
                 f"{col(m, 'lead_all').mean():.1f} | {col(m, 'fa_day').mean():.2f} |")
    ps = {m: wilcoxon(col(MAIN, "recall"), col(m, "recall")).pvalue for m in ("SHELM v3 (per-line)", "Heart multi-horizon + per-line")}
    k = sorted(ps, key=ps.get); hp, mx = {}, 0.0
    for i, m in enumerate(k):
        mx = max(mx, min(1.0, (len(k) - i) * ps[m])); hp[m] = mx
    L += ["", "| v4 vs | Mean diff | Better / worse | Holm p |", "|---|---:|---:|---:|"]
    for m in ps:
        d = col(MAIN, "recall") - col(m, "recall")
        L.append(f"| {m} | {d.mean():+.3f} | {(d > 0).sum()} / {(d < 0).sum()} | {hp[m]:.3g} |")
    with open(out + "_matched.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(matched[0])); w.writeheader(); w.writerows(matched)
    cm = lambda m, k: np.array([r[k] for r in matched if r["method"] == m], float)
    L += ["", "Post hoc (not a criterion): thresholds set on the test seeds to exactly 1 FA/day pooled, so every method "
          "spends the same alarms.", "", "| Method | Recall at matched 1 FA/day | FA/day |", "|---|---:|---:|"]
    for m in methods:
        L.append(f"| {m} | {cm(m, 'recall').mean():.3f} | {cm(m, 'fa_day').mean():.2f} |")
    d = cm(MAIN, "recall") - cm("SHELM v3 (per-line)", "recall")
    L.append(f"\nv4 - v3 at matched alarms: {d.mean():+.3f}, {(d > 0).sum()}/{(d < 0).sum()} seeds, "
             f"p {wilcoxon(cm(MAIN, 'recall'), cm('SHELM v3 (per-line)', 'recall')).pvalue:.3g}")
    open(out + ".md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
