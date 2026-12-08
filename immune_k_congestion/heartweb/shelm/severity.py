"""Bone-marrow severity head (paper 2): from the lymph node's alarm, predict the Immune-KS severity class at onset.

Trained on onsets of training seeds 200-219 with the alarm placed 1..H steps before onset (independent of
SHELM's scores). Features at the alarm step, per horizon h = 1..H of the heart forecast and for the
horizon-matched forecast (h = steps to onset is unknown at run time, so all four are given): number of lines
forecast over 1.0, highest forecast loading, forecast MW over rating; the same from measured loading now;
system load; the alarmed line's forecasts. Label: `BoneMarrow.diagnose_severity` from measured loading at onset.
    python -m heartweb.shelm.severity case30 [--test]
"""
from __future__ import annotations

import os
import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from bone_marrow import BoneMarrow
from .data import build_many, cdir, ratings, H
from .features import CI, HEART_CH, mask

TRAIN, TEST = list(range(200, 220)), list(range(430, 440))   # fresh, see PROTOCOL_LYMPH_NODE.md
CLS = ["NORMAL", "MODERATE", "SEVERE", "VIRUS_EMERGENCY"]
BM = BoneMarrow()


def stats(L, rate):
    top = np.sort(L)[-3:][::-1]
    return [(L > 1.0).sum(), *top, (np.maximum(L - 1, 0) * rate).sum(), (L > 0.95).sum(), (L > 0.9).sum(),
            (L > 1.05).sum(), (np.maximum(L - 0.95, 0) * rate).sum(), (np.maximum(L - 0.9, 0) * rate).sum(),
            (np.maximum(L - 1.05, 0) * rate).sum()]


def label(L, rate):
    n, mx, mw = int((L > 1.0).sum()), float(L.max()), float((np.maximum(L - 1, 0) * rate).sum())
    return CLS.index(BM.diagnose_severity(n, mx, mw, 1.0, 0.95))


def feat(d, ta, l, rate):
    X = d["X"]
    f = stats(X[ta, :, CI["L_now"]], rate)
    for c in HEART_CH:
        f += stats(X[ta, :, CI[c]], rate)
    if ta >= 1:
        f += list(np.array(stats(X[ta, :, CI["L_heart"]], rate)) - np.array(stats(X[ta - 1, :, CI["L_heart"]], rate)))
    else:
        f += [0.0] * 11
    f += [X[ta, 0, CI["sys_load"]], X[ta, 0, CI["sys_load"]] - X[max(ta - 4, 0), 0, CI["sys_load"]]] + [X[ta, l, CI[c]] for c in HEART_CH] + [X[ta, l, CI["L_now"]]]
    return f


def rule(d, ta, rate, margin=0.0):
    """Class from the worst of measured loading and all heart forecasts, inflated by a safety margin."""
    F = np.maximum(d["X"][ta, :, [CI[c] for c in HEART_CH]].max(0), d["X"][ta, :, CI["L_now"]])
    return label(F * (1 + margin), rate)


MARGINS = (0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.05, 0.08)


def choose_margin(case):
    """Smallest margin whose adequate provisioning from the latest signal on training seeds is >= TARGET."""
    ds = build_many(TRAIN, case=case); rate = ratings(case)
    rec = []
    for s in TRAIN:
        d = ds[s]; T = d["X"].shape[0]; s0 = int(d["start"])
        Z = np.load(os.path.join(cdir(case), f"v3_scores_seed{s}.npz"))
        A = (Z["S_shelm"] > Z["th_shelm"][None]) & mask(d)
        for l, t0, _ in d["ev"]:
            if t0 - H < s0 or t0 >= T - H or not A[t0 - H:t0, l].any():
                continue
            ta = t0 - H + int(np.flatnonzero(A[t0 - H:t0, l])[-1])
            y = label(d["X"][t0, :, CI["L_now"]], rate)
            rec.append([y] + [rule(d, ta, rate, m) for m in MARGINS])
    rec = np.array(rec)
    for j, m in enumerate(MARGINS):
        if np.mean(rec[:, j + 1] >= rec[:, 0]) >= TARGET:
            print(f"{case}: margin {m} (train adequate {np.mean(rec[:, j + 1] >= rec[:, 0]):.3f}, n {len(rec)})")
            return m
    return MARGINS[-1]


def rows(case, seeds):
    """One row per alarm step of SHELM (1 FA/day thresholds) on the onset's line inside its warning window:
    the lymph node re-sends the signal while the alarm stays on; the bone marrow can rebuild in milliseconds."""
    ds = build_many(seeds, case=case); rate = ratings(case)
    Xs, ys, rl, sd = [], [], [], []
    for s in seeds:
        d = ds[s]; T = d["X"].shape[0]; s0 = int(d["start"])
        Z = np.load(os.path.join(cdir(case), f"v3_scores_seed{s}.npz"))
        A = (Z["S_shelm"] > Z["th_shelm"][None]) & mask(d)
        for l, t0, _ in d["ev"]:
            if t0 - H < s0 or t0 >= T - H:
                continue
            y = label(d["X"][t0, :, CI["L_now"]], rate)
            for ta in range(t0 - H, t0):
                if A[ta, l]:
                    Xs.append(feat(d, ta, l, rate)); ys.append(y); rl.append(rule(d, ta, rate)); sd.append(s)
    return np.array(Xs, float), np.array(ys), np.array(rl), np.array(sd)


GB = dict(max_iter=300, learning_rate=0.08, max_leaf_nodes=31, random_state=0)


def train(case, R=None):
    X, y, _, _ = R if R is not None else rows(case, TRAIN)
    return HistGradientBoostingClassifier(**GB).fit(X, y)


