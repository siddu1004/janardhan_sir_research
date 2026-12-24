"""Closed loop Run 3: early dispatch under generator ramp limits (declared in PROTOCOL_EARLY_DISPATCH.md).

Run 2 let every generator jump to any set-point in one 15-min step, so acting early could not help: a reactive
controller one step late lost only that step. Real units ramp. Here the redispatch offset from economic
dispatch (ED) moves at most R_g = ramp * Pmax_g per 15-min step toward its target, and back to 0 when no
remedy is held. ED itself (load following) is assumed feasible; the slack bus balances the mismatch.

Policies (Immune-KS redispatch only, do-no-harm acceptance as Run 2; 1% rating margin chosen on dev seeds):
  ED only
  Reactive Immune-KS (3% / 1%)    target set after an overload is seen, on the measured load
  SHELM-triggered (15 min)        Run 2 policy: on alarm, target for the 15-min forecast
  Heart early dispatch            on a Heart alarm: solve for each forecast 15-60 min ahead and start ramping now
                                  just far enough that every later remedy is reachable at the ramp limit
  SHELM early dispatch            the same on a SHELM alarm
  SHELM early dispatch + memory   the same with dendritic memory on the 15-min solve
  Oracle (actual next hour)       the same ramp-aware rule on the actual loads of the next hour, every step
"""
from __future__ import annotations

import argparse
import csv
import os
import time
from multiprocessing import Pool

import numpy as np

from heartweb.body import BodyConfig, simulate, grid_case, STEPS_PER_DAY, economic_dispatch
from heartweb.heart import HeartForecaster
from congestion import gen_cost
from .data import ratings, cdir, DAYS
from .actuator import Actuator, DendriticMemory
from predictive_cortex import LoadKalmanTracker
from .closed_loop2 import _flows, _ed_over, _accept, REFRESH

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
MARGIN = 0.03
H = 4
WINDOW_DAYS = 7
RAMP = 0.075                      # share of Pmax per 15-min step (0.5 %/min); --ramp overrides
M1 = 0.01                         # rating margin chosen on dev seeds 200-203 (PROTOCOL_EARLY_DISPATCH.md)
POLICIES = {
    "ED only": None,
    "Reactive Immune-KS (3% margin)": dict(kind="reactive", margin=0.03),
    "Reactive Immune-KS (1% margin)": dict(kind="reactive", margin=M1),
    "SHELM-triggered (15 min)": dict(kind="trigger", src="shelm", early=False, memory=False, margin=M1),
    "Heart early dispatch": dict(kind="trigger", src="heart", early=True, memory=False, margin=M1),
    "SHELM early dispatch": dict(kind="trigger", src="shelm", early=True, memory=False, margin=M1),
    "SHELM early dispatch + memory": dict(kind="trigger", src="shelm", early=True, memory=True, margin=M1),
    "Oracle (actual next hour)": dict(kind="oracle", early=True, margin=0.0),
    # Paper 1 executor logic: per-bus Kalman level+ramp forecast, envelope = max(forecast + band, now),
    # solved every step (no alarm); uniform 1% margin replaces paper 1's stress-weighted margins.
    "Paper 1 executor (Kalman, every step)": dict(kind="kalman", early=False, margin=M1),
    "Kalman early dispatch (no learner, no alarm)": dict(kind="kalman", early=True, margin=M1),
    "Kalman point forecast, every step": dict(kind="kalman", early=False, margin=M1, band=False),
    "Kalman point early dispatch (no learner, no alarm)": dict(kind="kalman", early=True, margin=M1, band=False),
}
# Run with shelm/generations.py (base paper's PSO in the same loop); not part of the Run 3 table.
EXTRA = {"PSO reactive (1% margin)": dict(kind="reactive", margin=M1, solver="pso"),
         # PROTOCOL_MPC_BASELINE.md: ramp-coupled multi-period redispatch (receding horizon), every step
         "Multi-period MPC (ramp-coupled, Heart forecast)": dict(kind="mpc", margin=M1)}
