"""
Fair Benchmarking Baselines & Non-Smooth / Multi-Grid Test Generators
=====================================================================
All baselines evaluate against the exact same `ThymusGate` (AC Newton-Raphson
with Q-limits, two-end branch MW/MVA limits, billed slack, and bus voltage/slack bounds)
so comparisons between HIS-ACO-GA, HIS-GA (ablation), PSO, GA, and SLSQP are 100% fair.
"""
from dataclasses import dataclass, field
import time
import numpy as np
from scipy.optimize import minimize
from typing import List, Optional, Sequence, Tuple

from queen_manager import ThymusGate, VerificationResult


# Non-smooth Valve-Point & POZ terms for IEEE 30-bus multi-modal stress benchmark
VALVE_TERMS_30: List[Tuple[float, float]] = [
    (22.0, 0.18),
    (20.0, 0.22),
    (18.0, 0.24),
    (16.0, 0.26),
    (15.0, 0.30),
    (15.0, 0.28),
]

# Prohibited Operating Zones (gen_index -> [(lo, hi), ...])
POZ_ZONES_30 = {
    1: [(48.0, 56.0)],   # G2 cannot operate inside [48, 56] MW
    2: [(28.0, 34.0)],   # G3 cannot operate inside [28, 34] MW
}


@dataclass
class BaselineReport:
    scenario_id: str
    algorithm: str
    feasible: bool
    cost: float
    total_over: float
    min_v_pu: float
    max_v_pu: float
    losses_mw: float
    slack_mw: float
    pg_full: np.ndarray
    nr_evals: int
    time_ms: float
    shed_mw: float = 0.0
    trace: List[float] = field(default_factory=list)


def _rank_ver(v: VerificationResult) -> tuple:
    return (0 if v.feasible else 1, v.cost if v.feasible else v.penalty_score)


def _make_gate(case, line_limit=30.0, limit_mode="MW", coeffs=None, valve_terms=None, load_scale=1.0, pd_override=None, qd_override=None, poz_zones=None):
    return ThymusGate(
        case, line_limit=line_limit, limit_mode=limit_mode,
        coeffs=coeffs, valve_terms=valve_terms,
        load_scale=load_scale, pd_override=pd_override, qd_override=qd_override,
        poz_zones=poz_zones,
    )


