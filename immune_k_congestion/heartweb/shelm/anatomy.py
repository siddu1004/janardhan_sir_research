"""Prediction anatomy: where warnings come from and why episodes are missed.

    python -m heartweb.shelm.anatomy SEEDS...      (uses the Heart 1 h score and its 1 FA/day threshold)

Per episode, the cause at onset: topology change in [onset-H, onset] (trip/outage, not warnable from load),
heatwave / demand spike active, or none (rhythm). Per horizon: heart loading forecast error.
"""
from __future__ import annotations

import sys
from collections import Counter

import numpy as np

from heartweb.body import BodyConfig, simulate
from .data import build_many, H, DAYS
from .features import CI, mask, HEART_CH
from . import evaluate as E


def causes(d, sim):
    T = d["X"].shape[0]
    kind = np.full(T, "rhythm", object)
    for e in sim["_events"]:
        if e.kind in ("heatwave", "demand_spike"):
            kind[e.start:e.end + 1] = e.kind
    topo = d["X"][:, 0, CI["topo_any"]] > 0
    tchg = np.zeros(T, bool)
    tchg[1:] = topo[1:] != topo[:-1]
    tchg |= np.r_[False, (d["line_out"][1:] != d["line_out"][:-1]).any(1)]
    return kind, tchg


def run(seeds):
    ds = build_many(seeds)
    sc = {s: np.where(mask(ds[s]), ds[s]["X"][..., CI["L_heart"]], 0) for s in seeds}
    th = E.calibrate([(ds[s], sc[s]) for s in seeds], 1.0)
    out = {"hit": Counter(), "miss": Counter()}
    near, err = [], {c: [] for c in HEART_CH}
    for s in seeds:
        d = ds[s]
        sim = simulate(BodyConfig(seed=s, days=DAYS), verbose=False)
        kind, tchg = causes(d, sim)
        A = E.alarms(d, sc[s], th)
        T = A.shape[0]
        for l, t0, _ in d["ev"]:
            if t0 - H < int(d["start"]) or t0 >= T - H:
                continue
            c = "topology" if tchg[t0 - H:t0 + 1].any() else kind[t0]
            hit = A[t0 - H:t0, l].any()
            out["hit" if hit else "miss"][c] += 1
            if not hit and c != "topology":
                near.append(sc[s][t0 - H:t0, l].max() - th)
        m = mask(d)
        Ln = d["X"][..., CI["L_now"]]
        for h, c in enumerate(HEART_CH, 1):
            f = d["X"][:-h, :, CI[c]]
            a = Ln[h:]
            mm = m[:-h] & (a > 0.5)                       # lines that are loaded enough to matter
            err[c].append(np.abs(f - a)[mm])
    print(f"Heart 1 h, threshold {th:.3f} (1 FA/day on these seeds)")
    print("| Cause at onset | Episodes | Warned | Recall |\n|---|---:|---:|---:|")
    for c in sorted(set(out["hit"]) | set(out["miss"])):
        n = out["hit"][c] + out["miss"][c]
        print(f"| {c} | {n} | {out['hit'][c]} | {out['hit'][c] / n:.3f} |")
    n_all = sum(out["hit"].values()) + sum(out["miss"].values())
    n_w = n_all - out["hit"]["topology"] - out["miss"]["topology"]
    print(f"All: {sum(out['hit'].values()) / n_all:.3f}; warnable (no topology change): "
          f"{(sum(out['hit'].values()) - out['hit']['topology']) / n_w:.3f}")
    q = np.quantile(near, [0.25, 0.5, 0.75])
    print(f"Missed warnable episodes, best score minus threshold (quartiles): {q.round(3)}")
    print("| Horizon | Loading forecast MAE (lines loaded > 0.5) |\n|---|---:|")
    for h, c in enumerate(HEART_CH, 1):
        print(f"| {15 * h} min | {np.concatenate(err[c]).mean():.4f} |")


if __name__ == "__main__":
    run([int(x) for x in sys.argv[1:]] or list(range(220, 225)))
