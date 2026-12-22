"""SHELM v3 experiment across IEEE 30/57/118 (protocol: ../PROTOCOL_SHELM_V3.md). Derived from run_v2.py.

v2 = SHELM v1 architecture + episode-level (multiple-instance) loss + per-line alarm-budget allocator.
    python -m heartweb.shelm.run_v2 --dev    # thresholds on 220-224, scored on 220-224 (in-sample)
    python -m heartweb.shelm.run_v2 --test   # calibration 230-234, fresh test 330-359
"""
from __future__ import annotations

import argparse
import csv
import os
from collections import defaultdict

import numpy as np
from scipy.stats import wilcoxon

from heartweb.body import BodyConfig, simulate
from .data import build_many, H, DAYS
from .features import pack, CI, mask, HEART_CH
from .train import fit, predict, tensors
from . import evaluate as E, allocate as A
from .anatomy import causes

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
TRAIN, VAL = list(range(200, 220)), list(range(220, 225))
CAL, TEST = list(range(240, 250)), list(range(400, 430))
BUDGETS, PRIMARY = (0.5, 1.0, 2.0), 1.0
V1 = dict(lr=0.005, epochs=80, patience=15)
V2 = dict(V1, mil=True)
V3 = dict(V2)                     # set from the dev sweep, see protocol
V3_NBR, V3_ENS = False, 1
MAIN = "SHELM v3 (MIL + per-line, 10 calibration seeds)"
BASES = ("Loading now", "Heart 1 h", "Heart multi-horizon + per-line")


def cause_metrics(d, S, theta, kind, tchg):
    Al = E.alarms(d, S, theta)
    T = Al.shape[0]
    hit = defaultdict(list)
    for l, t0, _ in d["ev"]:
        if t0 - H < int(d["start"]) or t0 >= T - H:
            continue
        c = "topology" if tchg[t0 - H:t0 + 1].any() else ("heatwave" if kind[t0] == "heatwave" else "rhythm")
        h = Al[t0 - H:t0, l].any()
        hit[c].append(h)
        if c != "topology":
            hit["warnable"].append(h)
    return {k: (np.sum(v), len(v)) for k, v in hit.items()}


