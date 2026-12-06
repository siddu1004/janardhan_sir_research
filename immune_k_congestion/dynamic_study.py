"""
Dynamic Multi-Seed Study: forecast + anomaly-adaptive AI executor vs reactive methods
====================================================================================
Paper IEEE 30-bus case (Table 1 costs, 30 MW limits), 14 dispatch steps per run.
Each seed randomizes the scenario:
  - smooth load ramp 0.85x -> ~1.02x with SCADA noise
  - t=5 : sudden load jump of +8..12%            (unforecastable anomaly)
  - t=8 : localized +10..14 MW spike at a random heavy load bus
  - t=10: outage of a random line (from lines survivable without load shedding)
Dispatch decided at t is held until load t+1 arrives -> "forward overload" = overload at t+1.

Methods:
  1. Paper PSO (corrected) reactive : re-solve each step at current load (Table 2 settings)
  2. Immune-KS reactive               : re-solve each step at current load
  3. Immune-KS predictive (old)       : predict_and_act (Kalman + Markov)
  4. Adaptive executor + rule adapter
  5. Adaptive executor + AI (LLM) adapter (AI only on anomalies, off the fast path)

Usage: python dynamic_study.py [n_seeds] [--no-llm]
Outputs: results/dynamic_study.md, results/dynamic_study.csv, results/dynamic_study.png
"""
import csv
import os
import sys
import time

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from loadflow_nr import load_case30
from congestion import DispatchProblem, pso_paper, PAPER_COST, make_outage_case
from queen_manager import ThymusGate
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver
from adaptive_executor import AdaptiveImmuneExecutor, RuleAdapter, LLMAdapter

LIMIT = 30.0
T = 14
SURVIVABLE_OUTAGES = (3, 13, 14, 20, 30)   # 3-4, 9-10, 4-12, 16-17, 22-24 (no shedding needed)
SPIKE_BUSES = (6, 7, 11, 20, 29)          # 0-based: buses 7, 8, 12, 21, 30
METHODS = ("Paper PSO (reactive)", "Immune-KS (reactive)", "Immune-KS predictive (old)",
           "Adaptive + rules", "Adaptive + AI (LLM)")


def _clearable(case, steps, t_range):
    """True if every step in t_range can be cleared by generation re-dispatch alone (no shedding)."""
    for t in t_range:
        r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            case, "chk", LIMIT, coeffs=PAPER_COST, pd_override=steps[t][1], qd_override=steps[t][2])
        if not (r.feasible and r.shed_mw <= 1e-6):
            return False
    return True


def _sample(c30, rng):
    pd0, qd0 = c30["bus"][:, 2].copy(), c30["bus"][:, 3].copy()
    jump = rng.uniform(0.08, 0.12)
    spike_bus = int(rng.choice(SPIKE_BUSES))
    spike_mw = rng.uniform(10.0, 14.0)
    order = list(rng.permutation(SURVIVABLE_OUTAGES))
    steps = []
    for t in range(T + 1):
        sc = 0.85 + 0.012 * t + (jump if t >= 5 else 0.0)
        pd = np.maximum(0.0, pd0 * sc + rng.normal(0.0, 0.15, len(pd0)) * (pd0 > 0))
        qd = qd0 * sc
        if t >= 8:
            pd[spike_bus] += spike_mw
            qd[spike_bus] += spike_mw / 3.0
        steps.append([None, pd, qd, sc])
    return steps, jump, spike_bus, spike_mw, order


def build_trajectory(c30, seed=0, max_tries=25):
    """Random scenario that stays inside the base paper's premise: congestion is clearable by
    generation re-dispatch alone (no load shedding) at every step, including after the outage.
    Scenarios beyond grid capacity are re-drawn, so methods are compared on re-dispatch only."""
    rng = np.random.default_rng(seed)
    outage = None
    for _ in range(max_tries):
        steps, jump, spike_bus, spike_mw, order = _sample(c30, rng)
        if not _clearable(c30, steps, range(T + 1)):
            continue
        outage = next((int(c) for c in order
                       if _clearable(make_outage_case(c30, [int(c)]), steps, range(10, T + 1))), None)
        if outage is not None:
            break
    for t in range(T + 1):
        steps[t][0] = make_outage_case(c30, [outage]) if (outage is not None and t >= 10) else c30
        steps[t] = tuple(steps[t])
    br = c30["branch"][outage, :2].astype(int) if outage is not None else None
    meta = {"jump_pct": round(jump * 100, 1), "spike_bus": spike_bus + 1, "spike_mw": round(spike_mw, 1),
            "outage": (f"{br[0]}-{br[1]}" if br is not None else "none")}
    return steps, meta


def gate(case, pd, qd):
    return ThymusGate(case, line_limit=LIMIT, coeffs=PAPER_COST, pd_override=pd, qd_override=qd)


