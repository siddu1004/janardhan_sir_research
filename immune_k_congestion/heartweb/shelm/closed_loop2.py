"""Closed loop Run 2 (declared in PROTOCOL_SHELM_V3.md after Run 1): do-no-harm acceptance for every policy and a
3%-margin reactive baseline. Otherwise identical to closed_loop.py (Run 1, kept as reported).

Closed loop: SHELM decides WHEN, Immune-KS decides HOW (paper 2 core experiment).

Each 15-min step the operator runs economic dispatch (ED) on the actual load, unless a security dispatch
decided at the previous step is active. Policies differ only in when Immune-KS is called and on which load:

  ED only               never
  Reactive Immune-KS    after an overload is seen: solve on the measured load (one step late by design)
  Heart-triggered       when the Heart multi-horizon score (per-line thresholds) alarms, or an overload is seen:
                        solve on the Heart's 15-min-ahead load forecast with a 3% rating margin
  SHELM-triggered       same, with the SHELM score and its per-line thresholds (1 FA/day operating point)
  Always preventive     every step, as above (upper bound on effort)

Immune-KS runs redispatch only (no load shedding) so that all policies act through the same lever.
Metrics over the last 7 days of each test seed: overload energy (MWh above rating), overloaded line-steps,
extra generation cost vs ED, Immune-KS calls and solve time.
"""
from __future__ import annotations

import argparse
import csv
import os
import time
from multiprocessing import Pool

import numpy as np

from heartweb.body import BodyConfig, simulate, grid_case, STEPS_PER_DAY
from heartweb.heart import HeartForecaster
from congestion import gen_cost
from loadflow_nr import run_pf, PowerFlowError
from .data import ratings, cdir, DAYS
from .actuator import Actuator, snapshot_case, DendriticMemory, intensity_rates

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
MARGIN_R = 0.03
REFRESH = 2          # re-present a held remedy at least every 30 min
POLICIES = {
    "ED only": None,
    "Reactive Immune-KS": dict(kind="reactive"),
    "Reactive Immune-KS (3% margin)": dict(kind="reactive", margin=MARGIN_R),
    "Always preventive": dict(kind="always", margin="fixed", memory=False),
    "Heart-triggered": dict(kind="trigger", src="heart", margin="fixed", memory=False),
    "SHELM-triggered": dict(kind="trigger", src="shelm", margin="fixed", memory=False),
    "SHELM + dendritic memory": dict(kind="trigger", src="shelm", margin="fixed", memory=True),
    "SHELM + intensity dimmer": dict(kind="trigger", src="shelm", margin="dimmer", memory=False, a_min=0.5),
    "SHELM + dimmer + memory (full)": dict(kind="trigger", src="shelm", margin="dimmer", memory=True, a_min=0.5),
    "Oracle (actual next load)": dict(kind="oracle"),
}
MAIN = "SHELM + dimmer + memory (full)"
MARGIN = 0.03
TAG = ""
WINDOW_DAYS = 7


def _flows(case, line_out, gen_on, pg, pd, qd):
    c = snapshot_case(case, line_out, gen_on, pg)
    try:
        r = run_pf(c, pg=c["gen"][:, 1], pd_override=pd, qd_override=qd)
    except PowerFlowError:
        return None, None
    on = np.where(c["branch"][:, 10] > 0)[0]
    f = np.zeros(len(line_out))
    f[on] = np.maximum(np.abs(r["flows"]["Pf"]), np.abs(r["flows"]["Pt"]))
    return f, r["Pg"]


def _ed_over(case, line_out, gen_on, pg_ed, pd, qd, rates):
    """Overload (MW above the rates) of economic dispatch at the load a remedy was solved for."""
    f, _ = _flows(case, line_out, gen_on, pg_ed, pd, qd)
    return np.inf if f is None else float(np.maximum(f - rates, 0)[~line_out].sum())


def _accept(res):
    """(dispatch, feasible, remaining overload). Memory/tolerance remedies are verified by a power flow
    before they are returned, so they arrive as arrays and are feasible. An infeasible solve is still
    returned: it usually relieves part of the overload (same rule for every policy)."""
    if isinstance(res, np.ndarray):
        return res.copy(), True, 0.0
    return res.pg_full.copy(), bool(res.feasible), float(res.total_over)


