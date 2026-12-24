"""Closed-loop runs for the Q1 plan: E2 (forecast baselines), E4 (118-bus), E5 (real load),
E7 (sensitivity grid), E10 (wind on top of load).   python q1_dynamic.py e5|e2|e4|e7|e10 [workers]
Real load: half-hourly England & Wales demand, June-Aug 2000 (Taylor 2003), shipped with pmdarima.
Wind (E10) is synthetic AR(1) and is labelled so. Fresh seeds 100-129 (118-bus: 100-109).
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"
import csv, sys, time
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.stats import wilcoxon

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from loadflow_nr import load_case30, load_case118
from congestion import PAPER_COST, make_outage_case
from queen_manager import ThymusGate
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver
from predictive_cortex import LoadKalmanTracker
import adaptive_executor as ae
from q1_extras import slp, base_fmax, RES

T = 14
_P0 = ae.DEFAULT_PARAMS
_TAYLOR = None


def taylor():
    global _TAYLOR
    if _TAYLOR is None:
        from pmdarima.datasets import load_taylor
        y = np.asarray(load_taylor(), float)[::2]          # hourly
        _TAYLOR = 0.85 + 0.17 * (y - y.min()) / (y.max() - y.min())   # same range as the synthetic ramp
    return _TAYLOR


def clearable(case, lim, co, steps, ts):
    for t in ts:
        r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            case, "chk", lim, coeffs=co, pd_override=steps[t][1], qd_override=steps[t][2])
        if not (r.feasible and r.shed_mw <= 1e-6):
            return False
    return True


def trajectory(case, lim, co, seed, profile="synthetic", noise=0.15, wind=False, tries=25, out_tries=12):
    rng = np.random.default_rng(seed)
    pd0, qd0 = case["bus"][:, 2].copy(), case["bus"][:, 3].copy()
    loads = np.where(pd0 > 0)[0]
    wind_bus = rng.choice(loads, 2, replace=False)
    for _ in range(tries):
        jump = rng.uniform(0.08, 0.12)
        sb = int(rng.choice(loads)); smw = rng.uniform(0.035, 0.05) * pd0.sum()
        if profile == "real":
            y = taylor(); s0 = int(rng.integers(0, len(y) - T - 1)); sc = y[s0:s0 + T + 1]
        else:
            sc = 0.85 + 0.012 * np.arange(T + 1)
        w = np.zeros(T + 1)
        if wind:  # synthetic AR(1) wind, mean 10% of base load, removed as negative load at two buses
            e = 0.0
            for t in range(T + 1):
                e = 0.8 * e + rng.normal(0, 0.03); w[t] = max(0.0, 0.10 + e) * pd0.sum()
        steps = []
        for t in range(T + 1):
            k = sc[t] + (jump if t >= 5 else 0.0)
            pd = np.maximum(0.0, pd0 * k + rng.normal(0.0, noise, len(pd0)) * (pd0 > 0))
            qd = qd0 * k
            if t >= 8:
                pd[sb] += smw; qd[sb] += smw / 3
            if wind:
                pd[wind_bus] = np.maximum(0.0, pd[wind_bus] - w[t] / 2)
            steps.append([case, pd, qd])
        if not clearable(case, lim, co, steps, range(T + 1)):
            continue
        cand = [int(i) for i in rng.permutation(len(case["branch"]))[:out_tries]]
        out = next((c for c in cand if clearable(make_outage_case(case, [c]), lim, co, steps, range(10, T + 1))), None)
        if out is None:
            continue
        oc = make_outage_case(case, [out])
        for t in range(10, T + 1):
            steps[t][0] = oc
        return steps, out
    return None, None


# ---------- controllers ----------
class FcSLP:
    """SLP with the same Kalman envelope as Immune-KS; optional uniform margin; optional 4-step + ramp (MPC-style)."""

    def __init__(self, nb, lim, co, margin=0.0, horizon=1, ramp=None):
        self.k, self.lim, self.co, self.m, self.h, self.ramp = LoadKalmanTracker(nb), lim, co, margin, horizon, ramp
        self.err, self.prev = None, None

    def __call__(self, t, case, pd, qd, x):
        if self.prev is None:
            self.err = 0.03 * pd
        else:
            self.err = 0.7 * self.err + 0.3 * np.abs(pd - self.prev)
        self.k.update(pd, qd)
        env_p, env_q = pd.copy(), qd.copy()
        for hh in range(1, self.h + 1):
            ph, qh, _ = self.k.predict_ahead(horizon=hh, sigma_mult=0.0)
            pe = np.maximum(ph + np.maximum(self.err, 0.02 * ph), pd)
            env_p = np.maximum(env_p, pe); env_q = np.maximum(env_q, qh * np.where(ph > 1e-6, pe / np.maximum(ph, 1e-6), 1))
        self.prev = self.k.predict_ahead(horizon=1, sigma_mult=0.0)[0]
        r = slp(case, self.lim * (1 - self.m), self.co, pd=env_p, qd=env_q, x0=x, ramp=self.ramp, max_it=25)
        if r["pg_full"] is not None:
            g = ThymusGate(case, line_limit=self.lim, coeffs=self.co, pd_override=pd, qd_override=qd)
            if g.verify(r["x"]).feasible:
                return r["pg_full"], 0.0
        r = slp(case, self.lim, self.co, pd=pd, qd=qd, x0=x, ramp=self.ramp, max_it=25)
        return (r["pg_full"] if r["pg_full"] is not None else case["gen"][:, 1]), 0.0


def methods(nb, lim, co, which, cfg=None):
    cfg = cfg or {}

    def full():
        ex = ae.AdaptiveImmuneExecutor(nb, ae.RuleAdapter(), lim, co, spike_cos=cfg.get("cos", 0.995))
        if "kq" in cfg or "kr" in cfg:
            ex.kalman = LoadKalmanTracker(nb, q_level=0.10 * cfg.get("kq", 1), q_rate=1.20 * cfg.get("kq", 1), r_meas=cfg.get("kr", 0.20))
        return lambda t, c, pd, qd, x: (lambda s: (s.pg_full, s.shed_mw))(ex.step(c, pd, qd, x))

    def ikr(t, c, pd, qd, x):
        r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            c, f"r{t}", lim, coeffs=co, pd_override=pd, qd_override=qd)
        return r.pg_full, r.shed_mw

    def slpr(t, c, pd, qd, x):
        r = slp(c, lim, co, pd=pd, qd=qd, x0=x, max_it=25)
        return (r["pg_full"] if r["pg_full"] is not None else c["gen"][:, 1]), 0.0

    g0 = ThymusGate(load_case30() if nb == 30 else load_case118(), line_limit=lim, coeffs=co)
    ramp = 0.10 * (g0.pmax - g0.pmin)[g0.ctrl_pos]
    allm = {"Immune-KS full": full, "Immune-KS reactive": lambda: ikr, "SLP reactive": lambda: slpr,
            "SLP + forecast": lambda: FcSLP(nb, lim, co),
            "SLP + forecast + 5% margin (SCOPF-style)": lambda: FcSLP(nb, lim, co, margin=0.05),
            "MPC-style SLP (4-step, ramp 10%)": lambda: FcSLP(nb, lim, co, horizon=4, ramp=ramp)}
    return {m: allm[m]() for m in which}


def run(steps, lim, co, dec):
    g0 = ThymusGate(steps[0][0], line_limit=lim, coeffs=co)
    x = steps[0][0]["gen"][g0.ctrl_pos, 1].copy()
    fo = cost = shed = 0.0; ms = []
    for t in range(T):
        c, pd, qd = steps[t]
        t0 = time.perf_counter(); pg, sh = dec(t, c, pd, qd, x); ms.append((time.perf_counter() - t0) * 1e3)
        gn = ThymusGate(c, line_limit=lim, coeffs=co, pd_override=pd, qd_override=qd)
        x = pg[gn.ctrl_pos]
        cost += gn.verify(x).cost / T; shed += sh
        nc, npd, nqd = steps[t + 1]
        fo += ThymusGate(nc, line_limit=lim, coeffs=co, pd_override=npd, qd_override=nqd).verify(x).total_over
    return dict(fwd_over=round(fo, 4), cost=round(cost, 2), shed=round(shed, 3), ms=round(float(np.median(ms)), 1))


def job(a):
    sysname, seed, profile, which, cfg, tag = a
    if sysname == "30":
        case, lim, co, nb = load_case30(), 30.0, PAPER_COST, 30
    else:
        case = load_case118(); co = case["coeffs"]; lim = base_fmax(case, co) / 1.10; nb = 118
    ae.DEFAULT_PARAMS = replace(_P0, **cfg.get("params", {}))   # reset every job: workers are reused
    steps, out = trajectory(case, lim, co, seed, profile, noise=cfg.get("noise", 0.15),
                            wind=cfg.get("wind", False))
    if steps is None:
        return [dict(tag=tag, system=sysname, seed=seed, profile=profile, method="(no clearable scenario)")]
    rows = []
    for m, d in methods(nb, lim, co, which, cfg).items():
        rows.append(dict(tag=tag, system=sysname, seed=seed, profile=profile, method=m, outage=out, **run(steps, lim, co, d)))
    return rows


def go(name, jobs, workers):
    rows = []
    with ProcessPoolExecutor(workers) as p:
        for r in p.map(job, jobs):
            rows += r; print(r[0]["tag"], r[0]["seed"], [(x["method"][:14], x.get("fwd_over")) for x in r], flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(RES, f"q1_dyn_{name}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    summarize(name, rows)


def summarize(name, rows):
    out = []
    for tag in dict.fromkeys(r["tag"] for r in rows):
        rr = [r for r in rows if r["tag"] == tag and "fwd_over" in r]
        ms = list(dict.fromkeys(r["method"] for r in rr))
        ref = ms[0]
        for m in ms:
            a = {r["seed"]: r for r in rr if r["method"] == m}; b = {r["seed"]: r for r in rr if r["method"] == ref}
            s = sorted(set(a) & set(b))
            fa = np.array([a[k]["fwd_over"] for k in s]); fb = np.array([b[k]["fwd_over"] for k in s])
            try:
                p = wilcoxon(fb, fa).pvalue if m != ref and np.any(fa != fb) else float("nan")
            except ValueError:
                p = float("nan")
            out.append(dict(tag=tag, method=m, n=len(s), fwd_over_mean=round(fa.mean(), 3),
                            cost_mean=round(np.mean([a[k]["cost"] for k in s]), 2), shed=round(np.mean([a[k]["shed"] for k in s]), 3),
                            ms_median=round(np.median([a[k]["ms"] for k in s]), 1),
                            ref_better=f"{int(np.sum(fb < fa))}/{len(s)}", p_vs_ref=("" if np.isnan(p) else f"{p:.3g}")))
    with open(os.path.join(RES, f"q1_dyn_{name}_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    for o in out:
        print(o, flush=True)


ALL30 = ["Immune-KS full", "Immune-KS reactive", "SLP reactive", "SLP + forecast",
         "SLP + forecast + 5% margin (SCOPF-style)", "MPC-style SLP (4-step, ramp 10%)"]
S30 = list(range(100, 130))

if __name__ == "__main__":
    e, w = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2
    if e == "e25":   # E2 + E5: forecast baselines on synthetic and real load
        go(e, [("30", s, p, ALL30, {}, f"30-bus {p}") for p in ("synthetic", "real") for s in S30], w)
    elif e == "e4":
        go(e, [("118", s, "real", ["Immune-KS full", "Immune-KS reactive"], {}, "118-bus real") for s in range(100, 110)], w)
    elif e == "e10":
        go(e, [("30", s, "real", ["Immune-KS full", "Immune-KS reactive", "SLP + forecast"], {"wind": True}, "30-bus real+wind")
               for s in S30], w)
    elif e == "e7":
        grid = [("default", {})]
        grid += [(f"margin={v}", {"params": {"margin_budget": v}}) for v in (0.02, 0.10)]
        grid += [(f"sigma={v}", {"params": {"sigma_mult": v}}) for v in (0.5, 2.0)]
        grid += [(f"horizon={v}", {"params": {"horizon": v}}) for v in (2, 3)]
        grid += [(f"Kalman Q x{v}", {"kq": v}) for v in (0.5, 2.0)]
        grid += [(f"Kalman R={v}", {"kr": v}) for v in (0.10, 0.40)]
        grid += [(f"noise={v}", {"noise": v}) for v in (0.075, 0.30)]
        grid += [(f"cosine gate={v}", {"cos": v}) for v in (0.99, 0.999)]
        go(e, [("30", s, "synthetic", ["Immune-KS full", "Immune-KS reactive"], cfg, tag) for tag, cfg in grid for s in S30], w)
