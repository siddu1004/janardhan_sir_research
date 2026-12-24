"""SHELM v1 experiment runner (protocol: ../PROTOCOL_SHELM.md).

    python -m heartweb.shelm.run --dev     # train 200-219, report on validation seeds 220-224
    python -m heartweb.shelm.run --test    # + calibrate on 225-229, test on fresh seeds 300-329
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import time

import numpy as np
from scipy.stats import wilcoxon
from sklearn.linear_model import LogisticRegression

from .data import build_many, H
from .features import pack, CI, mask, HEART_CH
from .train import fit, predict, tensors
from .evaluate import event_metrics, calibrate, step_ap

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
TRAIN, VAL, CAL, TEST = list(range(200, 220)), list(range(220, 225)), list(range(225, 230)), list(range(300, 330))
BUDGETS = (0.5, 1.0, 2.0)
PRIMARY = 1.0
SHELM_CFG = dict(lr=0.005, epochs=80, patience=15)          # fixed from dev sweep (see protocol)

# name -> (kind, config). kind: "raw" uses a channel, "lr" logistic, "torch" a trained model
METHODS = {
    "Loading now": ("raw", "L_now"),
    "Heart (rhythm+drift)": ("raw", "L_heart"),
    "Heart multi-horizon": ("raw", "HEART_MAX"),
    "Logistic (lags)": ("lr", None),
    "GRU": ("torch", dict(kind="gru", epochs=40, patience=8)),
    "SHELM": ("torch", SHELM_CFG),
    "SHELM - gate": ("torch", dict(SHELM_CFG, use_gate=False)),
    "SHELM - fractional": ("torch", dict(SHELM_CFG, use_frac=False)),
    "SHELM - phasor": ("torch", dict(SHELM_CFG, use_phasor=False)),
    "SHELM - heart": ("torch_noheart", SHELM_CFG),
    "SHELM nnPU (50% labelled)": ("torch", dict(SHELM_CFG, pu=True)),
    "SHELM frac-order GD": ("torch", dict(SHELM_CFG, opt="frac", lr=0.02)),
    "SHELM adversarial": ("torch", dict(SHELM_CFG, adv_eps=0.05)),
}
PRIMARY_BASELINES = ("Loading now", "Heart (rhythm+drift)", "Heart multi-horizon", "Logistic (lags)", "GRU")


def lag_feats(P):
    X = P["Xn"]
    d1 = np.concatenate([np.zeros_like(X[:, :1]), np.diff(X, axis=1)], 1)
    d4 = X - np.concatenate([np.repeat(X[:, :1], 4, 1), X[:, :-4]], 1)
    return np.concatenate([X, d1, d4], -1)


def split_scores(S, P, seeds, nl):
    """(seeds*lines, T) -> {seed: (T, lines)}"""
    return {s: S[i * nl:(i + 1) * nl].T for i, s in enumerate(seeds)}


def run(test: bool, only=None):
    seeds = TRAIN + VAL + (CAL + TEST if test else [])
    ds = build_many(seeds)
    nl = ds[TRAIN[0]]["X"].shape[1]
    evals = (CAL + TEST) if test else VAL
    Ptr, st = pack(ds, TRAIN); Pva, _ = pack(ds, VAL, st); Pev, _ = pack(ds, evals, st)
    Ptr0, st0 = pack(ds, TRAIN, use_heart=False); Pva0, _ = pack(ds, VAL, st0); Pev0, _ = pack(ds, evals, st0)
    scores, info, models = {}, {}, {}
    for name, (kind, cfg) in METHODS.items():
        if only and name not in only:
            continue
        t0 = time.time()
        if kind == "raw":
            v = Pev["X"][..., [CI[c] for c in HEART_CH]].max(-1) if cfg == "HEART_MAX" else Pev["X"][..., CI[cfg]]
            S = np.where(Pev["m"], v, 0.0)
        elif kind == "lr":
            F = lag_feats(Ptr); m = Ptr["mt"]
            rng = np.random.default_rng(0)
            keep = m & ((Ptr["y"] > 0) | (rng.random(m.shape) < 0.2))
            clf = LogisticRegression(max_iter=2000, class_weight="balanced").fit(F[keep], Ptr["y"][keep])
            Fe = lag_feats(Pev)
            S = clf.predict_proba(Fe.reshape(-1, Fe.shape[-1]))[:, 1].reshape(Fe.shape[:2])
        else:
            tr, va, ev = (Ptr0, Pva0, Pev0) if kind == "torch_noheart" else (Ptr, Pva, Pev)
            model, best, sec = fit(tr, va, cfg, verbose=False)
            S, _ = predict(model, tensors(ev))
            models[name] = (model, st0 if kind == "torch_noheart" else st)
            info[name] = dict(val_ap=float(best), train_s=round(sec, 1))
        scores[name] = split_scores(np.where(Pev["m"], S, 0.0), Pev, evals, nl)
        print(f"{name}: {time.time() - t0:.0f}s {info.get(name, '')}", flush=True)
    return ds, scores, info, models, evals


def report(ds, scores, info, models, evals, test: bool):
    tag = "test" if test else "dev"
    cal = CAL if test else VAL                       # dev: thresholds on validation seeds (in-sample)
    tst = TEST if test else VAL
    rows, theta = [], {}
    for name, sc in scores.items():
        theta[name] = {b: calibrate([(ds[s], sc[s]) for s in cal], b) for b in BUDGETS}
        for s in tst:
            apv, auc = step_ap(ds[s], sc[s])
            for b in BUDGETS:
                r = event_metrics(ds[s], sc[s], theta[name][b])
                rows.append(dict(method=name, seed=s, budget=b, theta=theta[name][b], step_ap=apv, step_auc=auc,
                                 **{k: v for k, v in r.items()}))
    os.makedirs(RES, exist_ok=True)
    out = os.path.join(RES, f"shelm_{tag}")
    with open(out + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    def col(m, k, b=PRIMARY):
        return np.array([r[k] for r in rows if r["method"] == m and r["budget"] == b], float)

    names = list(scores)
    L = [f"# SHELM v1 — {tag}: thresholds on seeds {cal[0]}-{cal[-1]}, scored on seeds {tst[0]}-{tst[-1]} (n = {len(tst)})", "",
         "Synthetic IEEE 30-bus data (`body.py`, per-line ratings, see `SHELM_V1.md`). Horizon 1 h. "
         "Event-level metrics per `shelm/evaluate.py`; mean +/- sd over seeds.", "",
         f"## Primary: false-alarm budget {PRIMARY} per day (threshold set on calibration seeds)", "",
         "| Method | Recall (right line) | Recall (any line) | Lead, hits (min) | Lead, misses = 0 (min) | FA/day (test) | Wind share of FA | Step AP | Step AUROC |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    f = lambda a: f"{np.nanmean(a):.3f} +/- {np.nanstd(a):.3f}"
    g = lambda a: f"{np.nanmean(a):.1f}"
    for m in names:
        L.append(f"| {m} | {f(col(m, 'recall'))} | {f(col(m, 'recall_any'))} | {g(col(m, 'lead_hit'))} | {g(col(m, 'lead_all'))} | "
                 f"{np.nanmean(col(m, 'fa_day')):.2f} | {np.nanmean(col(m, 'wind_fa_share')):.2f} | {np.nanmean(col(m, 'step_ap')):.3f} | {np.nanmean(col(m, 'step_auc')):.3f} |")
    L += ["", "## Recall (right line) at other budgets", "", "| Method | " + " | ".join(f"{b} FA/day" for b in BUDGETS) + " |",
          "|---|" + "---:|" * len(BUDGETS)]
    for m in names:
        L.append(f"| {m} | " + " | ".join(f"{np.nanmean(col(m, 'recall', b)):.3f} (FA {np.nanmean(col(m, 'fa_day', b)):.2f})" for b in BUDGETS) + " |")
    if "SHELM" in names and len(tst) >= 6:
        L += ["", f"## SHELM vs each method, recall (right line) at {PRIMARY} FA/day", "",
              "Paired two-sided Wilcoxon over seeds; Holm correction over the primary baselines "
              f"({', '.join(PRIMARY_BASELINES)}).", "",
              "| Comparison | Mean diff | Better / worse seeds | p | Holm p (primary) |", "|---|---:|---:|---:|---:|"]
        ps = {}
        for m in names:
            if m == "SHELM":
                continue
            a, b = col("SHELM", "recall"), col(m, "recall")
            d = a - b
            p = wilcoxon(a, b).pvalue if np.any(d != 0) else 1.0
            ps[m] = (d, p)
        prim = sorted([m for m in PRIMARY_BASELINES if m in ps], key=lambda m: ps[m][1])
        holm, run_max = {}, 0.0
        for i, m in enumerate(prim):
            run_max = max(run_max, min(1.0, (len(prim) - i) * ps[m][1])); holm[m] = run_max
        for m, (d, p) in ps.items():
            L.append(f"| SHELM vs {m} | {d.mean():+.3f} | {int((d > 0).sum())} / {int((d < 0).sum())} | {p:.3g} | "
                     f"{holm[m]:.3g} |" if m in holm else f"| SHELM vs {m} | {d.mean():+.3f} | {int((d > 0).sum())} / {int((d < 0).sum())} | {p:.3g} | — |")
    if info:
        L += ["", "## Training", "", "| Model | Best validation AP | Train time (s) |", "|---|---:|---:|"]
        L += [f"| {m} | {v['val_ap']:.3f} | {v['train_s']} |" for m, v in info.items()]
    if "SHELM" in models:
        from .online import latency
        model, stv = models["SHELM"]
        s = tst[0]
        from .features import add_nbr
        X = add_nbr(ds[s]["X"], on=False)
        on, med, p99 = latency(model, stv, X)
        m = mask(ds[s])
        diff = np.abs(on[m] - scores["SHELM"][s][m]).max()
        L += ["", "## Latency (one CPU core budget, streaming, all 41 lines per step)", "",
              f"- SHELM online step: median {med:.3f} ms, p99 {p99:.3f} ms (seed {s}; max |online - batch| score difference {diff:.2e}).",
              f"- Heart forecasts + {H} AC power flows (h = 1..{H}) per step: {heart_ms(s):.2f} ms median (seed {s}). "
              "This, not the model, dominates the step cost."]
        json.dump(dict(alpha=model.alpha().detach().tolist(), T0=float(model.log_T0.exp()), kappa=float(model.log_kappa.exp()),
                       Phi=model.Phi.detach().tolist(), w=model.w.detach().tolist(), phi=model.phi.detach().tolist(),
                       v=model.v.detach().tolist(), u=model.u.detach().tolist()), open(out + "_params.json", "w"), indent=1)
    with open(out + ".md", "w") as fh:
        fh.write("\n".join(L) + "\n")
    return out + ".md"


def heart_ms(seed):
    from heartweb.body import BodyConfig, simulate
    from heartweb.heart import HeartForecaster
    from .data import LinePulse, DAYS, WARMUP_DAYS, STEPS_PER_DAY
    sim = simulate(BodyConfig(seed=seed, days=DAYS), verbose=False)
    fc = HeartForecaster(sim["areas"]); pc = LinePulse(line_limit=30.0, loss_guess=sim["_config"].loss_guess)
    Pd, Qd, dt = sim["Pd"], sim["Qd"], []
    for s in range(Pd.shape[0]):
        t0 = time.perf_counter()
        fc.observe(s, Pd, Qd)
        if s >= WARMUP_DAYS * STEPS_PER_DAY:
            rq = np.divide(Qd[s], Pd[s], out=np.zeros_like(Pd[s]), where=Pd[s] > 1e-9)
            for h in range(1, H + 1):
                pd_f = np.maximum(fc.predict(s, Pd, Qd, h), 0.0)
                pc.flows(pd_f, pd_f * rq, sim["line_out"][s], sim["gen_on"][s])
            dt.append(time.perf_counter() - t0)
    return float(np.median(dt) * 1e3)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dev", action="store_true"); g.add_argument("--test", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    res = run(a.test, a.only)
    print(open(report(*res, a.test), encoding="utf-8").read())