def main(test, case="case30", real=False, recal=False):
    cal, tst = (CAL, TEST) if test else (VAL, VAL)
    if recal:     # thresholds recalibrated on real-load seeds 510-519 (disjoint from the real-load test seeds)
        real, cal = True, list(range(510, 520))
    if real:      # trained and calibrated on synthetic seeds; tested on real-load seeds (body.REAL_SEED0 = 500)
        tst = list(range(500, 510))
    ds = build_many(sorted(set(TRAIN + VAL + cal + tst)), case=case)
    nl = ds[TRAIN[0]]["X"].shape[1]
    ev = sorted(set(cal + tst))
    split = lambda S, P, seeds: {s: np.where(P["m"], S, 0)[i * nl:(i + 1) * nl].T for i, s in enumerate(seeds)}
    raw = lambda f: {s: np.where(mask(ds[s]), f(ds[s]), 0) for s in TRAIN + ev}
    h1 = raw(lambda d: d["X"][..., CI["L_heart"]])
    hm = raw(lambda d: d["X"][..., [CI[c] for c in HEART_CH]].max(-1))
    Ptr, st = pack(ds, TRAIN, case=case); Pva, _ = pack(ds, VAL, st, case=case)
    model, best, sec = fit(Ptr, Pva, V3, verbose=False)
    S = split(predict(model, tensors(Ptr))[0], Ptr, TRAIN)
    del Ptr, Pva
    for i in range(0, len(ev), 5):                       # score held-out seeds in chunks (118-bus memory)
        ch = ev[i:i + 5]
        Pc, _ = pack(ds, ch, st, case=case)
        S.update(split(predict(model, tensors(Pc))[0], Pc, ch))
        del Pc
    print(f"trained SHELM on {case}: val AP {best:.3f}, {sec:.0f}s", flush=True)
    # method -> (scores, per-line allocator?, calibration seeds)
    methods = {"Loading now": (raw(lambda d: d["X"][..., CI["L_now"]]), False, cal),
               "Heart 1 h": (h1, False, cal), "Heart multi-horizon": (hm, False, cal),
               "Heart multi-horizon + per-line": (hm, True, cal),
               "SHELM (global)": (S, False, cal),
               "SHELM per-line, 5 calibration seeds (v2 rule)": (S, True, cal[:5]),
               MAIN: (S, True, cal)}
    thr = {}
    cz = {}
    for s in tst:
        sim = simulate(BodyConfig(seed=s, days=DAYS, case=case), verbose=False)
        cz[s] = causes(ds[s], sim)
    rows = []
    for name, (S, per_line, cal) in methods.items():
        if per_line:
            g, p = A.fit_path([(ds[s], S[s]) for s in TRAIN])
        for b in BUDGETS:
            if per_line:
                th = A.thresholds(g, p, A.calibrate_k(g, p, [(ds[s], S[s]) for s in cal], b))[None, :]
            else:
                th = E.calibrate([(ds[s], S[s]) for s in cal], b)
            thr[(name, b)] = np.broadcast_to(np.asarray(th, float).reshape(1, -1), (1, nl))[0].copy()
            for s in tst:
                r = E.event_metrics(ds[s], S[s], th)
                c = cause_metrics(ds[s], S[s], th, *cz[s])
                row = dict(method=name, seed=s, budget=b, recall=r["recall"], recall_any=r["recall_any"],
                           lead_all=r["lead_all"], lead_hit=r["lead_hit"], fa_day=r["fa_day"])
                for k in ("warnable", "rhythm", "heatwave", "topology"):
                    row[f"hit_{k}"], row[f"n_{k}"] = c.get(k, (0, 0))
                rows.append(row)
        print("scored", name, flush=True)
    tag = ("test" if test else "dev") + ("_real" if real else "") + ("_recal" if recal else "")
    if test:      # scores and 1 FA/day thresholds for the closed-loop study
        from .data import cdir
        for s in tst:
            np.savez_compressed(os.path.join(cdir(case), ("v3recal" if recal else "v3") + f"_scores_seed{s}.npz"),
                                S_heart=hm[s], th_heart=thr[("Heart multi-horizon + per-line", PRIMARY)],
                                S_shelm=methods[MAIN][0][s], th_shelm=thr[(MAIN, PRIMARY)])
    out = os.path.join(RES, f"shelm_v3_{case}_{tag}")
    with open(out + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    col = lambda m, k, b=PRIMARY: np.array([r[k] for r in rows if r["method"] == m and r["budget"] == b], float)
    pooled = lambda m, k, b=PRIMARY: col(m, f"hit_{k}", b).sum() / max(col(m, f"n_{k}", b).sum(), 1)
    L = [f"# SHELM v3 — {case}, {tag}: thresholds on seeds {cal[0]}-{cal[-1]}, scored on {tst[0]}-{tst[-1]} (n = {len(tst)})", "",
         f"Synthetic {case} data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on "
         "training seeds 200-219 and moved along one path to the budget on the calibration seeds.", "",
         f"## Budget {PRIMARY} false alarm/day", "",
         "| Method | Recall (right line) | Any line | Lead, misses = 0 (min) | FA/day (test) | Warnable* | Rhythm | Heatwave | Topology |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m in methods:
        L.append(f"| {m} | {np.mean(col(m, 'recall')):.3f} +/- {np.std(col(m, 'recall')):.3f} | {np.mean(col(m, 'recall_any')):.3f} | "
                 f"{np.mean(col(m, 'lead_all')):.1f} | {np.mean(col(m, 'fa_day')):.2f} | " +
                 " | ".join(f"{pooled(m, k):.3f}" for k in ("warnable", "rhythm", "heatwave", "topology")) + " |")
    n = {k: int(col(MAIN, f"n_{k}").sum()) for k in ("warnable", "rhythm", "heatwave", "topology")}
    L += ["", f"*Pooled over seeds. Episodes: rhythm {n['rhythm']}, heatwave {n['heatwave']}, topology {n['topology']} "
          "(trip/outage within the warning window: not predictable from load). Warnable = rhythm + heatwave.", "",
          "## Recall (right line) by budget", "", "| Method | " + " | ".join(f"{b} FA/day" for b in BUDGETS) + " |",
          "|---|" + "---:|" * len(BUDGETS)]
    for m in methods:
        L.append(f"| {m} | " + " | ".join(f"{np.mean(col(m, 'recall', b)):.3f} (FA {np.mean(col(m, 'fa_day', b)):.2f})" for b in BUDGETS) + " |")
    if len(tst) >= 6:
        L += ["", f"## {MAIN} vs each, recall at {PRIMARY} FA/day (paired Wilcoxon; Holm over {', '.join(BASES)})", "",
              "| Comparison | Mean diff | Better / worse | p | Holm p |", "|---|---:|---:|---:|---:|"]
        ps = {}
        for m in methods:
            if m != MAIN:
                a, b = col(MAIN, "recall"), col(m, "recall")
                ps[m] = (a - b, wilcoxon(a, b).pvalue if np.any(a != b) else 1.0)
        prim = sorted(BASES, key=lambda m: ps[m][1]); holm, mx = {}, 0.0
        for i, m in enumerate(prim):
            mx = max(mx, min(1.0, (len(prim) - i) * ps[m][1])); holm[m] = mx
        for m, (d, p) in ps.items():
            L.append(f"| vs {m} | {d.mean():+.3f} | {(d > 0).sum()} / {(d < 0).sum()} | {p:.3g} | "
                     + (f"{holm[m]:.3g}" if m in holm else "—") + " |")
    with open(out + ".md", "w") as fh:
        fh.write("\n".join(L) + "\n")
    return out + ".md"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dev", action="store_true"); g.add_argument("--test", action="store_true")
    ap.add_argument("--case", default="case30")
    ap.add_argument("--real", action="store_true", help="test on real-load seeds 500-509 (England & Wales demand)")
    ap.add_argument("--recal", action="store_true", help="with --real: set thresholds on real-load seeds 510-519")
    a = ap.parse_args()
    print(open(main(a.test, a.case, a.real, a.recal)).read())
