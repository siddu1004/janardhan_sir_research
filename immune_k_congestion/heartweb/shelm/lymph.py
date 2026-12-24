"""Lymph-node predictor (SHELM v4 candidate): gradient-boosted trees on per-line, per-step features.

Adds to SHELM's inputs what a linear readout cannot use:
  * a probabilistic heart: per-line, per-horizon spread of the heart's past errors (fitted on training
    seeds only), turned into an exceedance score z_h = (forecast_h - 1) / sigma_lh;
  * the line's own yesterday: actual loading 24 h ago over the next hour (rhythm repeats);
  * time of day, the forecast's slope across horizons, neighbour forecasts, line headroom history;
  * interactions between all of these, learned by the trees.
Scores are probabilities; thresholds come from the same per-line allocator as SHELM v3.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from .data import H
from .features import CI, HEART_CH, mask, ignore, add_nbr, energy

DAY = 96
NAMES = None


def heart_sigma(ds, seeds):
    """Per-line, per-horizon std of heart error: actual loading at t+h minus forecast made at t."""
    errs = [[] for _ in range(H)]
    for s in seeds:
        X = ds[s]["X"]; st = int(ds[s]["start"])
        L = X[:, :, CI["L_now"]]
        for h, c in enumerate(HEART_CH, 1):
            e = L[st + h:] - X[st:-h, :, CI[c]]
            errs[h - 1].append(e)
    return np.stack([np.concatenate(e).std(0) for e in errs], 0) + 1e-3      # (H, nl)


def line_prior(ds, seeds):
    """Per-line onset rate on training seeds (onsets per day)."""
    nl = ds[seeds[0]]["X"].shape[1]; n = np.zeros(nl); days = 0.0
    for s in seeds:
        for l, _, _ in ds[s]["ev"]:
            n[int(l)] += 1
        days += (ds[s]["X"].shape[0] - int(ds[s]["start"])) / DAY
    return n / days


def feats(d, sig, prior, case):
    """(T, nl, F) feature tensor for one seed (causal)."""
    global NAMES
    X = add_nbr(d["X"], case, True)
    T, nl, _ = X.shape
    L = X[:, :, CI["L_now"]]
    hz = np.stack([X[:, :, CI[c]] for c in HEART_CH], -1)                     # (T, nl, 4)
    z = (hz - 1.0) / sig.T[None]                                               # exceedance scores
    E, Tp = energy(X)
    lag = lambda a, k: np.concatenate([np.full((k,) + a.shape[1:], np.nan, a.dtype), a[:-k]], 0)
    yd = np.stack([lag(L, DAY - h) for h in range(1, H + 1)], -1)             # yesterday, t+1..t+H
    tod = (np.arange(T) % DAY) * 2 * np.pi / DAY
    run_max = np.maximum.accumulate(np.nan_to_num(lag(L, 1), nan=0), 0)       # highest loading seen so far
    F = {
        "L_now": L, "dL": X[:, :, CI["dL"]], "L_from": X[:, :, CI["L_bus_from"]], "L_to": X[:, :, CI["L_bus_to"]],
        "sys": np.broadcast_to(X[:, :, CI["sys_load"]], (T, nl)), "vmin": X[:, :, CI["vmin"]],
        "sigma_min": X[:, :, CI["sigma_min"]], "topo": X[:, :, CI["topo_any"]], "nbr": X[:, :, -1],
        "h1": hz[..., 0], "h2": hz[..., 1], "h3": hz[..., 2], "h4": hz[..., 3],
        "hmax": hz.max(-1), "hslope": hz[..., 3] - hz[..., 0],
        "z1": z[..., 0], "z2": z[..., 1], "z3": z[..., 2], "z4": z[..., 3], "zmax": z.max(-1),
        "yd_max": yd.max(-1), "yd_now": lag(L, DAY), "yd_gap": yd.max(-1) - lag(L, DAY),
        "L_1h_ago": lag(L, H), "L_max_6h": np.stack([lag(L, k) for k in range(1, 25)], 0).max(0),
        "E": E, "Tp": Tp, "run_max": run_max,
        "tod_s": np.broadcast_to(np.sin(tod)[:, None], (T, nl)), "tod_c": np.broadcast_to(np.cos(tod)[:, None], (T, nl)),
        "prior": np.broadcast_to(prior[None], (T, nl)), "sig4": np.broadcast_to(sig[3][None], (T, nl)),
        "line": np.broadcast_to(np.arange(nl)[None], (T, nl)),
    }
    NAMES = list(F)
    return np.stack([np.asarray(v, np.float32) for v in F.values()], -1)


class Lymph:
    def __init__(self, case, seed=0, neg_frac=0.15, **gb):
        self.case, self.rng, self.neg_frac = case, np.random.default_rng(seed), neg_frac
        p = dict(max_iter=400, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=80,
                 l2_regularization=1.0, early_stopping=True, validation_fraction=0.1, n_iter_no_change=30,
                 random_state=seed)
        p.update(gb)
        self.gb = HistGradientBoostingClassifier(**p)

    def fit(self, ds, seeds):
        self.sig, self.prior = heart_sigma(ds, seeds), line_prior(ds, seeds)
        Xs, ys = [], []
        for s in seeds:
            d = ds[s]
            Fx = feats(d, self.sig, self.prior, self.case)
            m = mask(d) & ~ignore(d)
            y = d["y"] > 0
            keep = m & (y | (self.rng.random(y.shape) < self.neg_frac))
            Xs.append(Fx[keep]); ys.append(y[keep])
        Xa, ya = np.concatenate(Xs), np.concatenate(ys)
        w = np.where(ya, 1.0, 1.0 / self.neg_frac)
        self.gb.fit(Xa, ya, sample_weight=w)
        return self

    def score(self, d):
        Fx = feats(d, self.sig, self.prior, self.case)
        T, nl, F = Fx.shape
        p = self.gb.predict_proba(Fx.reshape(-1, F))[:, 1].reshape(T, nl)
        return np.where(mask(d), p, 0.0)