# HLM-A: the preventive gate learned from Immune-KS's own decisions (agent_gate.py).
# 1) log: early dispatch at every step, recording per step the gate features and whether Immune-KS moved;
# 2) gate: early dispatch only when the learned gate says Immune-KS would move (or a line is overloaded).
LOGP = "Early dispatch + memory, every step (agent log)"
GATEP = "HLM-A preventive + memory (learned from Immune-KS)"
AGENT = {LOGP: dict(kind="always", src="heart", early=True, memory=True, margin=M1, log=True),
         GATEP: dict(kind="gate", src="heart", early=True, memory=True, margin=M1)}
GATE_FEATS = (  # load data and HLM (trained on load data)
              "shelm_margin", "heart_margin", "n_shelm", "n_heart", "load_max", "sys_load", "load_trend_1h",
              "tod_sin", "tod_cos",
              # what the dendritic agents bring: Immune-KS's own state and its memory's last answer
              # (a "target held" flag is ~1 under the every-step logging policy, so it is left out: off-policy)
              "overloaded", "offset_share", "memory_hit", "tolerance_hit")


def gate_features(S_s, th_s, S_h, th_h, seen_l, delta, want, load, pmax_sum, sys_load, trend, t, since, mhit, thit):
    """System-level features the gate sees at a step (all causal)."""
    ang = 2 * np.pi * (t % STEPS_PER_DAY) / STEPS_PER_DAY
    return np.array([np.max(S_s - th_s), np.max(S_h - th_h), np.sum(S_s > th_s), np.sum(S_h > th_h), np.max(load),
                     sys_load, trend, np.sin(ang), np.cos(ang),
                     float(seen_l.any()), np.abs(delta).sum() / pmax_sum, mhit, thit])


def load_gate(case_name):
    import json
    p = os.path.join(cdir(case_name), "agent_gate.json")
    return json.load(open(p)) if os.path.exists(p) else None


MAIN = "SHELM early dispatch"
SCORES = os.environ.get("SHELM_SCORES", "v3_scores")   # v3recal_scores: thresholds recalibrated on real load


