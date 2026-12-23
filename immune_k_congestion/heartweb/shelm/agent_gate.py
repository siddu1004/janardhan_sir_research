"""HLM-A: a preventive gate that learns from Immune-KS's own decisions.

Reactive Immune-KS acts after a line overloads. Early dispatch (Immune-KS + a warning) acts before. The question
an alarm must answer is not "will a line congest?" but "would Immune-KS move generators now if asked?". We ask
it at every step on training seeds (policy "Heart early dispatch, every step (agent log)" in closed_loop3.py),
log per step the gate features and the redispatch offset Immune-KS chose, and fit a logistic gate to predict
"Immune-KS moves more than MOVE_MW". The threshold keeps RECALL of Immune-KS's moves on calibration seeds.

    PYTHONPATH=. python -m heartweb.shelm.agent_gate case30 --train 400-409,420-424 --cal 425-429

Training and calibration seeds have out-of-sample HLM scores and are not among the closed-loop test seeds
(410-419, 450-469).
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from sklearn.linear_model import LogisticRegression

from .data import cdir

MOVE_MW = 1.0
RECALL = 0.95


def load(case, seeds):
    F, Y = [], []
    for s in seeds:
        z = np.load(os.path.join(cdir(case), f"agentlog_seed{s}.npz"))
        F.append(z["F"]); Y.append(z["moved"] > MOVE_MW)
    return np.vstack(F), np.concatenate(Y), [len(y) for y in Y]


def main(case, train, cal, recall=RECALL):
    Ft, Yt, _ = load(case, train)
    Fc, Yc, _ = load(case, cal)
    mu, sd = Ft.mean(0), Ft.std(0) + 1e-9
    m = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit((Ft - mu) / sd, Yt)
    zc = ((Fc - mu) / sd) @ m.coef_[0] + m.intercept_[0]
    thr = float(np.quantile(zc[Yc], 1 - recall)) if Yc.any() else 0.0
    fire = zc > thr
    out = dict(mu=mu.tolist(), sd=sd.tolist(), w=m.coef_[0].tolist(), b=float(m.intercept_[0]), thr=thr,
               train=train, cal=cal, recall_target=recall, move_mw=MOVE_MW,
               cal_recall=float(fire[Yc].mean()) if Yc.any() else None, cal_fire_rate=float(fire.mean()),
               cal_move_rate=float(Yc.mean()), train_move_rate=float(Yt.mean()))
    json.dump(out, open(os.path.join(cdir(case), "agent_gate.json"), "w"), indent=1)
    from .closed_loop3 import GATE_FEATS
    print(f"{case}: Immune-KS moved on {Yt.mean():.1%} of training steps; gate fires on {fire.mean():.1%} of "
          f"calibration steps and catches {out['cal_recall']:.1%} of moves")
    for n, w in sorted(zip(GATE_FEATS, out["w"]), key=lambda x: -abs(x[1])):
        print(f"  {n:14s} {w:+.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--train", default="400-409,420-424")
    ap.add_argument("--cal", default="425-429")
    ap.add_argument("--recall", type=float, default=RECALL)
    a = ap.parse_args()
    rg = lambda x: [s for part in x.split(",") for s in range(int(part.split("-")[0]), int(part.split("-")[1]) + 1)]
    main(a.case, rg(a.train), rg(a.cal), a.recall)
