"""Ramp-coupled multi-period redispatch (receding-horizon MPC) baseline for closed loop Run 3.

Declared in heartweb/PROTOCOL_MPC_BASELINE.md before any test seed was run with it.

At every 15-min step the controller plans redispatch offsets d_1..d_H (H = 4, the next hour) from economic
dispatch, on the same Heart load forecast and the same 1% rating margin as early dispatch, and applies d_1
(receding horizon). The plan is one linear program over all H steps, coupled by the generator ramp limits:

    min  sum_h c_h . d_h + PEN * sum_h 1 . s_h
    s.t. f_h + S_h (d_h - x_h) <= rate + s_h,  s_h >= 0            (AC flows linearised at x_h)
         sum_g d_hg = 0                                            (slack takes the losses)
         Pmin - u_h <= ED_h + d_h <= Pmax + v_h, u, v >= 0 (penalty PEN_G), d_hg = 0 for units off
         |d_1 - delta| <= R,  |d_h - d_(h-1)| <= R                  (ramp coupling)
         |d_h - x_h| <= TR                                         (trust region)

S_h are finite-difference AC sensitivities (1 MW per unit) at the current iterate; c_h is the marginal cost
at ED_h. Up to ITERS sequential-LP iterations re-linearise at the new plan, with the trust region halved
when the AC overload of the plan does not fall. Acceptance mirrors the do-no-harm rule of the other
policies: the plan is used only if its AC overload over the horizon is below that of doing nothing
(ramping back to ED). If doing nothing is within the limits over the whole horizon, no LP is solved.

Fix of 2026-12-24 (after the test runs; see the protocol): the generator limits were hard bounds. When ED
moves within the hour, a unit's planned output can lie beyond its limit with no ramp-feasible way back, the
LP is infeasible and the controller fell back to ED, dropping its redispatch (57-bus seed 419). The limits
are now soft with penalty PEN_G (the plant clips the dispatch to its limits anyway); when the hard-bound LP
is feasible the solution is unchanged.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

ITERS = 3
PEN = 1e4          # $/MW of overload in the plan
PEN_G = 1e6        # $/MW beyond a generator limit in the plan (soft limits, fix of 2026-12-24)
TR0 = 0.3          # initial trust region, share of Pmax


class MPC:
    def __init__(self, case, coeffs, flows):
        self.case, self.flows = case, flows
        self.a = np.array([c[0] for c in coeffs], float)
        self.b = np.array([c[1] for c in coeffs], float)
        self.lp, self.pf = 0, 0
        self.last = None                                # diagnostics of the last decision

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
            self.last = dict(o0=0.0)
            return None
        if any(f is None for f in f0):
            self.last = dict(o0=o0, pf_fail=True)
            return None
        status = []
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
            c = np.concatenate([np.concatenate([2 * self.a * refs[h] + self.b for h in range(H)]), PEN * np.ones(ns), PEN_G * np.ones(2 * nd)])
            nv = nd + ns + 2 * nd
            A = lil_matrix((ns + 4 * nd, nv)); ub = []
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
            for h in range(H):                       # soft generator limits
                for g in on:
                    j = h * ng + g
                    A[r, j] = 1.0; A[r, nd + ns + j] = -1.0; ub.append(pmax[g] - refs[h][g]); r += 1
                    A[r, j] = -1.0; A[r, nd + ns + nd + j] = -1.0; ub.append(refs[h][g] - pmin[g]); r += 1
            A = A[:r]
            Aeq = lil_matrix((H, nv))
            for h in range(H):
                Aeq[h, h * ng:(h + 1) * ng] = 1.0
            bounds = []
            for h in range(H):
                for g in range(ng):
                    if g not in on:
                        bounds.append((0.0, 0.0)); continue
                    bounds.append((x[h][g] - tr[g], x[h][g] + tr[g]))   # trust region only
            bounds += [(0.0, None)] * ns + [(0.0, None)] * (2 * nd)
            self.lp += 1
            res = linprog(c, A_ub=A.tocsr(), b_ub=np.array(ub), A_eq=Aeq.tocsr(), b_eq=np.zeros(H),
                          bounds=bounds, method="highs")
            status.append(int(res.status))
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
        acc = ox < o0 - 1e-6
        self.last = dict(o0=o0, oplan=ox, status=status, accepted=bool(acc), move=float(np.abs(x[0] - delta).sum()) if acc else 0.0)
        return x[0] if acc else None
