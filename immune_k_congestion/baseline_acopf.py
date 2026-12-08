"""
AC-OPF yardstick for the revised manuscript (Sec. VII-E)
========================================================
Independent interior-point AC optimal power flow: the MATPOWER primal-dual interior-point solver
(PIPS, OPF_ALG=560) as bundled in pandapower 3.5.4 (`pandapower.pypower.opf`), run directly on the
same PyPower case data, cost coefficients, load, voltage band and line limits as Immune-KS.

Two variants:
  fixed : generator-bus voltage magnitudes pinned to the case set-points (Vmin = Vmax = VG).
          Same decision space as Immune-KS (active-power re-dispatch only) -> apples-to-apples gap.
  free  : generator voltages free inside the bus voltage band -> lower bound on cost.

Line limit: OPF_FLOW_LIM=1 (active power) applies |Pf| <= rate and |Pt| <= rate on every branch,
i.e. exactly the MW both-ends limit Immune-KS enforces. An MVA variant (OPF_FLOW_LIM=0) is also run.

Every OPF dispatch is re-checked through Immune-KS's own AC Newton-Raphson gate (`ThymusGate.verify`)
so both tools are shown to use the same network model.

Compatibility note: pandapower 3.5.4 calls `.H` on a scipy sparse matrix in `d2Sbr_dV2`; that
attribute was removed in scipy 1.18. We substitute an identical function using `.conj().T` at import
time (library files are not modified).

Usage:  python baseline_acopf.py
Outputs: results/baseline_acopf.md, results/baseline_acopf.csv
"""
import csv
import os
import sys
import time
from statistics import median

# One BLAS thread, as in case2_ieee57.py: multithreaded BLAS on these small matrices only adds overhead
# and makes wall-clock times incomparable across scripts.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np
from numpy import conj, ones
from scipy.sparse import csr_matrix

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from pandapower.pypower.opf import opf
from pandapower.pypower.ppoption import ppoption
from pandapower.pypower import idx_bus, idx_gen, idx_brch
import pandapower.pypower.d2Sbr_dV2 as _pp_d2s
import pandapower.pypower.d2ASbr_dV2 as _pp_d2as
import pandapower.pypower.opf_hessfcn as _pp_hess

from loadflow_nr import load_case30, load_case57, run_pf
from congestion import PAPER_COST
from queen_manager import ThymusGate, evaluate_cost
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver


def _d2Sbr_dV2(Cbr, Ybr, V, lam):
    """MATPOWER d2Sbr_dV2 (Zimmerman TN2), identical to pandapower's but scipy>=1.18 safe."""
    nb, nl = len(V), len(lam)
    ib, il = range(nb), range(nl)
    diaglam = csr_matrix((lam, (il, il)))
    diagV = csr_matrix((V, (ib, ib)))
    A = Ybr.conj().T * diaglam * Cbr
    B = conj(diagV) * A * diagV
    D = csr_matrix(((A * V) * conj(V), (ib, ib)))
    E = csr_matrix(((A.T * conj(V) * V), (ib, ib)))
    F = B + B.T
    G = csr_matrix((ones(nb) / abs(V), (ib, ib)))
    Hva = 1j * G * (B - B.T - D + E)
    return F - D - E, Hva.T, Hva, G * F * G


for _mod in (_pp_d2s, _pp_d2as, _pp_hess):
    if hasattr(_mod, "d2Sbr_dV2"):
        _mod.d2Sbr_dV2 = _d2Sbr_dV2


def _pad(a, ncol):
    out = np.zeros((a.shape[0], ncol))
    out[:, :a.shape[1]] = a
    return out


