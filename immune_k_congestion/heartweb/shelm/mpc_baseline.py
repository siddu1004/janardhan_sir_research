"""Ramp-coupled multi-period redispatch (receding-horizon MPC) baseline for closed loop Run 3.

Declared in heartweb/PROTOCOL_MPC_BASELINE.md before any test seed was run with it.

At every 15-min step the controller plans redispatch offsets d_1..d_H (H = 4, the next hour) from economic
dispatch, on the same Heart load forecast and the same 1% rating margin as early dispatch, and applies d_1
(receding horizon). The plan is one linear program over all H steps, coupled by the generator ramp limits:

    min  sum_h c_h . d_h + PEN * sum_h 1 . s_h
    s.t. f_h + S_h (d_h - x_h) <= rate + s_h,  s_h >= 0            (AC flows linearised at x_h)
         sum_g d_hg = 0                                            (slack takes the losses)
         Pmin <= ED_h + d_h <= Pmax,  d_hg = 0 for units off
         |d_1 - delta| <= R,  |d_h - d_(h-1)| <= R                  (ramp coupling)
         |d_h - x_h| <= TR                                         (trust region)

S_h are finite-difference AC sensitivities (1 MW per unit) at the current iterate; c_h is the marginal cost
at ED_h. Up to ITERS sequential-LP iterations re-linearise at the new plan, with the trust region halved
when the AC overload of the plan does not fall. Acceptance mirrors the do-no-harm rule of the other
policies: the plan is used only if its AC overload over the horizon is below that of doing nothing
(ramping back to ED). If doing nothing is within the limits over the whole horizon, no LP is solved.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

ITERS = 3
PEN = 1e4          # $/MW of overload in the plan
TR0 = 0.3          # initial trust region, share of Pmax


class MPC:
    def __init__(self, case, coeffs, flows):
        self.case, self.flows = case, flows
        self.a = np.array([c[0] for c in coeffs], float)
        self.b = np.array([c[1] for c in coeffs], float)
        self.lp, self.pf = 0, 0

    def _f(self, lo, go, pg, pd, qd):
        self.pf += 1
        f, _ = self.flows(self.case, lo, go, pg, pd, qd)
        return f

    @staticmethod
    def _over(f, rates, lo):
        return np.inf if f is None else float(np.maximum(f - rates, 0)[~lo].sum())

    def decide(self, loads, refs, lo, go, delta, R, pmin, pmax, rates):
        """loads: list of (pd_h, qd_h); refs: ED_h. Returns the offset to ramp toward (None = back to ED)."""
        H, ng = len(loads), len(pmax)
        on = np.where(go.astype(bool))[0]
        base, d = [], delta.copy()                  # doing nothing: ramp the offset back to 0
        for h in range(H):
            d = d - np.clip(d, -R, R)
            base.append(d.copy())
        f0 = [self._f(lo, go, refs[h] + base[h], *loads[h]) for h in range(H)]
        o0 = sum(self._over(f, rates, lo) for f in f0)
        if o0 <= 1e-6:
            return None
        if any(f is None for f in f0):
            return None
        x, fx, ox = [b_.copy() for b_ in base], f0, o0
        tr = TR0 * pmax
        lnon = np.where(~lo)[0]
        nL = len(lnon)
        nd, ns = H * ng, H * nL
        for _ in range(ITERS):
            S = []
            for h in range(H):                       # finite-difference sensitivities at x_h
                Sh = np.zeros((len(rates), ng))
                for g in on:
                    e = np.zeros(ng); e[g] = 1.0
                    fp = self._f(lo, go, refs[h] + x[h] + e, *loads[h])
                    if fp is not None:
                        Sh[:, g] = fp - fx[h]
                S.append(Sh)
            c = np.concatenate([np.concatenate([2 * self.a * refs[h] + self.b for h in range(H)]), PEN * np.ones(ns)])
            A = lil_matrix((ns + 2 * nd, nd + ns)); ub = []
            r = 0
            for h in range(H):                       # linearised flow limits with overload slack
                for k, l in enumerate(lnon):
                    for g in on:
                        if S[h][l, g] != 0:
                            A[r, h * ng + g] = S[h][l, g]
                    A[r, nd + h * nL + k] = -1.0
                    ub.append(rates[l] - fx[h][l] + S[h][l] @ x[h]); r += 1
            for h in range(H):                       # ramp coupling
                for g in range(ng):
                    A[r, h * ng + g] = 1.0
                    if h > 0:
                        A[r, (h - 1) * ng + g] = -1.0
                    ub.append(R[g] + (delta[g] if h == 0 else 0.0)); r += 1
                    A[r, h * ng + g] = -1.0
                    if h > 0:
                        A[r, (h - 1) * ng + g] = 1.0
                    ub.append(R[g] - (delta[g] if h == 0 else 0.0)); r += 1
            Aeq = lil_matrix((H, nd + ns))
            for h in range(H):
                Aeq[h, h * ng:(h + 1) * ng] = 1.0
            bounds = []
            for h in range(H):
                for g in range(ng):
                    if g not in on:
                        bounds.append((0.0, 0.0)); continue
                    lo_b = max(pmin[g] - refs[h][g], x[h][g] - tr[g])
                    hi_b = min(pmax[g] - refs[h][g], x[h][g] + tr[g])
                    bounds.append((min(lo_b, hi_b), max(lo_b, hi_b)))
            bounds += [(0.0, None)] * ns
            self.lp += 1
            res = linprog(c, A_ub=A.tocsr(), b_ub=np.array(ub), A_eq=Aeq.tocsr(), b_eq=np.zeros(H),
                          bounds=bounds, method="highs")
            if res.status != 0:
                break
            xn = [res.x[h * ng:(h + 1) * ng].copy() for h in range(H)]
            fn = [self._f(lo, go, refs[h] + xn[h], *loads[h]) for h in range(H)]
            on_ = sum(self._over(f, rates, lo) for f in fn)
            if on_ < ox - 1e-6:
                x, fx, ox = xn, fn, on_
                if ox <= 1e-6:
                    break
            else:
                tr = tr / 2
        return x[0] if ox < o0 - 1e-6 else None