def run_method(steps, decide):
    log = []
    pg_ctrl = None
    for t in range(T):
        case, pd, qd, _ = steps[t]
        t0 = time.perf_counter()
        pg_full, info = decide(t, case, pd, qd, pg_ctrl)
        ms = (time.perf_counter() - t0) * 1e3
        g_now = gate(case, pd, qd)
        pg_ctrl = pg_full[g_now.ctrl_pos]
        v_now = g_now.verify(pg_ctrl)
        nc, npd, nqd, _ = steps[t + 1]
        v_nxt = gate(nc, npd, nqd).verify(pg_ctrl)
        log.append({"t": t, "over_now": v_now.total_over, "over_next": v_nxt.total_over,
                    "cost": v_now.cost, "shed": info.get("shed", 0.0),
                    "ms": info.get("fast_ms", ms), "ai_ms": info.get("ai_ms", 0.0),
                    "action": info.get("action", ""), "anom": info.get("anom", []),
                    "note": info.get("note", "")})
    return log


def deciders(use_llm, router):
    def pso_decide(t, case, pd, qd, pg_ctrl):
        cc = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
        cc["bus"][:, 2], cc["bus"][:, 3] = pd, qd
        r = pso_paper(DispatchProblem(cc, line_limit=LIMIT), seed=t, swarm=50, iters=25, lam=20.0, bill_slack=True)
        b = r["best"]
        return (b["pf"]["Pg"] if b["pf"] is not None else case["gen"][:, 1]), {"action": "PSO"}

    def ik_reactive(t, case, pd, qd, pg_ctrl):
        r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            case, f"r{t}", LIMIT, coeffs=PAPER_COST, pd_override=pd, qd_override=qd)
        return r.pg_full, {"action": "SOLVE", "shed": r.shed_mw}

    old = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False)

    def ik_old(t, case, pd, qd, pg_ctrl):
        dec, r = old.predict_and_act(case, pd, qd, pg_ctrl, scenario_id=f"o{t}", line_limit=LIMIT)
        return r.pg_full, {"action": dec.intent, "shed": r.shed_mw}

    def exec_decider(ex):
        def f(t, case, pd, qd, pg_ctrl):
            s = ex.step(case, pd, qd, pg_ctrl)
            return s.pg_full, {"action": s.action, "shed": s.shed_mw, "fast_ms": s.fast_ms,
                               "ai_ms": s.ai_ms, "anom": s.anomalies, "note": s.ai_note}
        return f

    ai_adapter = LLMAdapter(router) if (use_llm and router is not None) else RuleAdapter()
    return {
        METHODS[0]: pso_decide,
        METHODS[1]: ik_reactive,
        METHODS[2]: ik_old,
        METHODS[3]: exec_decider(AdaptiveImmuneExecutor(30, RuleAdapter(), LIMIT, PAPER_COST)),
        METHODS[4]: exec_decider(AdaptiveImmuneExecutor(30, ai_adapter, LIMIT, PAPER_COST)),
    }


