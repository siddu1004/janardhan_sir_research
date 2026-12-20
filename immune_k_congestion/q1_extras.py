"""Extra runs for the Q1 submission plan (E1, E3, E6, E8, E9).

python q1_extras.py e1|e3|e6|e8|e9    -> results/q1_<id>.csv
Single BLAS thread, serial. Fresh seeds 100-129 (E9 plan item) everywhere a seed is used.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"
import csv, sys, time
import numpy as np
from scipy.optimize import linprog

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from loadflow_nr import load_case30, load_case118, load_case300
from congestion import PAPER_COST, make_outage_case
from queen_manager import ThymusGate
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver
from ablation import _prepare_case57

SEEDS = list(range(100, 130))
RES = os.path.join(DIR, "results")


def ctrl_x(case, g):
    return case["gen"][:, 1].astype(float)[g.ctrl_pos].copy()


def ik(case, lim, coeffs, ls=1.0, seed=100):
    t0 = time.perf_counter()
    r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
        case, f"q1_{seed}", lim, "MW", coeffs=coeffs, load_scale=ls, seed=seed)
    return r, (time.perf_counter() - t0) * 1e3


def slp(case, lim, coeffs, ls=1.0, guard=0.005, polish=True, **kw):
    """Two-phase SLP: phase 1 with a 0.5% guard reaches feasibility; phase 2 restarts from it with
    the 0.02% guard Immune-KS uses and accepts only cheaper feasible steps."""
    r = _slp(case, lim, coeffs, ls, guard=guard, **kw)
    if polish and r["feasible"]:
        kw2 = dict(kw); kw2["x0"] = r["x"]
        r2 = _slp(case, lim, coeffs, ls, guard=0.0002, **kw2)
        if r2["feasible"] and r2["cost"] <= r["cost"]:
            r2["flows"] += r["flows"]; r2["ms"] += r["ms"]; return r2
    return r


def _slp(case, lim, coeffs, ls=1.0, guard=0.005, max_it=200, tol=1e-3, h=1.0, pd=None, qd=None, x0=None, ramp=None):
    """Classical sequential LP: finite-difference AC sensitivities, trust region, AC check per step.
    Optional: load override (pd, qd), start point x0, per-generator ramp limit around x0."""
    g = ThymusGate(case, line_limit=lim, limit_mode="MW", coeffs=coeffs, load_scale=ls, pd_override=pd, qd_override=qd)
    t0 = time.perf_counter()
    lo, hi = g.pmin[g.ctrl_pos].copy(), g.pmax[g.ctrl_pos].copy()
    x = ctrl_x(case, g) if x0 is None else np.asarray(x0, float).copy()
    if ramp is not None:
        lo, hi = np.maximum(lo, x - ramp), np.minimum(hi, x + ramp)
    x = np.clip(x, lo, hi)
    v, n = g.verify(x), 1
    if not v.converged:
        return dict(feasible=False, cost=np.nan, flows=n, ms=(time.perf_counter() - t0) * 1e3, x=x, pg_full=None)
    rad = 0.25 * (hi - lo).max(); rad_max = 0.5 * (hi - lo).max()
    for _ in range(max_it):
        S, dPs, dC = [], [], []
        for j in range(len(x)):
            xp = x.copy(); step = h if x[j] + h <= hi[j] else -h
            xp[j] += step
            vj = g.verify(xp); n += 1
            if vj.flow_vec.size != v.flow_vec.size:      # trial flow diverged: try the other direction
                xp[j] -= 2 * step; step = -step
                vj = g.verify(xp); n += 1
            if vj.flow_vec.size != v.flow_vec.size:      # still diverged: no sensitivity for this generator
                S.append(np.zeros_like(v.flow_vec)); dPs.append(0.0); dC.append(0.0); continue
            S.append((vj.flow_vec - v.flow_vec) / step)
            dPs.append((vj.pg_full[g.slack_pos] - v.pg_full[g.slack_pos]) / step)
            dC.append((vj.cost - v.cost) / step)
        S, dPs, dC = np.array(S).T, np.array(dPs), np.array(dC)
        rate = v.rate_vec * (1 - guard)
        mon = v.flow_vec > 0.7 * v.rate_vec
        ps = v.pg_full[g.slack_pos]
        A = np.vstack([S[mon], dPs[None, :], -dPs[None, :]])
        b = np.concatenate([rate[mon] - v.flow_vec[mon], [g.pmax[g.slack_pos] - ps, ps - g.pmin[g.slack_pos]]])
        bnds = [(max(lo[j] - x[j], -rad), min(hi[j] - x[j], rad)) for j in range(len(x))]
        lp = linprog(dC, A_ub=A, b_ub=b, bounds=bnds, method="highs")
        if lp.status != 0:
            # linearisation infeasible inside the trust region: minimise the linearised overload
            k = A.shape[0]
            c2 = np.concatenate([np.zeros(len(x)), np.ones(k)])
            A2 = np.hstack([A, -np.eye(k)])
            lp = linprog(c2, A_ub=A2, b_ub=b, bounds=bnds + [(0, None)] * k, method="highs")
            if lp.status != 0:
                break
        d = lp.x[:len(x)]
        vn = g.verify(x + d); n += 1
        if vn.flow_vec.size != v.flow_vec.size:
            rad *= 0.5
            if rad < tol:
                break
            continue
        better = (vn.feasible and (not v.feasible or vn.cost < v.cost - 1e-6)) or \
                 (not v.feasible and vn.total_over < v.total_over - 1e-6)
        if better:
            on_edge = np.any(np.abs(d) >= rad - 1e-9)
            x, v = x + d, vn
            if on_edge:
                rad = min(2.0 * rad, rad_max)   # expand after a good step that hit the trust boundary
        else:
            rad *= 0.5
            if rad < tol:
                break
    return dict(feasible=bool(v.feasible), cost=float(v.cost), flows=n, ms=(time.perf_counter() - t0) * 1e3,
                x=x, pg_full=v.pg_full)


def base_fmax(case, coeffs):
    g = ThymusGate(case, line_limit=1e9, limit_mode="MW", coeffs=coeffs)
    return float(g.verify(ctrl_x(case, g)).flow_vec.max())


def systems():
    c30, c57, c118 = load_case30(), _prepare_case57(), load_case118()
    return [("30-bus", c30, 30.0, PAPER_COST), ("57-bus", c57, 140.0, c57["coeffs"]),
            ("118-bus", c118, base_fmax(c118, c118["coeffs"]) / 1.10, c118["coeffs"])]


def write(name, rows):
    p = os.path.join(RES, f"q1_{name}.csv")
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("wrote", p, flush=True)


def e1():
    rows = []
    for name, case, lim, co in systems():
        ik(case, lim, co, seed=0)  # warm-up
        ikr = [ik(case, lim, co, seed=s) for s in SEEDS[:10]]
        s = slp(case, lim, co)
        ikc = float(np.mean([r.cost for r, _ in ikr]))
        rows.append(dict(system=name, limit=round(lim, 2),
                         ik_feasible=sum(r.feasible for r, _ in ikr), ik_cost=round(ikc, 2),
                         ik_flows=round(np.mean([r.nr_evals for r, _ in ikr]), 1), ik_ms=round(np.median([m for _, m in ikr]), 1),
                         slp_feasible=s["feasible"], slp_cost=round(s["cost"], 2), slp_flows=s["flows"], slp_ms=round(s["ms"], 1),
                         gap_pct=round(100 * (s["cost"] - ikc) / ikc, 4)))
        print(rows[-1], flush=True)
    write("e1_slp", rows)


def e3():
    """N-1 sweep started from the cured N-0 dispatch (Immune-KS, seed 100) for both methods.
    SLP: phase 1 only (restoration), 60 iterations; it has no load-shedding stage."""
    rows = []
    for name, case, lim, co in systems():
        cur, _ = ik(case, lim, co, seed=100)
        cc = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in case.items()}
        cc["gen"][:, 1] = cur.pg_full
        for i in range(len(cc["branch"])):
            oc = make_outage_case(cc, [i])
            br = cc["branch"][i, :2].astype(int)
            g = ThymusGate(oc, line_limit=lim, limit_mode="MW", coeffs=co)
            try:
                v0 = g.verify(ctrl_x(oc, g)); status = "ok" if v0.feasible else ("violation" if v0.converged else "no-converge")
            except Exception:
                status = "no-converge"
            try:
                r, ms = ik(oc, lim, co, seed=100)
                ikf, shed, ikc = bool(r.feasible), float(r.shed_mw), float(r.cost)
            except Exception:
                ikf, shed, ikc, ms = False, np.nan, np.nan, np.nan
            try:
                sl = slp(oc, lim, co, max_it=60, polish=False)
            except Exception:
                sl = dict(feasible=False, cost=np.nan, flows=0, ms=np.nan)
            rows.append(dict(system=name, branch=f"{br[0]}-{br[1]}", n0_status=status, ik_feasible=ikf,
                             ik_shed_mw=round(shed, 2), ik_cost=round(ikc, 2), ik_ms=round(ms, 1),
                             slp_feasible=sl["feasible"], slp_cost=round(sl["cost"], 2), slp_flows=sl["flows"]))
        print(name, "done", flush=True)
    write("e3_n1", rows)


def e1b():
    """SLP against Immune-KS across 30-bus load levels, and the hard 57-bus 1.05x case."""
    c30, c57 = load_case30(), _prepare_case57()
    rows = []
    for name, case, lim, co, ls in [("30-bus", c30, 30.0, PAPER_COST, x) for x in (0.9, 1.0, 1.1, 1.2)] + \
            [("57-bus", c57, 140.0, c57["coeffs"], 1.05)]:
        ik(case, lim, co, ls, seed=0)
        rr = [ik(case, lim, co, ls, seed=s) for s in SEEDS[:10]]
        sl = slp(case, lim, co, ls)
        fc = [r.cost for r, _ in rr if r.feasible]
        rows.append(dict(system=name, load=ls, ik_cost=round(np.mean(fc), 2), ik_flows=round(np.mean([r.nr_evals for r, _ in rr]), 1),
                         slp_feasible=sl["feasible"], slp_cost=round(sl["cost"], 2), slp_flows=sl["flows"], slp_ms=round(sl["ms"]),
                         gap_pct=round(100 * (sl["cost"] - np.mean(fc)) / np.mean(fc), 4)))
        print(rows[-1], flush=True)
    write("e1b_load", rows)


def e8():
    c118, c300 = load_case118(), load_case300()
    c300["bus"][:, 12], c300["bus"][:, 11] = 0.87, 1.09
    rows = []
    for name, case in (("118-bus", c118), ("300-bus", c300)):
        f0 = base_fmax(case, case["coeffs"])
        for X in (1.10, 1.25, 1.50):
            lim = f0 / X
            ik(case, lim, case["coeffs"], seed=0)
            ikr = [ik(case, lim, case["coeffs"], seed=s) for s in SEEDS[:10]]
            s = slp(case, lim, case["coeffs"])
            fc = [r.cost for r, _ in ikr if r.feasible]
            rows.append(dict(system=name, severity=X, ik_feasible=f"{len(fc)}/10",
                             ik_cost=round(np.mean(fc), 2) if fc else "", ik_shed_mw=round(np.mean([r.shed_mw for r, _ in ikr]), 2),
                             ik_ms=round(np.median([m for _, m in ikr]), 1), slp_feasible=s["feasible"],
                             slp_cost=round(s["cost"], 2), slp_flows=s["flows"]))
            print(rows[-1], flush=True)
    write("e8_severity", rows)


def e9():
    c30, c57, c118 = load_case30(), _prepare_case57(), load_case118()
    sets = [("30-bus 1.00x", c30, 30.0, PAPER_COST, 1.0), ("57-bus 1.00x", c57, 140.0, c57["coeffs"], 1.0),
            ("57-bus 1.05x", c57, 140.0, c57["coeffs"], 1.05),
            ("118-bus X=1.10", c118, base_fmax(c118, c118["coeffs"]) / 1.10, c118["coeffs"], 1.0)]
    rows = []
    for name, case, lim, co, ls in sets:
        ik(case, lim, co, ls, seed=0)
        rr = [ik(case, lim, co, ls, seed=s) for s in SEEDS]
        fc = [r.cost for r, _ in rr if r.feasible]
        rows.append(dict(case=name, seeds="100-129", feasible=f"{len(fc)}/30",
                         cost_mean=round(np.mean(fc), 2), cost_std=round(np.std(fc, ddof=1), 2),
                         flows=round(np.mean([r.nr_evals for r, _ in rr]), 1), median_ms=round(np.median([m for _, m in rr]), 1)))
        print(rows[-1], flush=True)
    write("e9_fresh", rows)


def e6():
    import pandapower as pp
    import pandapower.networks as pn
    from pandapower.converter.pypower.to_ppc import to_ppc
    nets = [("case1354pegase", pn.case1354pegase), ("case1888rte", pn.case1888rte),
            ("case2848rte", pn.case2848rte), ("case2869pegase", pn.case2869pegase), ("GBnetwork", pn.GBnetwork)]
    keys = ["system", "buses", "gens", "feasible", "flows", "median_s", "note"]
    rows = []
    for name, fn in nets:
        row = dict.fromkeys(keys, ""); row["system"] = name
        try:
            net = fn(); pp.runpp(net)
            ppc = to_ppc(net, init="results", trafo_model="pi")
            case = {"baseMVA": float(ppc["baseMVA"]), "bus": np.array(ppc["bus"][:, :13].real, float),
                    "gen": np.array(ppc["gen"][:, :21].real, float), "branch": np.array(ppc["branch"][:, :13].real, float)}
            case["bus"][:, 0] += 1; case["gen"][:, 0] += 1; case["branch"][:, :2] += 1
            ng = len(case["gen"])
            case["coeffs"] = [(0.01, 20.0, 0.0)] * ng  # uniform quadratic cost: these files carry no comparable cost data
            case["enforce_q_limits"] = False
            case["bus"][:, 12] = np.minimum(case["bus"][:, 12], case["bus"][:, 7].min() - 0.01)
            case["bus"][:, 11] = np.maximum(case["bus"][:, 11], case["bus"][:, 7].max() + 0.01)
            row.update(buses=len(case["bus"]), gens=ng)
            lim = base_fmax(case, case["coeffs"]) / 1.10
            ik(case, lim, case["coeffs"], seed=0)
            rr = [ik(case, lim, case["coeffs"], seed=s) for s in SEEDS[:3]]
            row.update(feasible=f"{sum(r.feasible for r, _ in rr)}/3", flows=round(np.mean([r.nr_evals for r, _ in rr]), 1),
                       median_s=round(np.median([m for _, m in rr]) / 1e3, 2))
        except Exception as ex:
            row["note"] = f"{type(ex).__name__}: {str(ex)[:80]}"
        rows.append(row); print(row, flush=True)
    write("e6_scaling", rows)


if __name__ == "__main__":
    globals()[sys.argv[1]]()