def _build_ppc(case, line_limit, coeffs, load_scale, v_mode, pd_override=None, qd_override=None,
               q_pinned=None):
    bus = _pad(case["bus"], idx_bus.bus_cols)
    gen = _pad(case["gen"], idx_gen.gen_cols)
    br = _pad(case["branch"], idx_brch.branch_cols)
    m = {int(b): i for i, b in enumerate(case["bus"][:, 0])}
    bus[:, idx_bus.BUS_I] = [m[int(b)] for b in case["bus"][:, 0]]
    gen[:, idx_gen.GEN_BUS] = [m[int(b)] for b in case["gen"][:, 0]]
    br[:, idx_brch.F_BUS] = [m[int(b)] for b in case["branch"][:, 0]]
    br[:, idx_brch.T_BUS] = [m[int(b)] for b in case["branch"][:, 1]]
    bus[:, idx_bus.PD] = case["bus"][:, 2] * load_scale if pd_override is None else pd_override
    bus[:, idx_bus.QD] = case["bus"][:, 3] * load_scale if qd_override is None else qd_override

    # Line limits on in-service branches (scalar or per-branch vector over in-service rows)
    on = br[:, idx_brch.BR_STATUS] > 0
    if np.ndim(line_limit) == 0:
        br[on, idx_brch.RATE_A] = float(line_limit)
    else:
        br[on, idx_brch.RATE_A] = np.asarray(line_limit, float)

    if v_mode in ("fixed", "fixed_strict"):
        q_pinned = q_pinned or {}
        for g in range(len(gen)):
            if gen[g, idx_gen.GEN_STATUS] <= 0:
                continue
            if g in q_pinned:      # PQ-switched unit: Q held at its limit, |V| free in band
                gen[g, idx_gen.QMIN] = gen[g, idx_gen.QMAX] = q_pinned[g]
            else:                  # PV unit: |V| held at set-point
                b = int(gen[g, idx_gen.GEN_BUS])
                bus[b, idx_bus.VMIN] = bus[b, idx_bus.VMAX] = gen[g, idx_gen.VG]
    elif v_mode != "free":
        raise ValueError("v_mode must be 'fixed', 'fixed_strict' or 'free'")

    gencost = np.array([[2, 0, 0, 3, a, b, c] for a, b, c in coeffs], float)
    return {"baseMVA": case["baseMVA"], "bus": bus, "gen": gen, "branch": br,
            "gencost": gencost, "version": "2"}


def _base_q_limited(case, load_scale, pd_override, qd_override, pg=None):
    """PV->PQ pattern of a plain AC power flow (set-point voltages) at dispatch `pg` (default: the
    case's own dispatch) - independent of any re-dispatch method: {gen index: Q limit hit (MVAr)}."""
    pf = run_pf(case, pg=pg, load_scale=load_scale, enforce_q_limits=True,
                pd_override=pd_override, qd_override=qd_override)
    gen = case["gen"]
    lim = set(int(b) for b in pf["q_limited_buses"])
    out = {}
    for g in range(len(gen)):
        if int(gen[g, 0]) in lim:
            q = float(pf["Qg"][g])
            out[g] = float(gen[g, 3]) if abs(q - gen[g, 3]) < abs(q - gen[g, 4]) else float(gen[g, 4])
    return out


def _opf_once(case, line_limit, limit_mode, coeffs, load_scale, v_mode, pd_override, qd_override, q_pinned):
    ppc = _build_ppc(case, line_limit, coeffs, load_scale, v_mode, pd_override, qd_override, q_pinned)
    flow_lim = {"MW": 1, "MVA": 0}[limit_mode.upper()]
    opt = ppoption(OPF_FLOW_LIM=flow_lim, VERBOSE=0, PF_DC=False, INIT="flat")
    return opf(ppc, opt)


def solve_acopf(case, line_limit=30.0, limit_mode="MW", coeffs=None, load_scale=1.0,
                v_mode="fixed", pd_override=None, qd_override=None, max_switch_iter=6):
    """Interior-point AC-OPF (MATPOWER PIPS). Returns dict:
    feasible, cost, pg_full, vg, time_ms, solver, status, iterations, q_switched.

    v_mode:
      "fixed"        generator |V| at set-point with standard PV->PQ switching: a unit whose Q reaches a
                     limit holds Q there and its |V| is released (same rule as the AC power flow used by
                     the proposed method). Switched set seeded from a base-case power flow, then iterated
                     until the OPF's own Q-limit pattern is stable.
      "fixed_strict" every generator |V| pinned, Q limits enforced (no switching) - stricter than any
                     power flow; reported for transparency only.
      "free"         generator |V| free in the bus band (cost lower bound).
    """
    coeffs = coeffs if coeffs is not None else case.get("coeffs", PAPER_COST)
    gen = case["gen"]
    t0 = time.perf_counter()
    if v_mode != "fixed":
        r = _opf_once(case, line_limit, limit_mode, coeffs, load_scale, v_mode, pd_override, qd_override, {})
        q_pinned, n_iter, seed_used = {}, 1, ""
    else:
        r, q_pinned, n_iter, seed_used = _solve_pvpq(case, line_limit, limit_mode, coeffs, load_scale,
                                                     pd_override, qd_override, max_switch_iter)
    ms = (time.perf_counter() - t0) * 1e3
    pg = r["gen"][:, idx_gen.PG].copy()
    gb = r["gen"][:, idx_gen.GEN_BUS].astype(int)
    out = r.get("raw", {}).get("output", {}) if isinstance(r.get("raw"), dict) else {}
    return {
        "feasible": bool(r["success"]),
        "cost": float(evaluate_cost(pg, coeffs)),
        "pg_full": pg,
        "vg": r["bus"][gb, idx_bus.VM].copy(),
        "time_ms": ms,
        "solver": "MATPOWER PIPS (pandapower 3.5.4)",
        "status": "converged" if r["success"] else "failed",
        "iterations": int(out.get("iterations", -1)) if isinstance(out, dict) else -1,
        "q_switched": sorted(int(gen[g, 0]) for g in q_pinned),
        "switch_rounds": n_iter,
        "pvpq_seed": seed_used,
    }