def main():
    n_seeds = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 10
    use_llm = "--no-llm" not in sys.argv
    router = None
    if use_llm:
        try:
            from llm_router import LLMRouter
            router = LLMRouter(timeout_s=20.0)
        except Exception:
            router = None
    c30 = load_case30()
    ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(c30, "warm", LIMIT, coeffs=PAPER_COST)

    runs = []   # one dict per (seed, method)
    first_logs = {}
    for sd in range(n_seeds):
        steps, meta = build_trajectory(c30, sd)
        dec = deciders(use_llm, router)
        for name in METHODS:
            log = run_method(steps, dec[name])
            ai = [r["ai_ms"] for r in log if r["ai_ms"] > 0]
            ai_fallbacks = sum(1 for r in log if "AI unavailable" in r["note"])
            runs.append({"seed": sd, "method": name, **meta,
                         "fwd_over": sum(r["over_next"] for r in log),
                         "steps_hit": sum(r["over_next"] > 1e-3 for r in log),
                         "over_now": sum(r["over_now"] for r in log),
                         "cost": float(np.mean([r["cost"] for r in log])),
                         "shed": sum(r["shed"] for r in log),
                         "fast_ms": float(np.mean([r["ms"] for r in log])),
                         "fast_ms_max": float(np.max([r["ms"] for r in log])),
                         "ai_calls": len(ai), "ai_ms": float(np.mean(ai)) if ai else 0.0,
                         "ai_fallbacks": ai_fallbacks})
            if sd == 0:
                first_logs[name] = log
        print(f"seed {sd}: {meta} | " + " | ".join(
            f"{r['method'].split(' (')[0][:14]}={r['fwd_over']:.1f}" for r in runs if r["seed"] == sd))

    with open(os.path.join(DIR, "results", "dynamic_study.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0].keys()))
        w.writeheader()
        w.writerows(runs)

    def col(m, k):
        return np.array([r[k] for r in runs if r["method"] == m], float)

    def pval(a, b):
        d = col(a, "fwd_over") - col(b, "fwd_over")
        if np.allclose(d, 0):
            return float("nan")
        return float(wilcoxon(col(a, "fwd_over"), col(b, "fwd_over")).pvalue)

    L = [f"# Dynamic Multi-Seed Study ({n_seeds} randomized scenarios) — paper IEEE 30-bus", "",
         "Each seed: load ramp 0.85x->1.02x with SCADA noise (scenarios drawn so congestion is clearable by re-dispatch, as in the base paper), **t=5 sudden +8..12% jump**, "
         "**t=8 +10..14 MW spike at a random heavy bus**, **t=10 random line outage**. "
         "Dispatch from step t is held until load t+1 arrives (forward overload).", "",
         "| Method | Fwd overload (MW) mean ± std | Steps hit /14 (mean) | Overload at decision time (MW) | Mean cost ($/hr) | Load shed (MW) "
         "| Fast loop mean / max (ms) | AI calls / run | AI time (ms) | AI fallbacks |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m in METHODS:
        fo = col(m, "fwd_over")
        L.append(f"| {m} | {fo.mean():.2f} ± {fo.std():.2f} | {col(m, 'steps_hit').mean():.1f} | {col(m, 'over_now').mean():.2f} | "
                 f"{col(m, 'cost').mean():.2f} | {col(m, 'shed').mean():.2f} | "
                 f"{col(m, 'fast_ms').mean():.0f} / {col(m, 'fast_ms_max').max():.0f} | "
                 f"{col(m, 'ai_calls').mean():.1f} | {col(m, 'ai_ms').mean():.0f} | {col(m, 'ai_fallbacks').sum():.0f} |")
    base = col(METHODS[0], "fwd_over").mean()
    L += ["", "**Paired Wilcoxon signed-rank tests on forward overload:**", ""]
    for a, b in ((METHODS[4], METHODS[0]), (METHODS[3], METHODS[0]), (METHODS[4], METHODS[1]),
                 (METHODS[3], METHODS[1]), (METHODS[4], METHODS[3])):
        red = (1 - col(a, "fwd_over").mean() / max(col(b, "fwd_over").mean(), 1e-9)) * 100
        L.append(f"- {a} vs {b}: {red:+.1f}% reduction, p = {pval(a, b):.4g}")
    L += ["", f"Reduction vs paper PSO: rules {100 * (1 - col(METHODS[3], 'fwd_over').mean() / base):.1f}%, "
          f"AI {100 * (1 - col(METHODS[4], 'fwd_over').mean() / base):.1f}%.", "",
          "## Per-seed forward overload (MW)", "",
          "| Seed | Jump | Spike | Outage | " + " | ".join(METHODS) + " |", "|---:|---:|---|---|" + "---:|" * len(METHODS)]
    for sd in range(n_seeds):
        rs = {r["method"]: r for r in runs if r["seed"] == sd}
        r0 = rs[METHODS[0]]
        L.append(f"| {sd} | +{r0['jump_pct']}% | bus {r0['spike_bus']} +{r0['spike_mw']} MW | {r0['outage']} | "
                 + " | ".join(f"{rs[m]['fwd_over']:.2f}" for m in METHODS) + " |")
    L += ["", "## Seed 0 trace: Adaptive + AI actions and adaptations", "",
          "| t | Action | Anomalies detected | AI adaptation (applies next step) |", "|---:|---|---|---|"]
    for r in first_logs[METHODS[4]]:
        L.append(f"| {r['t']} | {r['action']} | {'; '.join(r['anom']) or '-'} | {r['note'] or '-'} |")
    md = "\n".join(L)
    with open(os.path.join(DIR, "results", "dynamic_study.md"), "w", encoding="utf-8") as f:
        f.write(md + "\n\n![dynamic](dynamic_study.png)\n")
    print(md.encode("ascii", "replace").decode("ascii"))

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), dpi=150)
    cols = ["#dc2626", "#9ca3af", "#2563eb", "#14b8a6", "#0f766e"]
    short = ["Paper PSO", "Immune-KS\nreactive", "Immune-KS\npredictive (old)", "Adaptive\n+ rules", "Adaptive\n+ AI"]
    bp = ax[0].boxplot([col(m, "fwd_over") for m in METHODS], patch_artist=True, widths=0.55)
    for patch, c in zip(bp["boxes"], cols):
        patch.set_facecolor(c); patch.set_alpha(0.75)
    ax[0].set_xticks(range(1, 6)); ax[0].set_xticklabels(short, fontsize=8)
    ax[0].set_ylabel("Total forward overload per run (MW)")
    ax[0].set_title(f"(a) Overload reaching the grid, {n_seeds} randomized runs", fontweight="bold")
    ax[0].grid(axis="y", alpha=0.3)
    w = 0.16
    for i, m in enumerate(METHODS):
        ax[1].bar(np.arange(T) + (i - 2) * w, [r["over_next"] for r in first_logs[m]], w, color=cols[i],
                  label=short[i].replace("\n", " "))
    ax[1].set_xlabel("Step t (seed 0)"); ax[1].set_ylabel("Overload at t+1 (MW)")
    ax[1].set_title("(b) Seed-0 trace: jump t=5, spike t=8, outage t=10", fontweight="bold")
    ax[1].legend(fontsize=7); ax[1].grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(os.path.join(DIR, "results", "dynamic_study.png"))


if __name__ == "__main__":
    main()
