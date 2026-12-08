"""Pre-declared Web co-stimulation evaluation (see PROTOCOL_WEB_COSTIM.md).

Leave-one-seed-out over a seed set, three modes on identical packets:
Unweighted, Persistence-weighted (leak-fixed), Co-stimulation (new).

    python -m heartweb.web_costim_eval --dev     # seeds 0-4 (already seen)
    python -m heartweb.web_costim_eval --test    # fresh seeds 10-29
"""
import argparse
import csv
import os
from multiprocessing import Pool

import numpy as np
from scipy.stats import wilcoxon

from loadflow_nr import load_case30
from heartweb.body import BodyConfig, simulate
from heartweb.web import (DIM, HolographicWeb, _eval_packets, _score_predictions,
                          build_graph_basis)

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = {
    "Unweighted": dict(use_persistence_weight=False, use_costim=False),
    "Persistence-weighted": dict(use_persistence_weight=True, use_costim=False),
    "Co-stimulation": dict(use_persistence_weight=True, use_costim=True),
}
KEYS = ("auroc_real_vs_wind", "wind_false_real_rate", "acc_real", "acc_all")


def _packets(seed: int, days: int):
    basis = build_graph_basis(load_case30(), dim=DIM)
    sim = simulate(BodyConfig(seed=seed, days=days), verbose=False)
    return seed, _eval_packets(sim, sim["_events"], basis)