def run_seed(args):
    case_name, seed, policy = args
    cfg = POLICIES[policy]
    case, coeffs, _ = grid_case(case_name)
    rating = ratings(case_name)
    sim = simulate(BodyConfig(seed=seed, days=DAYS, case=case_name), verbose=False)
    Pd, Qd, lo, go, Ped = sim["Pd"], sim["Qd"], sim["line_out"], sim["gen_on"], sim["Pg"]
    T = Pd.shape[0]
    w0 = T - WINDOW_DAYS * STEPS_PER_DAY
    sc = np.load(os.path.join(cdir(case_name), f"v3_scores_seed{seed}.npz"))
    src = {"heart": (sc["S_heart"], sc["th_heart"], sc["th_heart"] + 0.10),
           "shelm": (sc["S_shelm"], sc["th_shelm"], np.ones_like(sc["th_shelm"]))}
    fc = HeartForecaster(sim["areas"])
    act = Actuator(case, coeffs, rating)
    mem = DendriticMemory(Pd[0].sum(), ed_first=True, refresh=REFRESH)
    state = {}

    def harmless(res, pd, qd, rates, keep=False):
        """Do no harm: a remedy is used only if feasible or if it leaves less overload than ED at that load."""
        xx, ok, ov = res
        use = ok or ov < _ed_over(case, state["lo"], state["go"], state["ed"], pd, qd, rates)
        if keep:
            return (xx if use else None), ok, ov
        return xx if use else None
    x = None
    over_E, n_over, d_cost, n_pf = 0.0, 0, 0.0, 0
    for t in range(T - 1):
        fc.observe(t, Pd, Qd)
        if t < w0:
            continue
        pg = Ped[t] if x is None else x
        f, pg_act = _flows(case, lo[t], go[t], pg, Pd[t], Qd[t])
        if f is None:
            f, pg_act = _flows(case, lo[t], go[t], Ped[t], Pd[t], Qd[t])
        ov = np.maximum(f - rating, 0.0)
        ov[lo[t]] = 0.0
        over_E += ov.sum() * 0.25
        n_over += int((ov > 1e-6).sum())
        d_cost += (gen_cost(pg_act, coeffs) - gen_cost(Ped[t], coeffs)) * 0.25 if x is not None else 0.0
        f_ed = np.maximum(np.abs(sim["Pf"][t]), np.abs(sim["Pt"][t]))
        seen_l = ((f_ed - rating > 1e-6) | (ov > 1e-6)) & ~lo[t]
        prev, x = x, None
        state.update(lo=lo[t], go=go[t], ed=Ped[t])
        if cfg is None:
            continue
        if cfg["kind"] == "reactive":
            if seen_l.any():
                r = cfg.get("margin", 0.0)
                x = harmless(_accept(act.solve(Pd[t], Qd[t], lo[t], go[t], Ped[t], margin=r)),
                             Pd[t], Qd[t], rating * (1 - r))
            continue
        if cfg["kind"] == "oracle":                       # perfect foresight: the controllable floor
            if t + 1 < T:
                res = _accept(act.solve_rates(Pd[t + 1], Qd[t + 1], lo[t + 1], go[t + 1], Ped[t + 1], rating))
                x = res[0] if res[1] or res[2] < _ed_over(case, lo[t + 1], go[t + 1], Ped[t + 1], Pd[t + 1], Qd[t + 1], rating) else None
            continue
        if cfg["kind"] == "always":
            alarm_l = np.ones_like(seen_l)
        else:
            S, th, hi = src[cfg["src"]]
            alarm_l = (S[t] > th) | seen_l
        if not alarm_l.any():
            continue
        pd_f = np.maximum(fc.predict(t, Pd, Qd, 1), 0.0)
        rq = np.divide(Qd[t], Pd[t], out=np.zeros_like(Pd[t]), where=Pd[t] > 1e-9)
        fixed = rating * (1 - MARGIN)
        if cfg["margin"] == "intensity":
            S, th, hi = src[cfg["src"]]
            score = np.where(seen_l, hi, S[t])
            rates = intensity_rates(rating, score, th, alarm_l, s_hi=hi, **cfg.get("im", {}))
        else:
            rates = fixed
        solve = (lambda r: mem.respond(act, prev, alarm_l, pd_f, pd_f * rq, lo[t], go[t], Ped[t], r)) if cfg["memory"] \
            else (lambda r: act.solve_rates(pd_f, pd_f * rq, lo[t], go[t], Ped[t], r))
        x, ok, ov_r = harmless(_accept(solve(rates)), pd_f, pd_f * rq, rates, keep=True)
        if x is None:
            continue
        if cfg["margin"] == "dimmer":
            # photoelectric dimmer: the gate decided to act; the intensity of the strongest alarm decides how
            # far to move from economic dispatch toward the remedy. An overload already seen = full intensity.
            S, th, hi = src[cfg["src"]]
            I = 1.0 if seen_l.any() else float(np.clip(((S[t] - th) / np.maximum(hi - th, 1e-6))[alarm_l].max(), 0, 1))
            a_min = cfg.get("a_min", 0.3)
            alpha = a_min + (1 - a_min) * I
            x = Ped[t] + alpha * (x - Ped[t])
        if not ok and cfg["margin"] == "intensity":         # saturation: back off to the fixed margin
            x2, ok2, ov2 = harmless(_accept(solve(fixed)), pd_f, pd_f * rq, fixed, keep=True)
            if x2 is not None and (ok2 or ov2 < ov_r or x is None):
                x = x2
    d = WINDOW_DAYS
    return dict(case=case_name, seed=seed, policy=policy, overload_MWh=over_E, overload_line_steps=n_over,
                extra_cost=d_cost, presentations_per_day=act.calls / d,
                tolerance_per_day=mem.n["tolerance"] / d, clearance_per_day=mem.n["clearance"] / d, memory_hits_per_day=mem.n["memory"] / d,
                solve_ms=float(np.median(act.ms)) if act.ms else 0.0,
                solve_ms_total_per_day=float(np.sum(act.ms)) / d)