def dev(case):
    """4-fold cross-validation by seed on training seeds, alarm 1..H steps before onset."""
    X, y, rl, sd = rows(case, TRAIN)
    P = np.zeros((len(y), 4))
    for f in range(4):
        ho = np.isin(sd, TRAIN[f * 5:(f + 1) * 5])
        m = HistGradientBoostingClassifier(**GB).fit(X[~ho], y[~ho])
        P[np.ix_(ho, m.classes_)] = m.predict_proba(X[ho])
    tau = choose_tau(P, y)
    pr = decide(P, tau)
    print(f"{case} DEV (CV) n {len(y)}: rule exact {np.mean(rl == y):.3f} adequate {np.mean(rl >= y):.3f}; "
          f"argmax exact {np.mean(P.argmax(1) == y):.3f}; tau {tau:.3f}: exact {np.mean(pr == y):.3f} "
          f"adequate {np.mean(pr >= y):.3f}; class counts {np.bincount(y, minlength=4)}")
    np.save(os.path.join(cdir(case), "severity_tau.npy"), tau)


TARGET = 0.98      # declared: adequate provisioning on dev (cross-validated) at least 98%


def decide(P, tau):
    """Smallest class c with P(actual class > c) <= tau (bone marrow must not under-produce)."""
    tail = 1 - np.cumsum(P, 1)                       # tail[:, c] = P(class > c)
    tail[:, -1] = 0.0
    return np.argmax(tail <= tau + 1e-12, 1)


def choose_tau(P, y):
    """Largest tau (fewest cells) whose cross-validated adequate-provisioning rate is >= TARGET."""
    for tau in np.concatenate([np.linspace(0.5, 0.01, 50), np.geomspace(0.01, 1e-5, 30)]):
        if np.mean(decide(P, tau) >= y) >= TARGET:
            return float(tau)
    return 0.0


def evaluate(case, clf, seeds):
    ds = build_many(seeds, case=case); rate = ratings(case)
    out = []
    for s in seeds:
        d = ds[s]; Z = np.load(os.path.join(cdir(case), f"v3_scores_seed{s}.npz"))
        A = (Z["S_shelm"] > Z["th_shelm"][None]) & mask(d)
        T = A.shape[0]; s0 = int(d["start"])
        for l, t0, _ in d["ev"]:
            if t0 - H < s0 or t0 >= T - H or not A[t0 - H:t0, l].any():
                continue
            w = np.flatnonzero(A[t0 - H:t0, l]) + t0 - H
            y = label(d["X"][t0, :, CI["L_now"]], rate)
            row = [s, y]
            for ta in (w[-1], w[0]):                 # latest signal before onset (primary), first signal
                P = np.zeros((1, 4)); P[:, clf.classes_] = clf.predict_proba(np.array([feat(d, ta, l, rate)], float))
                rm = rule(d, ta, rate, MARGIN)
                row += [rule(d, ta, rate), int(decide(P, TAU)[0]), int(P.argmax()), rm, max(rm, int(P.argmax()))]
            out.append(tuple(row))
    return np.array(out)


if __name__ == "__main__":
    case = sys.argv[1]
    if "--dev" in sys.argv:
        dev(case); sys.exit()
    clf = train(case)
    TAU = float(np.load(os.path.join(cdir(case), "severity_tau.npy")))
    MARGIN = choose_margin(case)
    if "--test" in sys.argv:
        from heartweb.body import grid_case
        nb = len(grid_case(case)[0]["bus"])
        cells = {0: 0, 1: BM.dispense_colony(nb, 1, 1, 1.05, 1.0, 1.0).bcell_workers,
                 2: BM.dispense_colony(nb, 1, 2, 1.1, 20.0, 1.0).bcell_workers,
                 3: BM.dispense_colony(nb, 1, 5, 1.8, 100.0, 1.0).bcell_workers}
        r = evaluate(case, clf, TEST)
        y, rl, ln, am, rm, hy = r[:, 1], r[:, 2], r[:, 3], r[:, 4], r[:, 5], r[:, 6]
        per_m = [np.mean(rm[r[:, 0] == s] >= y[r[:, 0] == s]) for s in TEST]
        first = dict(margin=MARGIN, margin_adequate=np.mean(rm >= y), margin_adequate_min_seed=min(per_m),
                     margin_exact=np.mean(rm == y), hybrid_adequate=np.mean(hy >= y), hybrid_exact=np.mean(hy == y),
                     cells_margin=np.mean([cells[c] for c in rm]), cells_hybrid=np.mean([cells[c] for c in hy]),
                     first_signal_margin_adequate=np.mean(r[:, 10] >= y), first_signal_margin_exact=np.mean(r[:, 10] == y),
                     first_signal_rule_adequate=np.mean(r[:, 7] >= y))
        per = [np.mean(ln[r[:, 0] == s] >= y[r[:, 0] == s]) for s in TEST]
        row = dict(case=case, n=len(r), tau=TAU, rule_exact=np.mean(rl == y), rule_adequate=np.mean(rl >= y),
                   argmax_exact=np.mean(am == y), learned_exact=np.mean(ln == y), learned_adequate=np.mean(ln >= y),
                   learned_adequate_min_seed=min(per), learned_over=np.mean(ln > y),
                   cells_learned=np.mean([cells[c] for c in ln]), cells_rule=np.mean([cells[c] for c in rl]),
                   cells_always_max=cells[3], cells_needed=np.mean([cells[c] for c in y]), **first)
        import csv
        RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
        with open(os.path.join(RES, f"severity_{case}.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(row)); w.writeheader(); w.writerow(row)
        print(row)