def _solve_pvpq(case, line_limit, limit_mode, coeffs, load_scale, pd_override, qd_override, max_switch_iter):
    """Fixed-voltage OPF with PV->PQ switching. Seeds tried in order (none uses the proposed method):
      1. Q-limit pattern of a power flow at the case's own dispatch;
      2. Q-limit pattern of a power flow (set-point voltages) at the free-voltage OPF dispatch."""
    gen = case["gen"]
    seeds = [("base-case PF", lambda: _base_q_limited(case, load_scale, pd_override, qd_override))]

    def _seed2():
        rf = _opf_once(case, line_limit, limit_mode, coeffs, load_scale, "free", pd_override, qd_override, {})
        if not rf["success"]:
            return None
        return _base_q_limited(case, load_scale, pd_override, qd_override, pg=rf["gen"][:, idx_gen.PG].copy())
    seeds.append(("PF at free-V OPF dispatch", _seed2))

    best = None
    for name, mk in seeds:
        seed = mk()
        if seed is None:
            continue
        r, q_pinned, n_iter = _pvpq_iterate(case, line_limit, limit_mode, coeffs, load_scale,
                                            pd_override, qd_override, seed, max_switch_iter)
        best = (r, q_pinned, n_iter, name)
        if r["success"]:
            break
    return best


def _pvpq_iterate(case, line_limit, limit_mode, coeffs, load_scale, pd_override, qd_override, q_pinned,
                  max_switch_iter):
    gen = case["gen"]
    n_iter = 0
    while True:
        n_iter += 1
        r = _opf_once(case, line_limit, limit_mode, coeffs, load_scale, "fixed", pd_override, qd_override, q_pinned)
        if not r["success"] or n_iter >= max_switch_iter:
            break
        qg = r["gen"][:, idx_gen.QG]
        new = dict(q_pinned)
        for g in range(len(gen)):
            if g in q_pinned:
                continue
            if qg[g] >= gen[g, 3] - 1e-4:
                new[g] = float(gen[g, 3])
            elif qg[g] <= gen[g, 4] + 1e-4:
                new[g] = float(gen[g, 4])
        if new == q_pinned:
            break
        q_pinned = new
    return r, q_pinned, n_iter


def gate_check(case, res, line_limit, limit_mode, coeffs, load_scale):
    """Re-run an OPF dispatch through Immune-KS's AC-NR gate. For free-V results the case's
    generator set-points are replaced by the OPF voltages."""
    c = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
    c["gen"][:, 5] = res["vg"]
    g = ThymusGate(c, line_limit=line_limit, limit_mode=limit_mode, coeffs=coeffs, load_scale=load_scale)
    v = g.verify(res["pg_full"][g.ctrl_pos])
    return v


# ----------------------------------------------------------------------------- study

def _case57():
    c = load_case57()
    c["bus"][:, 12] = 0.93   # same widened band as case2_ieee57.py, all methods
    c["bus"][:, 11] = 1.07
    return c


CASES = [
    # name, loader, limit, coeffs-fn, load scales
    ("IEEE 30-bus (Case 1)", load_case30, 30.0, lambda c: PAPER_COST, (0.90, 1.00, 1.10, 1.20)),
    ("IEEE 57-bus (Case 2)", _case57, 140.0, lambda c: c["coeffs"], (0.95, 1.00, 1.05)),
]
N_TIME = 5   # timed repeats after one warm-up (median reported)


def _ours(case, limit, coeffs, ls):
    def once():
        return ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            case, f"acopf_cmp_{ls}", limit, "MW", coeffs=coeffs, load_scale=ls, seed=0)
    once()  # warm-up
    runs = [once() for _ in range(N_TIME)]
    r = runs[0]
    return r, median(x.time_ms for x in runs)


def _opf_timed(case, limit, mode, coeffs, ls, v_mode):
    solve_acopf(case, limit, mode, coeffs, ls, v_mode)  # warm-up
    runs = [solve_acopf(case, limit, mode, coeffs, ls, v_mode) for _ in range(N_TIME)]
    r = runs[0]
    r["time_ms"] = median(x["time_ms"] for x in runs)
    return r


