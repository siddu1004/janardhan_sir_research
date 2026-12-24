"""Lymph node -> bone marrow priming signal (paper 2). Test seeds 400-429, SHELM v3 scores and 1 FA/day thresholds.

For every congestion onset (line l, step t0) that can be scored:
  primed  : SHELM alarmed on line l in [t0 - H, t0 - 1] (the lymph node sent the signal in time);
  lead    : minutes from the first such alarm to onset;
  severity: the bone marrow's class (Immune-KS `BoneMarrow.diagnose_severity`) computed twice,
            (a) predicted, from the heart forecast over all lines at the first alarm step, and
            (b) actual, from measured loadings at onset. Voltage is not part of this study (vmin set to 1.0).
Colony size = `BoneMarrow.dispense_colony` B-cell workers for the predicted class.
    python -m heartweb.shelm.priming case30 case57 case118
"""
from __future__ import annotations

import csv
import os
import sys

import numpy as np

from bone_marrow import BoneMarrow
from .data import build_many, cdir, ratings, H
from .features import CI, HEART_CH, mask

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
TEST = list(range(400, 430))
CLS = ["NORMAL", "MODERATE", "SEVERE", "VIRUS_EMERGENCY"]


def sev(bm, L, rate, nbus):
    over = np.maximum(L - 1.0, 0)
    n, mx, mw = int((L > 1.0).sum()), float(L.max()), float((over * rate).sum())
    c = bm.diagnose_severity(n, mx, mw, 1.0, 0.95)
    return c, bm.dispense_colony(nbus, 1, n, mx, mw, 1.0).bcell_workers


def run(case):
    from heartweb.body import grid_case
    nbus = len(grid_case(case)[0]["bus"])
    ds = build_many(TEST, case=case)
    rate = ratings(case)
    bm = BoneMarrow()
    rows = []
    for s in TEST:
        d = ds[s]; Z = np.load(os.path.join(cdir(case), f"v3_scores_seed{s}.npz"))
        A = (Z["S_shelm"] > Z["th_shelm"][None]) & mask(d)
        T = A.shape[0]; s0 = int(d["start"])
        Lnow = d["X"][..., CI["L_now"]]; Hm = d["X"][..., [CI[c] for c in HEART_CH]].max(-1)
        for l, t0, _ in d["ev"]:
            if t0 - H < s0 or t0 >= T - H:
                continue
            w = A[t0 - H:t0, l]
            act, _ = sev(bm, Lnow[t0], rate, nbus)
            if w.any():
                ta = t0 - H + int(np.argmax(w))
                pred, cells = sev(bm, Hm[ta], rate, nbus)
                rows.append(dict(case=case, seed=s, primed=1, lead_min=(t0 - ta) * 15, pred=pred, actual=act, cells=cells))
            else:
                rows.append(dict(case=case, seed=s, primed=0, lead_min=0, pred="", actual=act, cells=0))
    return rows


def main(cases):
    allr, L = [], ["# Lymph node -> bone marrow priming (SHELM v3, 1 FA/day, test seeds 400-429)", "",
                   "Primed = SHELM alarm on the right line 15-60 min before onset. Severity = Immune-KS bone-marrow class; "
                   "predicted from the heart forecast at the first alarm, actual from measured loading at onset.", "",
                   "| Case | Onsets | Primed | Lead if primed (min) | Class exact | Under-provisioned | Over-provisioned | Mean B-cells dispensed |",
                   "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in cases:
        r = run(c); allr += r
        p = [x for x in r if x["primed"]]
        rk = lambda x: CLS.index(x)
        ex = np.mean([x["pred"] == x["actual"] for x in p]); un = np.mean([rk(x["pred"]) < rk(x["actual"]) for x in p])
        ov = np.mean([rk(x["pred"]) > rk(x["actual"]) for x in p])
        L.append(f"| {c} | {len(r)} | {len(p) / len(r):.3f} | {np.mean([x['lead_min'] for x in p]):.1f} | {ex:.3f} | {un:.3f} | {ov:.3f} | "
                 f"{np.mean([x['cells'] for x in p]):.1f} |")
        L += ["", f"{c} confusion (rows predicted, columns actual):", "", "| pred \\ actual | " + " | ".join(CLS) + " |", "|---|" + "---:|" * 4]
        for a in CLS:
            L.append(f"| {a} | " + " | ".join(str(sum(1 for x in p if x['pred'] == a and x['actual'] == b)) for b in CLS) + " |")
        L.append("")
        print(L[-8 - len(CLS)] if False else "done " + c, flush=True)
    with open(os.path.join(RES, "priming.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(allr[0])); w.writeheader(); w.writerows(allr)
    with open(os.path.join(RES, "priming.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1:] or ["case30", "case57", "case118"])