def run(seeds, days, tag):
    with Pool(min(8, len(seeds))) as pool:
        pk = dict(pool.starmap(_packets, [(s, days) for s in seeds]))
    rows = []
    for name, kw in MODES.items():
        for test in seeds:
            web = HolographicWeb(dim=DIM, **kw)
            for tr in seeds:
                if tr == test:
                    continue
                for ev, p in pk[tr]:
                    web.write(p, ev.kind, duration_steps=max(1, ev.end - ev.start), is_real=ev.real)
            yt, yp, rt, rp = [], [], [], []
            for ev, p in pk[test]:
                r = web.query(p)
                yt.append(ev.kind); yp.append(r.kind)
                rt.append(1 if ev.real else 0); rp.append(r.real_prob)
            row = _score_predictions(test, f"loso_{tag}", kw["use_persistence_weight"], web, yt, yp, rt, rp)
            row["mode"] = name
            rows.append(row)

    out = os.path.join(HERE, "results", f"web_costim_{tag}")
    with open(out + ".csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    def col(mode, key):
        return np.array([r[key] for r in rows if r["mode"] == mode], dtype=float)

    L = [f"# Web co-stimulation evaluation — {tag} seeds {seeds[0]}..{seeds[-1]} (n = {len(seeds)}, leave-one-seed-out)",
         "", "Protocol and parameters fixed in `PROTOCOL_WEB_COSTIM.md` before the test run. Synthetic IEEE 30-bus data (`body.py`). "
         "Oracle event segmentation (classification of known events).", "",
         "| Mode | Real-vs-Wind AUROC | Wind false-real rate | Real-event acc | All-class acc |",
         "|---|---:|---:|---:|---:|"]
    for m in MODES:
        L.append("| " + m + " | " + " | ".join(f"{np.nanmean(col(m, k)):.3f} +/- {np.nanstd(col(m, k)):.3f}" for k in KEYS) + " |")
    L += ["", "Paired two-sided Wilcoxon over folds, Co-stimulation vs each old mode (better / worse folds):", "",
          "| Comparison | " + " | ".join(KEYS) + " |", "|---|" + "---:|" * len(KEYS)]
    for base in ("Unweighted", "Persistence-weighted"):
        cells = []
        for k in KEYS:
            a, b = col("Co-stimulation", k), col(base, k)
            d = a - b
            better = int(np.sum(d < 0)) if k == "wind_false_real_rate" else int(np.sum(d > 0))
            worse = int(np.sum(d > 0)) if k == "wind_false_real_rate" else int(np.sum(d < 0))
            try:
                p = wilcoxon(a, b).pvalue if np.any(d != 0) else 1.0
            except ValueError:
                p = float("nan")
            cells.append(f"{np.nanmean(d):+.3f} ({better}/{worse}, p = {p:.3g})")
        L.append(f"| Co-stim vs {base} | " + " | ".join(cells) + " |")
    with open(out + ".md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return out + ".md"


# ----------------------------------------------------------------------------- Run 2
RUN2_MODES = ("Unweighted", "Co-stimulation")
GRID = np.round(np.arange(0.05, 0.951, 0.05), 2)


def _loso_raw(seeds, days, mode):
    """Per fold: (true kind, true real, real_prob, best real class) for every queried event."""
    with Pool(min(8, len(seeds))) as pool:
        pk = dict(pool.starmap(_packets, [(s, days) for s in seeds]))
    folds = {}
    for test in seeds:
        web = HolographicWeb(dim=DIM, **MODES[mode])
        for tr in seeds:
            if tr != test:
                for ev, p in pk[tr]:
                    web.write(p, ev.kind, duration_steps=max(1, ev.end - ev.start), is_real=ev.real)
        out = []
        for ev, p in pk[test]:
            r = web.query(p)
            out.append((ev.kind, int(ev.real), r.real_prob, r.best_real_kind))
        folds[test] = out
    return folds


def _metrics(events, theta):
    kt = np.array([e[0] for e in events]); rt = np.array([e[1] for e in events])
    rp = np.array([e[2] for e in events]); br = np.array([e[3] for e in events])
    gate = rp >= theta
    label = np.where(gate, br, "wind")
    real = rt == 1
    return {
        "acc_all": float(np.mean(label == kt)),
        "wind_false_real_rate": float(np.mean(gate[~real])) if np.any(~real) else float("nan"),
        "real_recall": float(np.mean(gate[real])) if np.any(real) else float("nan"),
        "acc_real_type": float(np.mean(br[real] == kt[real])) if np.any(real) else float("nan"),
        "auroc": _auroc(rt, rp),
    }


def _auroc(y, s):
    from heartweb.web import _binary_auroc
    return float(_binary_auroc(np.asarray(y), np.asarray(s)))


def run2(days=30):
    calib, test = list(range(100, 105)), list(range(30, 50))
    theta, rows = {}, []
    for m in RUN2_MODES:
        pooled = [e for f in _loso_raw(calib, days, m).values() for e in f]
        J = [_metrics(pooled, th)["real_recall"] - _metrics(pooled, th)["wind_false_real_rate"] for th in GRID]
        theta[m] = float(GRID[int(np.argmax(J))])
        for sd, ev in _loso_raw(test, days, m).items():
            rows.append({"mode": m, "seed": sd, "theta": theta[m], **_metrics(ev, theta[m])})
    out = os.path.join(HERE, "results", "web_costim_run2")
    with open(out + ".csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    K = ("acc_all", "wind_false_real_rate", "real_recall", "acc_real_type", "auroc")
    col = lambda m, k: np.array([r[k] for r in rows if r["mode"] == m], dtype=float)
    L = ["# Web Run 2 — consistent label + threshold from calibration seeds 100-104; test seeds 30-49 (n = 20, LOSO)", "",
         "Declared in `PROTOCOL_WEB_COSTIM.md` before these seeds were run. Synthetic IEEE 30-bus data; oracle event segmentation.", "",
         "| Mode | θ | All-class acc | Wind false-real | Real recall | Real-type acc | AUROC |", "|---|---:|---:|---:|---:|---:|---:|"]
    for m in RUN2_MODES:
        L.append(f"| {m} | {theta[m]:.2f} | " + " | ".join(f"{np.nanmean(col(m, k)):.3f} +/- {np.nanstd(col(m, k)):.3f}" for k in K) + " |")
    cells = []
    for k in K:
        a, b = col("Co-stimulation", k), col("Unweighted", k)
        d = a - b; lower_better = k == "wind_false_real_rate"
        bt, wt = int(np.sum(d < 0 if lower_better else d > 0)), int(np.sum(d > 0 if lower_better else d < 0))
        p = wilcoxon(a, b).pvalue if np.any(d != 0) else 1.0
        cells.append(f"{np.nanmean(d):+.3f} ({bt}/{wt}, p = {p:.3g})")
    L += ["", "| Co-stim vs Unweighted | " + " | ".join(K) + " |", "|---|" + "---:|" * len(K), "| paired Wilcoxon (better/worse folds) | " + " | ".join(cells) + " |"]
    with open(out + ".md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return out + ".md"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dev", action="store_true")
    g.add_argument("--test", action="store_true")
    g.add_argument("--run2", action="store_true")
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    if a.run2:
        md = run2(a.days)
    else:
        seeds = list(range(0, 5)) if a.dev else list(range(10, 30))
        md = run(seeds, a.days, "dev" if a.dev else "test")
    print(open(md, encoding="utf-8").read())