def main(case_name, seeds, procs=4):
    jobs = [(case_name, s, p) for s in seeds for p in POLICIES]
    t0 = time.time()
    with Pool(procs) as pool:
        rows = pool.map(run_seed, jobs)
    os.makedirs(RES, exist_ok=True)
    out = os.path.join(RES, f"closed_loop_run2_{case_name}" + TAG)
    with open(out + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    from scipy.stats import wilcoxon
    col = lambda p, k: np.array([r[k] for r in rows if r["policy"] == p], float)
    base = col("ED only", "overload_MWh").mean()
    floor = col("Oracle (actual next load)", "overload_MWh").mean()
    L = [f"# Closed loop Run 2 — {case_name}: SHELM decides when, Immune-KS decides how", "",
         f"Synthetic {case_name} (`body.py`, per-line ratings); last {WINDOW_DAYS} days of test seeds "
         f"{seeds[0]}-{seeds[-1]} (n = {len(seeds)}); triggers at the 1 FA/day operating point from `run_v3.py`; "
         "Immune-KS redispatch only (no shedding), 3% rating margin for forecast-triggered solves.", "",
         "| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | Extra cost vs ED ($ / 7 d) | Solver presentations / day | Median solve (ms) |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for p in POLICIES:
        o = col(p, "overload_MWh")
        L.append(f"| {p} | {o.mean():.2f} +/- {o.std():.2f} | {100 * (1 - o.mean() / max(base, 1e-9)):.1f}% | "
                 f"{100 * (base - o.mean()) / max(base - floor, 1e-9):.0f}% | "
                 f"{col(p, 'overload_line_steps').mean():.1f} | {col(p, 'extra_cost').mean():.1f} | "
                 f"{col(p, 'presentations_per_day').mean():.1f} | {np.median(col(p, 'solve_ms')):.1f} |")
    L += ["", "*(ED − policy) / (ED − oracle): the part of the overload that redispatch with perfect foresight can "
          "remove. The rest needs load shedding or topology action, which no policy here uses.", "",
          "| Policy | Memory hits / day | Tolerance holds / day | Solver time (ms / day) |", "|---|---:|---:|---:|"]
    for p in POLICIES:
        L.append(f"| {p} | {col(p, 'memory_hits_per_day').mean():.1f} | {col(p, 'tolerance_per_day').mean():.1f} | "
                 f"{col(p, 'solve_ms_total_per_day').mean():.0f} |")
    L += ["", f"Paired two-sided Wilcoxon over seeds, {MAIN} vs each (overload energy; presentations/day):", "",
          "| Comparison | Overload diff (MWh) | Better/worse | p | Presentations/day diff | Extra cost diff ($) |", "|---|---:|---:|---:|---:|---:|"]
    for p in POLICIES:
        if p == MAIN:
            continue
        a, b = col(MAIN, "overload_MWh"), col(p, "overload_MWh")
        d = a - b
        pv = wilcoxon(a, b).pvalue if np.any(np.abs(d) > 1e-9) else 1.0
        L.append(f"| vs {p} | {d.mean():+.3f} | {(d < -1e-9).sum()} / {(d > 1e-9).sum()} | {pv:.3g} | "
                 f"{(col(MAIN, 'presentations_per_day') - col(p, 'presentations_per_day')).mean():+.1f} | "
                 f"{(col(MAIN, 'extra_cost') - col(p, 'extra_cost')).mean():+.1f} |")
    with open(out + ".md", "w") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"{case_name}: {time.time() - t0:.0f}s")
    print("\n".join(L))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--seeds", type=int, nargs="+", default=list(range(410, 420)))
    a = ap.parse_args()
    main(a.case, a.seeds)
