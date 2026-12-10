"""
Exact Head-to-Head: Immune-KS vs Varghese et al. (Franklin Open 12 (2025) 100303)
================================================================================
Same system, same values as the paper:
  - PyPower case30(), 100 MVA base, Table 1 cost coefficients
  - 30 MW uniform line limit, Newton-Raphson load flow
  - Paper PSO (Table 2): swarm=50, iters=25, w=0.5, c1=1.5, c2=2.0, penalty lambda=20

Two paper-PSO variants are run:
  A. "As published"  : slack generator is a free particle (unbilled), sending-end |Pf| only
                       -> reproduces the paper's ~$640 objective; then re-checked with true physics.
  B. "Corrected"     : slack billed at its solved output, both line ends, voltage/slack limits.

Outputs (results/):
  paper_headtohead.md, paper_headtohead.csv, paper_headtohead.png
"""
import csv
import os
import sys
import time

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from loadflow_nr import load_case30, run_pf
from congestion import DispatchProblem, pso_paper, PAPER_COST
from queen_manager import ThymusGate
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver

LIMIT = 30.0
LINE15 = 15  # 0-based branch index, bus 12-13 (paper's congested "Line 15")
PAPER = {"cost_before": 854.76, "cost_after": 639.87, "atc15_after": 21.11,
         "iters": 19, "time_s": 15.4}
N_SEEDS = 30
LOAD_SCALES = (0.90, 1.00, 1.10, 1.20)  # paper Sec. 5 "varying load scenarios"
N_SEEDS_DYN = 10


def conv_iter(feas_hist, rel=1e-4):
    """First PSO iteration whose best feasible cost is within `rel` of the final one."""
    vals = [v for _, v in feas_hist]
    final = vals[-1]
    if not np.isfinite(final):
        return None
    for it, v in enumerate(vals):
        if np.isfinite(v) and v <= final * (1 + rel):
            return it
    return len(vals) - 1


def immune_k(case, load_scale=1.0, seed=0):
    solver = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False)
    return solver.solve(case, f"paper_s{load_scale}", LIMIT, "MW",
                        coeffs=PAPER_COST, load_scale=load_scale, seed=seed)


def true_check(case, pg_ctrl, load_scale=1.0):
    return ThymusGate(case, line_limit=LIMIT, limit_mode="MW", coeffs=PAPER_COST,
                      load_scale=load_scale).verify(pg_ctrl)


def stats(xs):
    xs = np.asarray(xs, float)
    return float(np.mean(xs)), float(np.std(xs)), float(np.min(xs)), float(np.max(xs))