def run_pso_baseline(
    case: dict,
    scenario_id: str = "S1",
    line_limit: Optional[float] = 30.0,
    limit_mode: str = "MW",
    coeffs=None,
    valve_terms=None,
    load_scale: float = 1.0,
    pd_override=None,
    qd_override=None,
    poz_zones=None,
    seed: int = 0,
    swarm_size: int = 36,
    iters: int = 24,
) -> BaselineReport:
    """Physically consistent PSO with Deb's feasibility rule and warm-start NR."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    gate = _make_gate(case, line_limit, limit_mode, coeffs, valve_terms, load_scale, pd_override, qd_override, poz_zones)
    x0 = gate.enforce_treg_tolerance(case["gen"][gate.ctrl_pos, 1].copy())
    v0 = gate.verify(x0)
    v_warm = v0.pf_res["V"].copy() if v0.pf_res else None

    lb = gate.pmin[gate.ctrl_pos]
    ub = gate.pmax[gate.ctrl_pos]
    span = np.maximum(ub - lb, 1e-6)
    n_var = len(lb)

    X = lb[None, :] + rng.random((swarm_size, n_var)) * span[None, :]
    X[0] = x0
    X = np.array([gate.enforce_treg_tolerance(X[i]) for i in range(swarm_size)])
    V = rng.uniform(-0.15, 0.15, size=(swarm_size, n_var)) * span[None, :]

    pbest_x = X.copy()
    pbest_v = [gate.verify(X[i], v_init=v_warm) for i in range(swarm_size)]
    g_idx = min(range(swarm_size), key=lambda i: _rank_ver(pbest_v[i]))
    gbest_x = pbest_x[g_idx].copy()
    gbest_v = pbest_v[g_idx]
    if gbest_v.pf_res:
        v_warm = gbest_v.pf_res["V"].copy()
    trace = [float(gbest_v.cost if gbest_v.feasible else gbest_v.penalty_score)]

    w, c1, c2 = 0.55, 1.5, 1.8
    for _ in range(iters):
        r1 = rng.random((swarm_size, n_var))
        r2 = rng.random((swarm_size, n_var))
        V = np.clip(w * V + c1 * r1 * (pbest_x - X) + c2 * r2 * (gbest_x[None, :] - X), -0.35 * span, 0.35 * span)
        X = np.array([gate.enforce_treg_tolerance(X[i] + V[i]) for i in range(swarm_size)])

        for i in range(swarm_size):
            vi = gate.verify(X[i], v_init=v_warm)
            if _rank_ver(vi) < _rank_ver(pbest_v[i]):
                pbest_v[i] = vi
                pbest_x[i] = X[i].copy()
                if _rank_ver(vi) < _rank_ver(gbest_v):
                    gbest_v = vi
                    gbest_x = X[i].copy()
                    if vi.pf_res:
                        v_warm = vi.pf_res["V"].copy()
        trace.append(float(gbest_v.cost if gbest_v.feasible else gbest_v.penalty_score))

    ms = (time.perf_counter() - t0) * 1000.0
    return BaselineReport(
        scenario_id=scenario_id, algorithm="PSO-Valid",
        feasible=gbest_v.feasible, cost=float(gbest_v.cost), total_over=float(gbest_v.total_over),
        min_v_pu=float(gbest_v.min_v_pu), max_v_pu=float(gbest_v.max_v_pu),
        losses_mw=float(gbest_v.losses_mw), slack_mw=float(gbest_v.pg_full[gate.slack_pos]),
        pg_full=gbest_v.pg_full, nr_evals=gate.nr_evals, time_ms=ms, trace=trace,
    )


def run_ga_baseline(
    case: dict,
    scenario_id: str = "S1",
    line_limit: Optional[float] = 30.0,
    limit_mode: str = "MW",
    coeffs=None,
    valve_terms=None,
    load_scale: float = 1.0,
    pd_override=None,
    qd_override=None,
    poz_zones=None,
    seed: int = 0,
    pop_size: int = 36,
    gens: int = 24,
) -> BaselineReport:
    """Real-coded Genetic Algorithm baseline with Deb's feasibility rule."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    gate = _make_gate(case, line_limit, limit_mode, coeffs, valve_terms, load_scale, pd_override, qd_override, poz_zones)
    x0 = gate.enforce_treg_tolerance(case["gen"][gate.ctrl_pos, 1].copy())
    v0 = gate.verify(x0)
    v_warm = v0.pf_res["V"].copy() if v0.pf_res else None

    lb = gate.pmin[gate.ctrl_pos]
    ub = gate.pmax[gate.ctrl_pos]
    span = np.maximum(ub - lb, 1e-6)
    n_var = len(lb)

    pop = lb[None, :] + rng.random((pop_size, n_var)) * span[None, :]
    pop[0] = x0
    pop = np.array([gate.enforce_treg_tolerance(pop[i]) for i in range(pop_size)])
    vers = [gate.verify(pop[i], v_init=v_warm) for i in range(pop_size)]
    best_i = min(range(pop_size), key=lambda i: _rank_ver(vers[i]))
    best_x, best_v = pop[best_i].copy(), vers[best_i]
    if best_v.pf_res:
        v_warm = best_v.pf_res["V"].copy()
    trace = [float(best_v.cost if best_v.feasible else best_v.penalty_score)]

    def tourney():
        a, b = rng.integers(0, pop_size, size=2)
        return pop[a] if _rank_ver(vers[a]) <= _rank_ver(vers[b]) else pop[b]

    for g in range(gens):
        order = sorted(range(pop_size), key=lambda i: _rank_ver(vers[i]))
        nxt = [pop[order[0]].copy(), pop[order[1]].copy()]
        decay = 1.0 - 0.65 * (g / max(1, gens - 1))
        while len(nxt) < pop_size:
            p1, p2 = tourney(), tourney()
            if rng.random() < 0.85:
                alpha = rng.uniform(-0.15, 1.15, size=n_var)
                c = alpha * p1 + (1.0 - alpha) * p2
            else:
                c = p1.copy()
            mask = rng.random(n_var) < 0.45
            c = np.where(mask, c + rng.normal(0.0, 0.08 * decay * span), c)
            nxt.append(gate.enforce_treg_tolerance(c))
        pop = np.array(nxt[:pop_size])
        vers = [gate.verify(pop[i], v_init=v_warm) for i in range(pop_size)]
        cur_i = min(range(pop_size), key=lambda i: _rank_ver(vers[i]))
        if _rank_ver(vers[cur_i]) < _rank_ver(best_v):
            best_v = vers[cur_i]
            best_x = pop[cur_i].copy()
            if best_v.pf_res:
                v_warm = best_v.pf_res["V"].copy()
        trace.append(float(best_v.cost if best_v.feasible else best_v.penalty_score))

    ms = (time.perf_counter() - t0) * 1000.0
    return BaselineReport(
        scenario_id=scenario_id, algorithm="GA-Valid",
        feasible=best_v.feasible, cost=float(best_v.cost), total_over=float(best_v.total_over),
        min_v_pu=float(best_v.min_v_pu), max_v_pu=float(best_v.max_v_pu),
        losses_mw=float(best_v.losses_mw), slack_mw=float(best_v.pg_full[gate.slack_pos]),
        pg_full=best_v.pg_full, nr_evals=gate.nr_evals, time_ms=ms, trace=trace,
    )


