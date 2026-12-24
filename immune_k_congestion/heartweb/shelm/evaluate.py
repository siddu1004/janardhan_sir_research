"""Event-level evaluation (ML_PIPELINE.md section D).

Per seed, per line, alarm a[t] = score[t] > theta on scored steps (features.mask).
  TP (right line): an alarm on the episode's line in [onset - H, onset - 1]. Lead = onset - first such
                   alarm (minutes). Misses count as lead 0 in "lead_all".
  TP (any line):   an alarm on any line in that window (system-level warning, location ignored).
  FA:              an alarm rising edge on line l at t with no overload of line l in (t, t + H].
  FA/day:          FAs summed over lines / scored days. Wind FA share: FAs at steps with a wind blip.
theta per method: the smallest grid value whose pooled FA/day on calibration seeds is <= budget.
"""
from __future__ import annotations

import numpy as np

from .data import H
from heartweb.body import STEPS_PER_DAY
from .features import mask

MIN = 15


HOLD = 0


def alarms(d, S, theta, hold=None):
    """Alarm on when S > theta; with hold > 0 it stays on for `hold` more steps (debounce, causal)."""
    hold = HOLD if hold is None else hold
    m = mask(d)
    A = (S > theta) & m
    B = A.copy()
    for k in range(1, hold + 1):
        B[k:] |= A[:-k]
    return B & m


def event_metrics(d, S, theta, hold=None):
    m = mask(d)
    A = alarms(d, S, theta, hold)
    over, ev = d["over"], d["ev"]
    T, nl = S.shape
    s0 = int(d["start"])
    ev = ev[(ev[:, 1] - H >= s0) & (ev[:, 1] < T - H)] if len(ev) else ev
    hit, hit_any, leads = [], [], []
    for l, t0, _ in ev:
        w = A[t0 - H:t0, l]
        hit.append(w.any())
        hit_any.append(A[t0 - H:t0].any())
        leads.append((H - int(np.argmax(w))) * MIN if w.any() else 0)
    rise = A & ~np.vstack([np.zeros((1, nl), bool), A[:-1]])
    fut = np.zeros_like(over)
    for k in range(1, H + 1):
        fut[:-k] |= over[k:]
    fa = rise & ~fut
    days = m.any(1).sum() / STEPS_PER_DAY
    hit, leads = np.array(hit, bool), np.array(leads, float)
    return dict(n_ep=len(ev), recall=hit.mean() if len(ev) else np.nan,
                recall_any=np.mean(hit_any) if len(ev) else np.nan,
                lead_hit=leads[hit].mean() if hit.any() else np.nan, lead_all=leads.mean() if len(ev) else np.nan,
                fa_day=fa.sum() / days, wind_fa_share=(fa[d["wind"]].sum() / max(fa.sum(), 1)),
                n_fa=int(fa.sum()), days=days)


def calibrate(ds_scores, budget, grid=None):
    """ds_scores: list of (d, S). Smallest theta with pooled FA/day <= budget."""
    if grid is None:
        allv = np.concatenate([S[mask(d)] for d, S in ds_scores])
        grid = np.unique(np.quantile(allv, np.linspace(0.80, 0.99999, 2000)))
    days = sum(event_metrics(d, S, np.inf)["days"] for d, S in ds_scores)
    lo, hi = 0, len(grid) - 1                    # FA/day falls as theta rises: bisection on the grid
    fa = lambda i: sum(event_metrics(d, S, grid[i])["n_fa"] for d, S in ds_scores) / days
    if fa(hi) > budget:
        return float(grid[hi])
    while lo < hi:
        mid = (lo + hi) // 2
        if fa(mid) <= budget:
            hi = mid
        else:
            lo = mid + 1
    return float(grid[lo])
    return float(grid[-1])


def step_ap(d, S):
    from sklearn.metrics import average_precision_score, roc_auc_score
    from .features import ignore
    m = mask(d) & ~ignore(d)
    y = d["y"][m]
    return average_precision_score(y, S[m]), roc_auc_score(y, S[m])