def run_seed(args):
    case_name, seed, policy, ramp = args
    cfg = {**POLICIES, **EXTRA, **AGENT}[policy]
    case, coeffs, _ = grid_case(case_name)
    rating = ratings(case_name)
    sim = simulate(BodyConfig(seed=seed, days=DAYS, case=case_name), verbose=False)
    Pd, Qd, lo, go, Ped = sim["Pd"], sim["Qd"], sim["line_out"], sim["gen_on"], sim["Pg"]
    T = Pd.shape[0]
    w0 = T - WINDOW_DAYS * STEPS_PER_DAY
    sc = np.load(os.path.join(cdir(case_name), f"{SCORES}_seed{seed}.npz"))
    src = {"heart": (sc["S_heart"], sc["th_heart"]), "shelm": (sc["S_shelm"], sc["th_shelm"])}
    fc = HeartForecaster(sim["areas"])
    act = Actuator(case, coeffs, rating)
    mem = DendriticMemory(Pd[0].sum(), ed_first=True, refresh=REFRESH)
    pmax, pmin = case["gen"][:, 8].astype(float), case["gen"][:, 9].astype(float)
    R = ramp * pmax
    rq = lambda t: np.divide(Qd[t], Pd[t], out=np.zeros_like(Pd[t]), where=Pd[t] > 1e-9)
    fixed = rating * (1 - (cfg or {}).get("margin", MARGIN))

    loss = BodyConfig().loss_guess

    def ed_at(pd, qd, lo_, go_):
        """ED (with power-flow slack) at the load a remedy is solved for: the offset is measured from it, so
        a remedy for a future, higher load does not also carry the load-following ED will do anyway."""
        e = economic_dispatch(pd.sum() * (1 + loss), coeffs, pmin, pmax, go_)
        _, pg_ = _flows(case, lo_, go_, e, pd, qd)
        return e if pg_ is None else pg_

    def harmless(res, pd, qd, rates, lo_, go_, ed_):
        xx, ok, ov = res
        return xx if (ok or ov < _ed_over(case, lo_, go_, ed_, pd, qd, rates)) else None

    def ready(offs):
        """Get ready early: offs[h-1] is the redispatch offset needed h steps ahead (None = no remedy).
        Start from the next-step remedy (or ED) and move it, from the farthest horizon to the nearest, just
        far enough that each later remedy can still be reached at the ramp limit."""
        if all(o is None for o in offs):
            return None
        d = np.zeros_like(pmax) if offs[0] is None else offs[0].copy()
        for h in range(len(offs), 1, -1):
            o = offs[h - 1]
            if o is not None:
                d = np.clip(d, o - (h - 1) * R, o + (h - 1) * R)
        return d

    delta = np.zeros_like(pmax)          # redispatch offset actually in place
    want = None                          # offset to ramp toward (None = back to ED)
    over_E, n_over, d_cost, moved = 0.0, 0, 0.0, 0.0
    n_set, n_rej = 0, 0
    kal = LoadKalmanTracker(n_bus=Pd.shape[1]) if cfg and cfg.get("kind") == "kalman" else None
    gate = load_gate(case_name) if cfg and cfg.get("kind") == "gate" else None
    logF, logY, n_gate = [], [], 0
    mpc = None
    if cfg and cfg.get("kind") == "mpc":
        from .mpc_baseline import MPC
        mpc = MPC(case, coeffs, _flows)
    ctrl_s, tmark = 0.0, None
    trace = [] if os.environ.get("CL3_TRACE") else None   # per-step diagnostics (not used in results)
    since, mprev, tprev = 16, 0, 0
    peak = np.quantile(Pd[:w0].sum(1), 0.95) if w0 > 0 else Pd.sum(1).max()
    err, kprev = 0.03 * Pd[0], None
    for t in range(T - 1):
        if tmark is not None:
            ctrl_s += time.perf_counter() - tmark
            tmark = None
        fc.observe(t, Pd, Qd)
        if kal is not None:                     # paper 1: EMA of the one-step error, then Kalman update
            if kprev is not None:
                err = 0.7 * err + 0.3 * np.abs(Pd[t] - kprev)
            kal.update(Pd[t], Qd[t])
            kprev = kal.predict_ahead(horizon=1, sigma_mult=0.0)[0]
        if t < w0:
            continue
        # 1) ramp the offset toward the held target (or back to ED), then run the grid
        step = np.clip((0.0 if want is None else want) - delta, -R, R)
        delta = np.where(go[t], delta + step, 0.0)
        moved += float(np.abs(step).sum())
        pg = np.clip(Ped[t] + delta, np.where(go[t], pmin, 0), np.where(go[t], pmax, 0))
        delta = np.where(go[t], pg - Ped[t], 0.0)
        f, pg_act = _flows(case, lo[t], go[t], pg, Pd[t], Qd[t])
        if f is None:
            f, pg_act = _flows(case, lo[t], go[t], Ped[t], Pd[t], Qd[t])
            delta[:] = 0.0
        ov = np.maximum(f - rating, 0.0)
        ov[lo[t]] = 0.0
        over_E += ov.sum() * 0.25
        if trace is not None:
            trace.append(dict(t=t, ov=float(ov.sum()), ov_ed=float(np.maximum(np.maximum(np.abs(sim['Pf'][t]), np.abs(sim['Pt'][t])) - rating, 0)[~lo[t]].sum()),
                              delta=float(np.abs(delta).sum()), n_out=int(lo[t].sum()), mpc=dict(mpc.last) if mpc is not None and getattr(mpc, 'last', None) else None))
        n_over += int((ov > 1e-6).sum())
        d_cost += (gen_cost(pg_act, coeffs) - gen_cost(Ped[t], coeffs)) * 0.25
        if cfg is None:
            continue
        tmark = time.perf_counter()           # controller time: everything from here to the next step
        f_ed = np.maximum(np.abs(sim["Pf"][t]), np.abs(sim["Pt"][t]))
        seen_l = ((f_ed - rating > 1e-6) | (ov > 1e-6)) & ~lo[t]
        prev = None if want is None else want + Ped[t]
        # 2) decide the offset to ramp toward from the next step on
        if cfg["kind"] == "reactive":
            want = None
            if seen_l.any():
                if cfg.get("solver") == "pso":
                    res = act.solve_pso(Pd[t], Qd[t], lo[t], go[t], Ped[t], fixed, seed=t)
                else:
                    res = act.solve(Pd[t], Qd[t], lo[t], go[t], Ped[t], margin=cfg.get("margin", MARGIN))
                x = harmless(_accept(res),
                             Pd[t], Qd[t], fixed, lo[t], go[t], Ped[t])
                want = None if x is None else x - Ped[t]
            continue
        if cfg["kind"] == "oracle":          # actual loads of the next hour, same ramp-aware rule
            offs = []
            for k in range(t + 1, min(t + 1 + (H if cfg.get("early", True) else 1), T)):
                kt = k if cfg.get("topo", True) else t      # topo=False: knows the load, not future trips
                rr = rating * (1 - cfg.get("margin", 0.0))
                x = harmless(_accept(act.solve_rates(Pd[k], Qd[k], lo[kt], go[kt], Ped[k], rr)),
                             Pd[k], Qd[k], rr, lo[kt], go[kt], Ped[k])
                offs.append(None if x is None else x - Ped[k])
            want = ready(offs)
            continue
        if cfg["kind"] == "mpc":
            loads, refs = [], []
            for h in range(1, H + 1):
                pd_f = np.maximum(fc.predict(t, Pd, Qd, h), 0.0)
                qd_f = pd_f * rq(t)
                loads.append((pd_f, qd_f)); refs.append(ed_at(pd_f, qd_f, lo[t], go[t]))
            want = mpc.decide(loads, refs, lo[t], go[t], delta, R, pmin, pmax, fixed)
            continue
        if cfg["kind"] == "kalman":
            offs = []
            for h in (range(1, H + 1) if cfg["early"] else [1]):
                ph, _, _ = kal.predict_ahead(horizon=h, sigma_mult=0.0)
                pd_f = (np.maximum(np.maximum(ph + np.maximum(err, 0.02 * ph), 0.0), Pd[t]) if cfg.get("band", True)
                        else np.maximum(ph, 0.0))   # band=False: Kalman point forecast, no paper-1 envelope
                qd_f = pd_f * rq(t)
                ref = ed_at(pd_f, qd_f, lo[t], go[t])
                x = harmless(_accept(act.solve_rates(pd_f, qd_f, lo[t], go[t], ref, fixed)), pd_f, qd_f, fixed, lo[t], go[t], ref)
                offs.append(None if x is None else x - ref)
            want = ready(offs)
            continue
        fx = None
        if cfg["kind"] in ("always", "gate"):
            since = 0 if want is not None else since + 1
            mh, th_ = mem.n["memory"] - mprev, mem.n["tolerance"] - tprev
            mprev, tprev = mem.n["memory"], mem.n["tolerance"]
            sl = Pd[t].sum()
            fx = gate_features(src["shelm"][0][t], src["shelm"][1], src["heart"][0][t], src["heart"][1], seen_l,
                               delta, want, f_ed / rating, pmax.sum(), sl / peak,
                               (fc.predict(t, Pd, Qd, H).sum() - sl) / max(sl, 1e-9), t, since,
                               float(mh > 0), float(th_ > 0))
        if cfg["kind"] == "always":
            alarm_l = np.ones_like(seen_l)
        elif cfg["kind"] == "gate":
            z = (fx - np.array(gate["mu"])) / np.array(gate["sd"])
            fire = float(z @ np.array(gate["w"]) + gate["b"]) > gate["thr"]
            n_gate += fire
            alarm_l = np.ones_like(seen_l) if (fire or seen_l.any()) else np.zeros_like(seen_l)
        else:
            S, th = src[cfg["src"]]
            alarm_l = (S[t] > th) | seen_l
        if not alarm_l.any():
            want = None
            if cfg.get("log"):
                logF.append(fx); logY.append(0.0)
            continue
        offs = []
        for h in (range(1, H + 1) if cfg["early"] else [1]):
            pd_f = np.maximum(fc.predict(t, Pd, Qd, h), 0.0)
            qd_f = pd_f * rq(t)
            ref = ed_at(pd_f, qd_f, lo[t], go[t])
            if cfg["memory"] and h == 1:
                res = mem.respond(act, prev, alarm_l, pd_f, qd_f, lo[t], go[t], ref, fixed)
            else:
                res = act.solve_rates(pd_f, qd_f, lo[t], go[t], ref, fixed)
            x = harmless(_accept(res), pd_f, qd_f, fixed, lo[t], go[t], ref)
            offs.append(None if x is None else x - ref)
            n_set += x is not None
            n_rej += x is None
        want = ready(offs)
        if cfg.get("log"):
            logF.append(fx); logY.append(0.0 if want is None else float(np.abs(want).sum()))
    if trace is not None:
        import json as _j
        _j.dump(trace, open(os.environ["CL3_TRACE"], "w"))
    if cfg and cfg.get("log"):
        np.savez_compressed(os.path.join(cdir(case_name), f"agentlog_seed{seed}.npz"), F=np.array(logF),
                            moved=np.array(logY), names=np.array(GATE_FEATS))
    d = WINDOW_DAYS
    return dict(case=case_name, seed=seed, policy=policy, ramp=ramp, overload_MWh=over_E,
                overload_line_steps=n_over, extra_cost=d_cost, presentations_per_day=act.calls / d,
                ramp_MW_per_day=moved / d, memory_hits_per_day=mem.n["memory"] / d,
                tolerance_per_day=mem.n["tolerance"] / d, controller_s_per_day=ctrl_s / d,
                **({"mpc_lp_per_day": mpc.lp / d, "mpc_acpf_per_day": mpc.pf / d} if mpc is not None else {}),
                targets_per_day=n_set / d, rejected_per_day=n_rej / d,
                **({"gate_fires_per_day": n_gate / d} if cfg and cfg.get("kind") == "gate" else {}))


