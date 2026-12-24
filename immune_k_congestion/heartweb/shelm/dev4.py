"""Dev check for the lymph-node predictor (v4 candidate). Seeds 200-219 train, 220-224 dev (in-sample thresholds).

Training-seed scores for the per-line allocator are cross-fitted (4 folds), since trees fit their own seeds.
    python -m heartweb.shelm.dev4 case30 [key=val ...]
"""
from __future__ import annotations

import sys
import time

import numpy as np

from .data import build_many
from .features import CI, HEART_CH, mask
from .lymph import Lymph
from . import evaluate as E, allocate as A

TRAIN, VAL = list(range(200, 220)), list(range(220, 225))


def lymph_scores(ds, case, train, others, folds=4, **kw):
    S = {}
    k = len(train) // folds
    for f in range(folds):
        ho = train[f * k:(f + 1) * k]
        m = Lymph(case, seed=f, **kw).fit(ds, [s for s in train if s not in ho])
        for s in ho:
            S[s] = m.score(ds[s])
    full = Lymph(case, seed=99, **kw).fit(ds, train)
    for s in others:
        S[s] = full.score(ds[s])
    return S, full


def recall_at(ds, S, train, ev, b=1.0, per_line=True):
    if per_line:
        g, p = A.fit_path([(ds[s], S[s]) for s in train])
        th = A.thresholds(g, p, A.calibrate_k(g, p, [(ds[s], S[s]) for s in ev], b))[None, :]
    else:
        th = E.calibrate([(ds[s], S[s]) for s in ev], b)
    r = [E.event_metrics(ds[s], S[s], th) for s in ev]
    return np.mean([x["recall"] for x in r]), np.mean([x["fa_day"] for x in r]), np.mean([x["lead_all"] for x in r])


if __name__ == "__main__":
    case = sys.argv[1]
    kw = dict(a.split("=") for a in sys.argv[2:])
    kw = {k: (float(v) if "." in v else int(v)) for k, v in kw.items()}
    ds = build_many(TRAIN + VAL, case=case)
    hm = {s: np.where(mask(ds[s]), ds[s]["X"][..., [CI[c] for c in HEART_CH]].max(-1), 0) for s in TRAIN + VAL}
    print("Heart MH + per-line: recall %.3f FA %.2f lead %.1f" % recall_at(ds, hm, TRAIN, VAL), flush=True)
    t0 = time.time()
    S, full = lymph_scores(ds, case, TRAIN, VAL, **kw)
    print(f"lymph {kw} ({time.time() - t0:.0f}s, {full.gb.n_iter_} trees)")
    print("  global  : recall %.3f FA %.2f lead %.1f" % recall_at(ds, S, TRAIN, VAL, per_line=False))
    print("  per-line: recall %.3f FA %.2f lead %.1f" % recall_at(ds, S, TRAIN, VAL), flush=True)
    import os
    from .data import cdir
    np.savez_compressed(os.path.join(cdir(case), "dev4_lymph_scores.npz"), **{str(s): S[s] for s in S})