def main():
    rows = []
    for name, loader, limit, cf, scales in CASES:
        case = loader()
        coeffs = cf(case)
        for ls in scales:
            ik, ik_ms = _ours(case, limit, coeffs, ls)
            # Independent fresh AC power flow of the proposed dispatch (not the solver's own flag)
            g_ik = ThymusGate(case, line_limit=limit, limit_mode="MW", coeffs=coeffs, load_scale=ls)
            v_ik = g_ik.verify(ik.pg_full[g_ik.ctrl_pos])
            rows.append({"case": name, "load": ls, "method": "Proposed (Immune-KS)", "limit": "MW both ends",
                         "feasible": bool(ik.feasible), "cost": float(ik.cost), "ac_flows": int(ik.nr_evals),
                         "time_ms": ik_ms, "gate_feasible": bool(v_ik.feasible), "gate_cost": float(v_ik.cost),
                         "gap_pct": 0.0, "shed_mw": float(ik.shed_mw), "q_switched_buses": ""})
            variants = [("AC-OPF, gen V fixed (PV/PQ)", "MW", "fixed"), ("AC-OPF, gen V free", "MW", "free"),
                        ("AC-OPF, all gen V pinned (strict)", "MW", "fixed_strict")]
            if ls == 1.00:
                variants.append(("AC-OPF, gen V fixed (PV/PQ), MVA limit", "MVA", "fixed"))
            for label, mode, vm in variants:
                r = _opf_timed(case, limit, mode, coeffs, ls, vm)
                chk = gate_check(case, r, limit, "MW", coeffs, ls) if r["feasible"] else None
                rows.append({
                    "case": name, "load": ls, "method": label,
                    "limit": "MW both ends" if mode == "MW" else "MVA both ends",
                    "feasible": r["feasible"], "cost": r["cost"], "ac_flows": "n/a",
                    "time_ms": r["time_ms"],
                    "gate_feasible": bool(chk.feasible) if chk else False,
                    "gate_cost": float(chk.cost) if chk else float("nan"),
                    "gap_pct": 100.0 * (ik.cost - r["cost"]) / r["cost"] if (r["feasible"] and ik.feasible) else float("nan"),
                    "shed_mw": 0.0,
                    "q_switched_buses": " ".join(map(str, r.get("q_switched", []))) +
                                        (f" (seed: {r['pvpq_seed']})" if r.get("pvpq_seed") else ""),
                })
                print(f"{name} {ls:.2f}x {label:32s} ok={r['feasible']} cost={r['cost']:.2f} "
                      f"gate_ok={rows[-1]['gate_feasible']} ours={ik.cost:.2f} gap={rows[-1]['gap_pct']:.3f}%")
    _write(rows)


def _write(rows):
    os.makedirs(os.path.join(DIR, "results"), exist_ok=True)
    keys = list(rows[0].keys())
    with open(os.path.join(DIR, "results", "baseline_acopf.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)

    L = ["# AC-OPF yardstick (Sec. VII-E)", "",
         "Solver: MATPOWER primal-dual interior point (PIPS) bundled in pandapower 3.5.4, run on the same "
         "PyPower case data, cost coefficients, load and voltage band as the proposed method. "
         "`fixed` pins generator-bus |V| to the case set-points (same decision space as the proposed method); "
         "`free` lets them move inside the voltage band (lower bound). Line limit: |Pf| and |Pt| <= rate "
         "(OPF_FLOW_LIM=1), identical to the proposed method; an MVA variant is shown at 1.00x. "
         "`Gate check` re-runs each OPF dispatch through the proposed method's own AC Newton-Raphson power flow "
         "(MW both-ends limit). Gap = (proposed - OPF) / OPF. Times are medians of "
         f"{N_TIME} runs after one warm-up, all serial.", "",
         "`fixed (PV/PQ)` uses the standard power-flow rule: a generator whose Q reaches a limit holds Q there "
         "and its |V| is released; the switched set is seeded from a base-case power flow (not from the proposed "
         "method) and iterated until the OPF's own Q-limit pattern is stable. `strict` pins every generator |V| "
         "with Q limits enforced, which is stricter than any power flow, and is shown only for transparency.", "",
         "| Case | Load | Method | Limit | OPF converged | Cost ($/hr) | Gap of proposed (%) | Gate check | Gate cost ($/hr) | AC flows | Time (ms) | PQ-switched gen buses |",
         "|---|---:|---|---|---|---:|---:|---|---:|---:|---:|---|"]
    for r in rows:
        gap = "—" if r["method"].startswith("Proposed") else (f"{r['gap_pct']:+.3f}" if np.isfinite(r["gap_pct"]) else "n/a")
        L.append(f"| {r['case']} | {r['load']:.2f}x | {r['method']} | {r['limit']} | "
                 f"{'yes' if r['feasible'] else 'NO'} | {r['cost']:,.2f} | {gap} | "
                 f"{'feasible' if r['gate_feasible'] else 'VIOLATES'} | {r['gate_cost']:,.2f} | "
                 f"{r['ac_flows']} | {r['time_ms']:.1f} | {r['q_switched_buses']} |")
    with open(os.path.join(DIR, "results", "baseline_acopf.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("wrote results/baseline_acopf.{md,csv}")


if __name__ == "__main__":
    main()
