"""Alarm-budget allocator (SHELM v2 decision layer): per-line thresholds that maximise warned episodes
for a total false-alarm budget, fitted on training seeds.

For each line l and candidate threshold g: hits_l(g), FA_l(g) are counted on the training seeds with the
same rules as evaluate.py. A greedy path then lowers one line's threshold at a time, always the move with
the most extra hits per extra false alarm (ties: fewest FAs). Every point on the path is a threshold vector;
the path is nested, so a single index k picks the operating point. k is set on calibration seeds for the FA
budget, exactly as the global threshold was in v1.
"""
from __future__ import annotations

import numpy as np

from .data import H
from .features import mask


def _line_counts(d, S, grid_l, l):
    m = mask(d)[:, l]
    over = d["over"][:, l]
    T = len(m)
    fut = np.zeros(T, bool)
    for k in range(1, H + 1):
        fut[:-k] |= over[k:]
    ev = d["ev"][d["ev"][:, 0] == l] if len(d["ev"]) else d["ev"]
    ev = ev[(ev[:, 1] - H >= int(d["start"])) & (ev[:, 1] < T - H)]
    A = (S[:, l][None, :] > grid_l[:, None]) & m[None, :]          # (G, T)
    rise = A & ~np.concatenate([np.zeros((len(grid_l), 1), bool), A[:, :-1]], 1)
    fa = (rise & ~fut[None]).sum(1)
    hits = np.zeros(len(grid_l), int)
    for _, t0, _ in ev:
        hits += A[:, t0 - H:t0].any(1)
    return hits, fa


def fit_path(pairs, n_grid=60):
    """pairs: list of (d, S) on training seeds. Returns grids (nl, G) and the path of index vectors."""
    nl = pairs[0][1].shape[1]
    allv = np.concatenate([S[mask(d)] for d, S in pairs])
    lo, hi = np.quantile(allv, 0.97), allv.max() + 1e-6
    grids, H_, F_ = [], [], []
    for l in range(nl):
        v = np.concatenate([S[:, l][mask(d)[:, l]] for d, S in pairs])
        q = np.unique(np.quantile(v, np.linspace(0.9, 1.0, n_grid))) if v.size else np.array([hi])
        g = np.unique(np.clip(np.r_[q, np.linspace(lo, hi, n_grid)], lo, hi))[::-1]   # descending
        h = np.zeros(len(g), int); f = np.zeros(len(g), int)
        for d, S in pairs:
            a, b = _line_counts(d, S, g, l)
            h += a; f += b
        grids.append(g); H_.append(h); F_.append(f)
    idx = np.zeros(nl, int)                       # start: highest threshold on every line
    path = [idx.copy()]
    while True:
        best, arg = None, None
        for l in range(nl):
            i = idx[l]
            if i + 1 >= len(grids[l]):
                continue
            dh = H_[l][i + 1:] - H_[l][i]
            df = F_[l][i + 1:] - F_[l][i]
            ok = dh > 0
            if not ok.any():
                continue
            ratio = np.where(ok, dh / np.maximum(df, 0.5), -1)
            j = int(np.argmax(ratio))
            if best is None or ratio[j] > best:
                best, arg = ratio[j], (l, i + 1 + j)
        if arg is None:
            break
        idx[arg[0]] = arg[1]
        path.append(idx.copy())
    return grids, path


def thresholds(grids, path, k):
    return np.array([grids[l][path[k][l]] for l in range(len(grids))])


def calibrate_k(grids, path, pairs, budget):
    """Largest path index whose pooled FA/day on calibration seeds is <= budget (FA grows along the path)."""
    from .evaluate import event_metrics
    days = sum(event_metrics(d, S, np.inf)["days"] for d, S in pairs)
    fa = lambda k: sum(event_metrics(d, S, thresholds(grids, path, k)[None, :])["n_fa"] for d, S in pairs) / days
    lo, hi = 0, len(path) - 1
    if fa(hi) <= budget:
        return hi
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fa(mid) <= budget:
            lo = mid
        else:
            hi = mid - 1
    return lo