def main():
    out = os.path.join(DIR, "results")
    os.makedirs(out, exist_ok=True)
    c30 = load_case30()
    _ = run_pf(c30, return_jacobian=True)  # warm BLAS
    immune_k(c30)  # warm imports / caches

    # ---------------- Before re-dispatch (paper Table 4) ----------------
    gate0 = ThymusGate(c30, line_limit=LIMIT, limit_mode="MW", coeffs=PAPER_COST)
    ver0 = gate0.verify(c30["gen"][gate0.ctrl_pos, 1])
    flow0 = ver0.flow_vec

    # ---------------- Static case, multi-seed ----------------
    rows = []
    ik_runs, bug_runs, cor_runs = [], [], []
    for sd in range(N_SEEDS):
        r = immune_k(c30, 1.0, sd)
        ik_runs.append(r)

        pb = DispatchProblem(c30, line_limit=LIMIT, load_scale=1.0)
        rb = pso_paper(pb, seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=False)
        chk = true_check(c30, rb["particle"][1:])
        bug_runs.append({"claimed": rb["billed_fitness"], "true": chk, "evals": rb["evals"],
                         "time_ms": rb["time_s"] * 1e3})

        pc = DispatchProblem(c30, line_limit=LIMIT, load_scale=1.0)
        rc = pso_paper(pc, seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=True)
        cor_runs.append({"best": rc["best"], "evals": rc["evals"], "time_ms": rc["time_s"] * 1e3,
                         "conv_it": conv_iter(rc["feas_history"])})

    def add(method, feas, costs, evals, tms, extra=""):
        m, s, lo, hi = stats(costs)
        rows.append({"scenario": "Paper case (1.00x)", "method": method, "feasible": f"{feas}/{N_SEEDS}",
                     "mean_cost": round(m, 2), "std_cost": round(s, 2), "best_cost": round(lo, 2),
                     "worst_cost": round(hi, 2), "mean_evals": round(float(np.mean(evals)), 1),
                     "mean_time_ms": round(float(np.mean(tms)), 1), "note": extra})

    add("Paper PSO - as published (claimed objective)", "n/a",
        [b["claimed"] for b in bug_runs], [b["evals"] for b in bug_runs],
        [b["time_ms"] for b in bug_runs], "unbilled slack, sending-end only")
    add("Paper PSO - as published (true AC check)", sum(b["true"].feasible for b in bug_runs),
        [b["true"].cost for b in bug_runs], [b["evals"] for b in bug_runs],
        [b["time_ms"] for b in bug_runs], "same dispatch, real physics")
    add("Paper PSO - corrected physics", sum(bool(c["best"]["feasible"]) for c in cor_runs),
        [c["best"]["cost"] for c in cor_runs], [c["evals"] for c in cor_runs],
        [c["time_ms"] for c in cor_runs],
        f"converged at iter {np.mean([c['conv_it'] for c in cor_runs if c['conv_it'] is not None]):.1f} (mean)")
    add("Immune-KS (ours)", sum(r.feasible for r in ik_runs), [r.cost for r in ik_runs],
        [r.nr_evals for r in ik_runs], [r.time_ms for r in ik_runs], "deterministic fast path")

    # Line flows after (seed 0) for Table 5 / Fig. 3 analogue
    ik0 = ik_runs[0]
    gate_ik = ThymusGate(c30, line_limit=LIMIT, limit_mode="MW", coeffs=PAPER_COST)
    v_ik = gate_ik.verify(ik0.pg_full[gate_ik.ctrl_pos])
    v_bug = bug_runs[0]["true"]
    cor_best = min(cor_runs, key=lambda c: c["best"]["cost"])["best"]

    # ---------------- Varying load (paper Sec. 5 dynamic loading) ----------------
    dyn = []
    for ls in LOAD_SCALES:
        ik_c, ik_f, ik_e, ik_t = [], 0, [], []
        ps_c, ps_f, ps_e, ps_t, ps_it = [], 0, [], [], []
        for sd in range(N_SEEDS_DYN):
            r = immune_k(c30, ls, sd)
            ik_f += r.feasible
            ik_e.append(r.nr_evals); ik_t.append(r.time_ms)
            if r.feasible:
                ik_c.append(r.cost)
            p = DispatchProblem(c30, line_limit=LIMIT, load_scale=ls)
            rp = pso_paper(p, seed=sd, swarm=50, iters=150, lam=20.0, bill_slack=True)
            ps_f += bool(rp["best"]["feasible"])
            ps_e.append(rp["evals"]); ps_t.append(rp["time_s"] * 1e3)
            if rp["best"]["feasible"]:
                ps_c.append(rp["best"]["cost"])
                ci = conv_iter(rp["feas_history"])
                if ci is not None:
                    ps_it.append(ci)
        dyn.append({
            "load": ls,
            "ik_feas": ik_f, "ik_cost": np.mean(ik_c) if ik_c else np.nan,
            "ik_evals": np.mean(ik_e), "ik_ms": np.mean(ik_t),
            "pso_feas": ps_f, "pso_cost": np.mean(ps_c) if ps_c else np.nan,
            "pso_evals": np.mean(ps_e), "pso_ms": np.mean(ps_t),
            "pso_conv_it": np.mean(ps_it) if ps_it else np.nan,
        })

    # ---------------- Save CSV ----------------
    with open(os.path.join(out, "paper_headtohead.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---------------- Figure (paper Fig. 3 style) ----------------
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8), dpi=150)
    idx = np.arange(len(flow0))
    ax = axes[0]
    ax.bar(idx - 0.2, flow0, 0.4, label="Before re-dispatch", color="#9ca3af")
    ax.bar(idx + 0.2, v_ik.flow_vec, 0.4, label="After Immune-KS", color="#0f766e")
    ax.axhline(LIMIT, color="#dc2626", ls="--", lw=1.2, label="30 MW limit")
    ax.set_title("(a) Line flows max(|Pf|,|Pt|) before/after", fontweight="bold")
    ax.set_xlabel("Line index"); ax.set_ylabel("MW"); ax.legend(fontsize=8)

    ax = axes[1]
    labels = ["Paper\nclaimed", "Paper PSO\n(true check)", "Paper PSO\n(corrected)", "Immune-KS"]
    vals = [rows[0]["mean_cost"], rows[1]["mean_cost"], rows[2]["mean_cost"], rows[3]["mean_cost"]]
    cols = ["#fca5a5", "#dc2626", "#6b7280", "#0f766e"]
    bars = ax.bar(labels, vals, color=cols, edgecolor="#111827", lw=0.6)
    for b, v, r in zip(bars, vals, rows):
        ax.text(b.get_x() + b.get_width() / 2, v + 5, f"${v:.2f}\nfeas {r['feasible']}",
                ha="center", fontsize=7.5)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.set_title(f"(b) Generation cost, {N_SEEDS} seeds", fontweight="bold")
    ax.set_ylabel("$/hr")

    ax = axes[2]
    ev = [rows[2]["mean_evals"], rows[3]["mean_evals"]]
    tm = [rows[2]["mean_time_ms"], rows[3]["mean_time_ms"]]
    t_label = "Time (ms)"
    # The manuscript quotes latencies only from the clean serial benchmark (results/clean_timing.csv);
    # use its medians here so the figure matches Table V.
    ct_path = os.path.join(out, "clean_timing.csv")
    if os.path.exists(ct_path):
        import csv as _csv
        with open(ct_path, newline="", encoding="utf-8") as fh:
            ct = {(r["suite"], r["method"]): float(r["median_ms"]) for r in _csv.DictReader(fh)}
        key = "30-bus 1.00x (static)"
        if (key, "Corrected PSO (serial)") in ct and (key, "Immune-KS") in ct:
            tm = [ct[(key, "Corrected PSO (serial)")], ct[(key, "Immune-KS")]]
            t_label = "Median time (ms, clean serial)"
    x2 = np.arange(2)
    ax.bar(x2 - 0.2, ev, 0.4, label="AC load flows", color="#6b7280")
    ax.bar(x2 + 0.2, tm, 0.4, label=t_label, color="#0f766e")
    ax.set_yscale("log"); ax.set_xticks(x2); ax.set_xticklabels(["Corrected PSO", "Immune-KS"])
    for xi, (e, t) in enumerate(zip(ev, tm)):
        ax.text(xi - 0.2, e * 1.1, f"{e:.0f}", ha="center", fontsize=8)
        ax.text(xi + 0.2, t * 1.1, f"{t:.1f}", ha="center", fontsize=8)
    ax.set_title("(c) Computational effort (log)", fontweight="bold"); ax.legend(fontsize=8)
    plt.tight_layout()
    fig.savefig(os.path.join(out, "paper_headtohead.png"))
    plt.close(fig)

    # ---------------- Markdown report ----------------
    gnames = ["G1 (bus 1, slack)", "G2 (bus 2)", "G3 (bus 22)", "G4 (bus 27)", "G5 (bus 23)", "G6 (bus 13)"]
    L = [
        "# Immune-KS vs Varghese et al. (Franklin Open 2025) — Exact Head-to-Head",
        "",
        "Same system and values as the paper: PyPower `case30()`, Table 1 costs, 30 MW line limit, "
        "NR load flow; paper PSO with Table 2 settings (swarm 50, 25 iters, w=0.5, c1=1.5, c2=2, lambda=20).",
        "",
        f"## 1. Static paper case ({N_SEEDS} seeds)",
        "",
        "| Method | Feasible | Mean cost ($/hr) | Std | Best | Worst | AC load flows | Time (ms) | Note |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        L.append(f"| {r['method']} | {r['feasible']} | {r['mean_cost']:.2f} | {r['std_cost']:.2f} | "
                 f"{r['best_cost']:.2f} | {r['worst_cost']:.2f} | {r['mean_evals']:.0f} | {r['mean_time_ms']:.1f} | {r['note']} |")
    L += [
        "",
        f"Paper reported: cost ${PAPER['cost_before']} -> ${PAPER['cost_after']}, converged in "
        f"{PAPER['iters']} iterations, {PAPER['time_s']} s.",
        "",
        "## 2. Dispatch and Line 15 (bus 12-13) after re-dispatch (seed 0)",
        "",
        "| Generator | Before (case file) | Paper PSO as published (true) | Paper PSO corrected (best) | Immune-KS |",
        "|---|---:|---:|---:|---:|",
    ]
    for g in range(6):
        L.append(f"| {gnames[g]} | {ver0.pg_full[g]:.2f} | {v_bug.pg_full[g]:.2f} | "
                 f"{cor_best['pf']['Pg'][g]:.2f} | {v_ik.pg_full[g]:.2f} |")
    cor_flow15 = float(cor_best["flow"][LINE15])
    L += [
        f"| **Line 15 flow (MW)** | {flow0[LINE15]:.2f} | {v_bug.flow_vec[LINE15]:.2f} | {cor_flow15:.2f} | {v_ik.flow_vec[LINE15]:.2f} |",
        f"| **Line 15 ATC (MW)** | {LIMIT - flow0[LINE15]:.2f} | {LIMIT - v_bug.flow_vec[LINE15]:.2f} | "
        f"{LIMIT - cor_flow15:.2f} | {LIMIT - v_ik.flow_vec[LINE15]:.2f} |",
        f"| **Overloaded lines** | {ver0.n_viol_lines} | {v_bug.n_viol_lines} | 0 | {v_ik.n_viol_lines} |",
        f"| **Max line loading** | {ver0.max_flow_ratio*100:.1f}% | {v_bug.max_flow_ratio*100:.1f}% | "
        f"{float(np.max(cor_best['flow']))/LIMIT*100:.1f}% | {v_ik.max_flow_ratio*100:.1f}% |",
        f"| **Total cost ($/hr, billed slack)** | {ver0.cost:.2f} | {v_bug.cost:.2f} | {cor_best['cost']:.2f} | {v_ik.cost:.2f} |",
        "",
        f"Paper reported Line 15 ATC after re-dispatch = {PAPER['atc15_after']} MW.",
        "",
        f"## 3. Varying load (paper Sec. 5; PSO given 150 iterations, {N_SEEDS_DYN} seeds each)",
        "",
        "| Load | Immune-KS feasible | Immune-KS cost | Immune-KS AC flows | Immune-KS ms | PSO feasible | PSO cost | PSO conv. iter | PSO AC flows | PSO ms |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for d in dyn:
        L.append(f"| {d['load']:.2f}x | {d['ik_feas']}/{N_SEEDS_DYN} | {d['ik_cost']:.2f} | {d['ik_evals']:.0f} | {d['ik_ms']:.1f} | "
                 f"{d['pso_feas']}/{N_SEEDS_DYN} | {d['pso_cost']:.2f} | {d['pso_conv_it']:.1f} | {d['pso_evals']:.0f} | {d['pso_ms']:.0f} |")
    L += ["", "![head-to-head](paper_headtohead.png)", ""]
    with open(os.path.join(out, "paper_headtohead.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    t0 = time.perf_counter()
    main()
    print(f"\n[done in {time.perf_counter() - t0:.1f} s]")
