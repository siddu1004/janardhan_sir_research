"""Dev check: SHELM v3 + lymph trees, averaged standardized logits (seeds 200-219 train, 220-224 dev)."""
from __future__ import annotations

import os
import sys

import numpy as np

from .data import build_many, cdir
from .features import pack
from .train import fit, predict, tensors
from .run_v3 import V3
from .dev4 import TRAIN, VAL, recall_at

case = sys.argv[1]
ds = build_many(TRAIN + VAL, case=case)
nl = ds[TRAIN[0]]["X"].shape[1]
Ptr, st = pack(ds, TRAIN, case=case); Pva, _ = pack(ds, VAL, st, case=case)
model, best, _ = fit(Ptr, Pva, V3, verbose=False)
split = lambda S, P, seeds: {s: np.where(P["m"], S, 0)[i * nl:(i + 1) * nl].T for i, s in enumerate(seeds)}
Sh = split(predict(model, tensors(Ptr))[0], Ptr, TRAIN); Sh.update(split(predict(model, tensors(Pva))[0], Pva, VAL))
Z = np.load(os.path.join(cdir(case), "dev4_lymph_scores.npz"))
Lg = {s: Z[str(s)] for s in TRAIN + VAL}
print("SHELM v3 per-line: recall %.3f FA %.2f lead %.1f" % recall_at(ds, Sh, TRAIN, VAL))
print("Lymph   per-line: recall %.3f FA %.2f lead %.1f" % recall_at(ds, Lg, TRAIN, VAL))
lt = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
cat = lambda D: np.concatenate([D[s][D[s] != 0] for s in TRAIN])
a, b = cat(Sh), lt(cat(Lg))
for wgt in (0.3, 0.5, 0.7):
    M = {s: np.where(Sh[s] != 0, wgt * (Sh[s] - a.mean()) / a.std() + (1 - wgt) * (lt(Lg[s]) - b.mean()) / b.std(), 0) for s in TRAIN + VAL}
    print(f"Mix w_shelm={wgt}: recall %.3f FA %.2f lead %.1f" % recall_at(ds, M, TRAIN, VAL), flush=True)