def run_slsqp_baseline(
    case: dict,
    scenario_id: str = "S1",
    line_limit: Optional[float] = 30.0,
    limit_mode: str = "MW",
    coeffs=None,
    valve_terms=None,
    load_scale: float = 1.0,
    pd_override=None,
    qd_override=None,
    poz_zones=None,
    maxiter: int = 35,
) -> BaselineReport:
    """Deterministic SciPy SLSQP continuous nonlinear OPF baseline."""
    t0 = time.perf_counter()
    gate = _make_gate(case, line_limit, limit_mode, coeffs, valve_terms, load_scale, pd_override, qd_override, poz_zones)
    x0 = gate.enforce_treg_tolerance(case["gen"][gate.ctrl_pos, 1].copy())
    lb = gate.pmin[gate.ctrl_pos]
    ub = gate.pmax[gate.ctrl_pos]

    cache = {"x": None, "ver": None, "v_warm": None}
    best_feas = {"ver": None}
    best_any = {"ver": None}
    trace = []

    def eval_cached(x):
        xc = np.asarray(x, dtype=float)
        if cache["x"] is not None and np.allclose(xc, cache["x"], atol=1e-10, rtol=0):
            return cache["ver"]
        # Do NOT force POZ snap during smooth finite-diff steps unless evaluating exact point
        ver = gate.verify(xc, v_init=cache["v_warm"])
        cache["x"] = xc.copy()
        cache["ver"] = ver
        if ver.pf_res is not None:
            cache["v_warm"] = ver.pf_res["V"].copy()
        if best_any["ver"] is None or _rank_ver(ver) < _rank_ver(best_any["ver"]):
            best_any["ver"] = ver
        if ver.feasible and (best_feas["ver"] is None or ver.cost < best_feas["ver"].cost):
            best_feas["ver"] = ver
            trace.append(ver.cost)
        return ver

    def obj(x):
        v = eval_cached(x)
        return v.cost if v.converged else 1e9

    def ineq_all(x):
        v = eval_cached(x)
        if not v.converged or len(v.flow_vec) == 0:
            return np.full(len(gate.rate_vec) + 4, -100.0)
        flow_margin = v.rate_vec - v.flow_vec
        ps = float(v.pg_full[gate.slack_pos])
        slack_m = np.array([ps - gate.pmin[gate.slack_pos], gate.pmax[gate.slack_pos] - ps])
        volt_m = np.array([v.min_v_pu - float(np.min(gate.vmin)), float(np.max(gate.vmax)) - v.max_v_pu])
        return np.r_[flow_margin, slack_m, volt_m]

    eval_cached(x0)
    minimize(
        obj, x0, method="SLSQP",
        bounds=list(zip(lb.tolist(), ub.tolist())),
        constraints=[{"type": "ineq", "fun": ineq_all}],
        options={"maxiter": maxiter, "ftol": 1e-4, "eps": 1e-2},
    )

    final_ver = best_feas["ver"] or best_any["ver"]
    # If POZ zones are present, snap final SLSQP point cleanly onto allowed POZ boundary and re-verify!
    if poz_zones and final_ver is not None:
        snapped = gate.enforce_treg_tolerance(final_ver.pg_full[gate.ctrl_pos])
        final_ver = gate.verify(snapped)

    ms = (time.perf_counter() - t0) * 1000.0
    return BaselineReport(
        scenario_id=scenario_id, algorithm="SLSQP-OPF",
        feasible=final_ver.feasible, cost=float(final_ver.cost), total_over=float(final_ver.total_over),
        min_v_pu=float(final_ver.min_v_pu), max_v_pu=float(final_ver.max_v_pu),
        losses_mw=float(final_ver.losses_mw), slack_mw=float(final_ver.pg_full[gate.slack_pos]),
        pg_full=final_ver.pg_full, nr_evals=gate.nr_evals, time_ms=ms, trace=trace or [float(final_ver.cost)],
    )
