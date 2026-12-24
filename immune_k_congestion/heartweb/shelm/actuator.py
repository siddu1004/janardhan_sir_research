"""Immune-KS as the actuator of SHELM: build the snapshot (topology, dispatch, per-line ratings) and solve."""
from __future__ import annotations

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from congestion import make_outage_case  # noqa: E402
from immune_cells import ImmuneKSolver  # noqa: E402
from lymph_node_server import LymphNodeServer  # noqa: E402


def snapshot_case(case, line_out, gen_on, pg):
    """Case copy with the outages and trips of this step and the given dispatch as the starting point."""
    out = np.where(line_out)[0].tolist()
    c = make_outage_case(case, out) if out else {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
    off = np.where(~gen_on)[0]
    c["gen"][off, 7] = 0.0
    c["gen"][off, 8] = 0.0
    c["gen"][off, 9] = 0.0
    c["gen"][:, 1] = pg
    c["gen"][off, 1] = 0.0
    return c


class Actuator:
    def __init__(self, case, coeffs, rating):
        self.case, self.coeffs, self.rating = case, coeffs, rating
        self.solver = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False)
        self.calls, self.ms = 0, []

    def solve(self, pd, qd, line_out, gen_on, pg0, margin=0.0):
        c = snapshot_case(self.case, line_out, gen_on, pg0)
        rates = self.rating[~line_out] * (1 - margin)
        t0 = time.perf_counter()
        rep = self.solver.solve(c, "shelm", rates, coeffs=self.coeffs, pd_override=pd, qd_override=qd,
                                use_shed=False)       # redispatch only: every policy uses the same lever
        self.ms.append((time.perf_counter() - t0) * 1e3)
        self.calls += 1
        return rep

    def solve_rates(self, pd, qd, line_out, gen_on, pg0, rates):
        """Solve with an explicit per-line rate vector (full length; out-of-service lines dropped)."""
        c = snapshot_case(self.case, line_out, gen_on, pg0)
        t0 = time.perf_counter()
        rep = self.solver.solve(c, "shelm", rates[~line_out], coeffs=self.coeffs, pd_override=pd, qd_override=qd,
                                use_shed=False)
        self.ms.append((time.perf_counter() - t0) * 1e3)
        self.calls += 1
        return rep

    def solve_pso(self, pd, qd, line_out, gen_on, pg0, rates, seed=0):
        """Base paper's PSO (baselines.run_pso_baseline, default swarm 36 x 24) on the same gate and rates."""
        from baselines import run_pso_baseline
        c = snapshot_case(self.case, line_out, gen_on, pg0)
        t0 = time.perf_counter()
        rep = run_pso_baseline(c, line_limit=rates[~line_out], coeffs=self.coeffs, pd_override=pd, qd_override=qd,
                               seed=seed)
        self.ms.append((time.perf_counter() - t0) * 1e3)
        self.calls += 1
        return rep


# ----------------------------------------------------------------------------- paper 2 features

def check(case, rating_rates, line_out, gen_on, pg, pd, qd):
    """One AC power flow: True if every in-service line is within its (margin-reduced) rate."""
    from loadflow_nr import run_pf, PowerFlowError
    c = snapshot_case(case, line_out, gen_on, pg)
    try:
        r = run_pf(c, pg=c["gen"][:, 1], pd_override=pd, qd_override=qd)
    except PowerFlowError:
        return False
    f = np.maximum(np.abs(r["flows"]["Pf"]), np.abs(r["flows"]["Pt"]))
    return bool((f <= rating_rates[~line_out] + 1e-6).all())


class DendriticMemory:
    """Immune-KS disease memory: a learned antigen is not presented to the solver again.

    Antigen signature = (lines at risk, lines out, generators off, load level in 2% steps of the base load).
      1. Tolerance: if the security dispatch already in force still holds on the new forecast (one power
         flow), nothing is presented.
      2. Memory: if the signature (or the neighbouring load level) was solved before and its remedy
         holds on the new forecast (one power flow), the remedy is reused without a solve.
      3. Otherwise the antigen is presented: a full Immune-KS solve, and the remedy is stored.
    """

    def __init__(self, base_load, ed_first=False, refresh=None):
        self.base = base_load
        self.refresh = refresh             # Run 2: re-present a held remedy after this many tolerance steps
        self.streak = 0
        self.mem = {}
        self.ed_first = ed_first           # Run 2: stand down (clearance) when ED already holds on the forecast
        self.n = {"tolerance": 0, "memory": 0, "presented": 0, "clearance": 0}

    def sig(self, risk, line_out, gen_on, pd):
        return (tuple(np.where(risk)[0]), tuple(np.where(line_out)[0]), tuple(np.where(~gen_on)[0]),
                int(round(pd.sum() / (0.02 * self.base))))

    def respond(self, act, current, risk, pd, qd, line_out, gen_on, pg0, rates):
        if self.ed_first and check(act.case, rates, line_out, gen_on, pg0, pd, qd):
            self.n["clearance"] += 1
            return pg0.copy()
        fresh = self.refresh is not None and self.streak >= self.refresh
        if current is not None and not fresh and check(act.case, rates, line_out, gen_on, current, pd, qd):
            self.n["tolerance"] += 1
            self.streak += 1
            return current
        self.streak = 0
        s = self.sig(risk, line_out, gen_on, pd)
        for k in (s, s[:3] + (s[3] - 1,), s[:3] + (s[3] + 1,)):
            if k in self.mem and check(act.case, rates, line_out, gen_on, self.mem[k], pd, qd):
                self.n["memory"] += 1
                return self.mem[k]
        rep = act.solve_rates(pd, qd, line_out, gen_on, pg0, rates)
        self.n["presented"] += 1
        if rep.feasible:                       # only a cure is remembered
            self.mem[s] = rep.pg_full.copy()
        return rep


def intensity_rates(rating, score, theta, alarm_or_seen, m_min=0.01, m_max=0.06, s_hi=1.0, m_base=0.0):
    """Photoelectric analogy: the gate (score above the per-line work function theta) decides WHETHER a line
    is protected; the intensity I = (score - theta) / (s_hi - theta) in [0, 1] decides HOW MUCH. Only lines in
    alarm get a margin m = m_min + (m_max - m_min) I; other lines keep the base margin m_base."""
    I = np.clip((score - theta) / np.maximum(s_hi - theta, 1e-6), 0.0, 1.0)
    m = np.where(alarm_or_seen, m_min + (m_max - m_min) * I, m_base)
    return rating * (1 - m)
