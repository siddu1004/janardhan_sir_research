"""SHELM v2 experiment (protocol: ../PROTOCOL_SHELM_V2.md).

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
CAL, TEST = list(range(230, 235)), list(range(330, 360))
BUDGETS, PRIMARY = (0.5, 1.0, 2.0), 1.0
V1 = dict(lr=0.005, epochs=80, patience=15)
V2 = dict(V1, mil=True)
MAIN = "SHELM v2 (MIL + per-line)"
BASES = ("Heart 1 h", "Heart multi-horizon + per-line", "SHELM v1")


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


def main(test):
    cal, tst = (CAL, TEST) if test else (VAL, VAL)
    ds = build_many(sorted(set(TRAIN + VAL + cal + tst)))
    nl = 41
    Ptr, st = pack(ds, TRAIN); Pva, _ = pack(ds, VAL, st)
    ev = sorted(set(cal + tst)); Pev, _ = pack(ds, ev, st)
    split = lambda S, P, seeds: {s: np.where(P["m"], S, 0)[i * nl:(i + 1) * nl].T for i, s in enumerate(seeds)}
    raw = lambda f: {s: np.where(mask(ds[s]), f(ds[s]), 0) for s in TRAIN + ev}
    h1 = raw(lambda d: d["X"][..., CI["L_heart"]])
    hm = raw(lambda d: d["X"][..., [CI[c] for c in HEART_CH]].max(-1))
    sc = {}
    for name, cfg in (("v1", V1), ("v2", V2)):
        model, _, _ = fit(Ptr, Pva, cfg, verbose=False)
        S = {**split(predict(model, tensors(Ptr))[0], Ptr, TRAIN), **split(predict(model, tensors(Pev))[0], Pev, ev)}
        sc[name] = S
        print("trained", name, flush=True)
    # method -> (scores, per-line allocator?)
    methods = {"Heart 1 h": (h1, False), "Heart multi-horizon": (hm, False),
               "Heart multi-horizon + per-line": (hm, True), "SHELM v1": (sc["v1"], False),
               "SHELM v1 + per-line": (sc["v1"], True), "SHELM v2 MIL (global)": (sc["v2"], False),
               MAIN: (sc["v2"], True)}
    cz = {}
    for s in tst:
        sim = simulate(BodyConfig(seed=s, days=DAYS), verbose=False)
        cz[s] = causes(ds[s], sim)
    rows = []
    for name, (S, per_line) in methods.items():
        if per_line:
            g, p = A.fit_path([(ds[s], S[s]) for s in TRAIN])
        for b in BUDGETS:
            if per_line:
                th = A.thresholds(g, p, A.calibrate_k(g, p, [(ds[s], S[s]) for s in cal], b))[None, :]
            else:
                th = E.calibrate([(ds[s], S[s]) for s in cal], b)
            for s in tst:
                r = E.event_metrics(ds[s], S[s], th)
                c = cause_metrics(ds[s], S[s], th, *cz[s])
                row = dict(method=name, seed=s, budget=b, recall=r["recall"], recall_any=r["recall_any"],
                           lead_all=r["lead_all"], lead_hit=r["lead_hit"], fa_day=r["fa_day"])
                for k in ("warnable", "rhythm", "heatwave", "topology"):
                    row[f"hit_{k}"], row[f"n_{k}"] = c.get(k, (0, 0))
                rows.append(row)
        print("scored", name, flush=True)
    tag = "test" if test else "dev"
    out = os.path.join(RES, f"shelm_v2_{tag}")
    with open(out + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    col = lambda m, k, b=PRIMARY: np.array([r[k] for r in rows if r["method"] == m and r["budget"] == b], float)
    pooled = lambda m, k, b=PRIMARY: col(m, f"hit_{k}", b).sum() / max(col(m, f"n_{k}", b).sum(), 1)
    L = [f"# SHELM v2 — {tag}: thresholds on seeds {cal[0]}-{cal[-1]}, scored on {tst[0]}-{tst[-1]} (n = {len(tst)})", "",
         "Synthetic IEEE 30-bus data (`body.py`, per-line ratings). Horizon 1 h. Per-line thresholds are fitted on "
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
    print(open(main(ap.parse_args().test)).read())
