"""Score fresh seeds with SHELM v3 as trained in run_v3.py; thresholds from the saved 1 FA/day test run.
    python -m heartweb.shelm.score_fresh case30 430 ... 439
"""
from __future__ import annotations

import os
import sys

import numpy as np

from .data import build_many, cdir
from .features import pack, CI, mask, HEART_CH
from .train import fit, predict, tensors
from .run_v3 import TRAIN, VAL, V3

case, seeds = sys.argv[1], [int(s) for s in sys.argv[2:]]
ds = build_many(sorted(set(TRAIN + VAL + seeds + [400])), case=case)
nl = ds[TRAIN[0]]["X"].shape[1]
Ptr, st = pack(ds, TRAIN, case=case); Pva, _ = pack(ds, VAL, st, case=case)
model, best, _ = fit(Ptr, Pva, V3, verbose=False)
del Ptr, Pva
ref = np.load(os.path.join(cdir(case), "v3_scores_seed400.npz"))
for ch in [[400]] + [seeds[i:i + 5] for i in range(0, len(seeds), 5)] + ([TRAIN[i:i + 5] for i in range(0, len(TRAIN), 5)] if os.environ.get('SCORE_TRAIN') else []):
    Pc, _ = pack(ds, ch, st, case=case)
    S = np.where(Pc["m"], predict(model, tensors(Pc))[0], 0)
    for i, s in enumerate(ch):
        Ss = S[i * nl:(i + 1) * nl].T
        if s == 400:
            print(f"{case}: retrained vs saved seed-400 scores, max abs diff {np.abs(Ss - ref['S_shelm']).max():.2e}", flush=True)
            continue
        np.savez_compressed(os.path.join(cdir(case), f"v3_scores_seed{s}.npz"), S_shelm=Ss, th_shelm=ref["th_shelm"],
                            S_heart=np.where(mask(ds[s]), ds[s]["X"][..., [CI[c] for c in HEART_CH]].max(-1), 0),
                            th_heart=ref["th_heart"])   # Heart multi-horizon score, as in run_v3
print("scored", seeds, "and training seeds (in-sample, for the severity head)")