CACHE = os.path.join(RES, "run3_cache")


def run_cached(job):
    """run_seed with a per-(case, seed, policy, ramp) result file, so a restart only loses jobs in flight."""
    import json
    case_name, seed, policy, ramp = job
    os.makedirs(CACHE, exist_ok=True)
    pre = CPRE + ("" if SCORES == "v3_scores" else SCORES + "_")
    fn = os.path.join(CACHE, f"{pre}{case_name}_{seed}_{ramp:g}_" + "".join(c if c.isalnum() else "_" for c in policy) + ".json")
    if os.path.exists(fn):
        return json.load(open(fn))
    r = {k: (float(v) if isinstance(v, (np.floating, np.integer)) else v) for k, v in run_seed(job).items()}
    json.dump(r, open(fn + ".tmp", "w")); os.replace(fn + ".tmp", fn)
    return r


ONLY = tuple(x for x in os.environ.get("CL3_EXTRA", "").split(";") if x)   # EXTRA policies to add
CPRE = os.environ.get("CL3_CACHE_PREFIX", "")   # separate cache (e.g. timed reruns)


def main(case_name, seeds, ramp, procs=4, tag="", skip=()):
    pols = [p for p in POLICIES if p not in skip] + [p for p in {**AGENT, **EXTRA} if p in ONLY]
    jobs = [(case_name, s, p, ramp) for s in seeds for p in pols]
    t0 = time.time()
    with Pool(procs) as pool:
        rows = pool.map(run_cached, jobs, chunksize=1)
    os.makedirs(RES, exist_ok=True)
    out = os.path.join(RES, f"closed_loop_run3_{case_name}{tag}")
    with open(out + ".csv", "w", newline="") as fh:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    from scipy.stats import wilcoxon
    col = lambda p, k: np.array([r[k] for r in rows if r["policy"] == p], float)
    base = col("ED only", "overload_MWh").mean()
    floor = col("Oracle (actual next hour)", "overload_MWh").mean()
    L = [f"# Closed loop Run 3 — {case_name}: early dispatch under ramp limits ({ramp * 100 / 15:.2f}% Pmax/min)", "",
         f"Synthetic {case_name}; last {WINDOW_DAYS} days of seeds {seeds[0]}-{seeds[-1]} (n = {len(seeds)}); "
         f"redispatch offset ramps at most {ramp:.3f} x Pmax per 15-min step; SHELM v3 alarms at 1 FA/day.", "",
         "| Policy | Overload energy (MWh / 7 d) | Reduction vs ED | Share of controllable* | Overloaded line-steps | "
         "Extra cost vs ED ($ / 7 d) | Solver presentations / day | Ramping (MW / day) |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for p in pols:
        o = col(p, "overload_MWh")
        share = (base - o.mean()) / (base - floor) if base > floor else float("nan")
        L.append(f"| {p} | {o.mean():.2f} +/- {o.std(ddof=1):.2f} | {(1 - o.mean() / base) * 100:.1f}% | "
                 f"{share * 100:.0f}% | {col(p, 'overload_line_steps').mean():.1f} | {col(p, 'extra_cost').mean():.1f} | "
                 f"{col(p, 'presentations_per_day').mean():.1f} | {col(p, 'ramp_MW_per_day').mean():.0f} |")
    L += ["", "*(ED - policy) / (ED - oracle).", "",
          "| Comparison (overload MWh) | Mean diff | Better / worse seeds | Wilcoxon p |", "|---|---:|---:|---:|"]
    for a, b in [(MAIN, "Reactive Immune-KS (1% margin)"), (MAIN, "SHELM-triggered (15 min)"),
                 (MAIN, "Heart early dispatch"), ("SHELM early dispatch + memory", MAIN),
                 (MAIN, "Reactive Immune-KS (3% margin)"), ("Reactive Immune-KS (1% margin)", "Reactive Immune-KS (3% margin)")]:
        if a not in pols or b not in pols:
            continue
        x, y = col(a, "overload_MWh"), col(b, "overload_MWh")
        dd = x - y
        p = wilcoxon(x, y).pvalue if np.any(np.abs(dd) > 1e-9) else 1.0
        L.append(f"| {a} vs {b} | {dd.mean():+.2f} | {(dd < -1e-9).sum()} / {(dd > 1e-9).sum()} | {p:.3g} |")
    if "SHELM early dispatch + memory" in pols and MAIN in pols:   # skipped baseline: no memory line
        a_, b_ = col("SHELM early dispatch + memory", "presentations_per_day"), col(MAIN, "presentations_per_day")
        L += ["", f"Memory: {a_.mean():.1f} vs {b_.mean():.1f} presentations/day "
                  f"(p {wilcoxon(a_, b_).pvalue if np.any(a_ != b_) else 1.0:.3g})."]
    L += ["", f"Wall time {time.time() - t0:.0f} s."]
    open(out + ".md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--seeds", default="410-419")
    ap.add_argument("--ramp", type=float, default=RAMP)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--tag", default="")
    ap.add_argument("--no-heart", action="store_true", help="dev seeds have no cached Heart scores")
    ap.add_argument("--skip", default="", help="';'-separated policy names to leave out")
    a = ap.parse_args()
    lo_, hi_ = map(int, a.seeds.split("-"))
    main(a.case, list(range(lo_, hi_ + 1)), a.ramp, a.procs, a.tag,
         skip=(("Heart early dispatch",) if a.no_heart else ()) + tuple(x for x in a.skip.split(";") if x))
