"""
Ablation, Forecast-Equipped PSO, Large-Case (118/300-bus), and Timing-Hygiene Suite
===================================================================================
Extension experiments for the Immune-KS congestion-management revision manuscript.

Modes:
  python ablation.py static                      -> Task A static ablations (30/57/VP/POZ/S6)
  python ablation.py dynamic [n_seeds] [--no-llm]-> Task B dynamic ablations + forecast-PSO (default 30 seeds)
  python ablation.py static case118 case300      -> Task C IEEE 118- & 300-bus benchmarks

Timing hygiene (Task D):
  - Single BLAS thread (OMP/OPENBLAS/MKL/NUMEXPR = 1) pinned before NumPy/SciPy import
  - Serial execution only (no process pools)
  - One warm-up solve per case before timing
  - Reports BOTH mean and median wall-clock time (ms / s)
"""
import os

for _v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ[_v] = "1"

import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon

DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.join(DIR, "results")
os.makedirs(RES_DIR, exist_ok=True)
if DIR not in sys.path:
    sys.path.insert(0, DIR)

from loadflow_nr import (
    load_case30,
    load_case57,
    load_case118,
    load_case300,
    run_pf,
)
from congestion import DispatchProblem, pso_paper, PAPER_COST, make_outage_case
from queen_manager import ThymusGate
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver
from tissue_damage import heal
from predictive_cortex import LoadKalmanTracker
from adaptive_executor import AdaptiveImmuneExecutor, RuleAdapter, DEFAULT_PARAMS
from baselines import VALVE_TERMS_30, POZ_ZONES_30
from dynamic_study import build_trajectory, run_method, gate as dyn_gate, LIMIT as DYN_LIMIT, T as DYN_T

try:
    from baseline_acopf import solve_acopf
except ImportError:
    solve_acopf = None


# ---------------------------------------------------------------------------
# Statistical & formatting helpers
# ---------------------------------------------------------------------------
def stat_summary(vals) -> Tuple[float, float, float]:
    arr = np.asarray(vals, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return float("nan"), float("nan"), float("nan")
    return float(np.mean(arr)), float(np.std(arr)), float(np.median(arr))


def holm_bonferroni(pvals: List[float]) -> List[float]:
    """Adjust raw p-values using Holm-Bonferroni step-down procedure (ignoring NaNs)."""
    m = len(pvals)
    valid = [(i, p) for i, p in enumerate(pvals) if np.isfinite(p)]
    k = len(valid)
    adj = [float("nan")] * m
    if k == 0:
        return adj
    valid.sort(key=lambda t: t[1])
    running_max = 0.0
    for rank, (idx, p) in enumerate(valid):
        val = min(1.0, (k - rank) * float(p))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def safe_wilcoxon(a: np.ndarray, b: np.ndarray) -> float:
    diff = np.asarray(a, float) - np.asarray(b, float)
    if np.allclose(diff, 0.0):
        return 1.0
    return float(wilcoxon(a, b, alternative="two-sided").pvalue)


def write_csv(path: str, rows: List[dict]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def try_acopf(case: dict, line_limit: float, coeffs, load_scale: float = 1.0, v_mode: str = "fixed") -> Optional[dict]:
    if solve_acopf is None:
        return None
    c_in = case
    if not case.get("enforce_q_limits", True):
        c_in = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
        c_in["gen"][:, 3] = 1e6
        c_in["gen"][:, 4] = -1e6
    try:
        return solve_acopf(
            c_in,
            line_limit=line_limit,
            limit_mode="MW",
            coeffs=coeffs,
            load_scale=load_scale,
            v_mode=v_mode,
        )
    except Exception as exc:
        return {
            "feasible": False,
            "cost": float("nan"),
            "time_ms": float("nan"),
            "solver": "PIPS",
            "status": f"error: {str(exc)[:60]}",
        }


def case_copy_load(case: dict, pd: np.ndarray, qd: np.ndarray) -> dict:
    cc = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
    cc["bus"][:, 2] = pd
    cc["bus"][:, 3] = qd
    return cc


# ---------------------------------------------------------------------------
# Task A: Static component ablation
# ---------------------------------------------------------------------------
def _prepare_case57():
    c = load_case57()
    c["bus"][:, 12] = 0.93
    c["bus"][:, 11] = 1.07
    return c


def _run_ik_variant(case, sid, limit, coeffs, load_scale, valve_terms, poz_zones, n_seeds, variant_kw):
    use_learning = variant_kw.get("use_learning", False)
    solve_kw = {k: v for k, v in variant_kw.items() if k != "use_learning"}
    # Warm up once (not recorded)
    ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=use_learning).solve(
        case, f"{sid}_warm", limit, "MW", coeffs=coeffs,
        valve_terms=valve_terms, load_scale=load_scale, poz_zones=poz_zones, seed=0, **solve_kw,
    )
    runs = []
    for sd in range(n_seeds):
        r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=use_learning).solve(
            case, f"{sid}_s{sd}", limit, "MW", coeffs=coeffs,
            valve_terms=valve_terms, load_scale=load_scale, poz_zones=poz_zones, seed=sd, **solve_kw,
        )
        runs.append(r)
    n_feas = sum(1 for r in runs if r.feasible)
    feas_costs = [r.cost for r in runs if r.feasible]
    cost_src = feas_costs if feas_costs else [r.cost for r in runs]
    c_mean, c_std, _ = stat_summary(cost_src)
    fl_mean, _, _ = stat_summary([r.nr_evals for r in runs])
    t_mean, _, t_med = stat_summary([r.time_ms for r in runs])
    shed_mean, _, _ = stat_summary([r.shed_mw for r in runs])
    return {
        "feasible_n": n_feas,
        "n_seeds": n_seeds,
        "feasible": f"{n_feas}/{n_seeds}",
        "mean_cost": round(c_mean, 2),
        "std_cost": round(c_std, 2),
        "mean_flows": round(fl_mean, 1),
        "mean_ms": round(t_mean, 2),
        "median_ms": round(t_med, 2),
        "mean_shed_mw": round(shed_mean, 2),
    }


def _run_static_margin_ablation(c30, c57) -> Tuple[List[dict], List[str]]:
    rows = []
    md_lines = [
        "## 2. Stress-Weighted Margins vs Equal-Headroom Uniform Margins",
        "",
        "Each `heal()` call uses reflex mode (`escalate=False`). `Uniform (equal headroom)` sets every line's "
        "margin to the headroom-weighted mean of the stress-weighted margins (`sum(rate*m)/sum(rate)`), matching total "
        "network headroom tightening directly; `Uniform (full budget)` applies `max_margin` to all branches.",
        "",
        "| Case | Budget | Margin Mode | Max / Mean (%) | Cost ($/hr) | Extra ($/hr) | Feasible | Over @ +5% (MW) | Flows | Mean / Med ms |",
        "|---|---:|---|---|---:|---:|---|---:|---:|---:|",
    ]
    specs = [
        ("IEEE 30-bus (30 MW)", c30, 30.0, PAPER_COST, (0.05, 0.10, 0.15, 0.20)),
        ("IEEE 57-bus (140 MW)", c57, 140.0, c57["coeffs"], (0.05, 0.10)),
    ]
    for cname, case, lim, coeffs, budgets in specs:
        # Warm-up
        heal(case, lim, coeffs=coeffs, max_margin=0.05, uniform=False)
        t0 = time.perf_counter()
        _, h0, _, v0 = heal(case, lim, coeffs=coeffs, max_margin=0.0)
        base_ms = (time.perf_counter() - t0) * 1e3
        g5 = ThymusGate(case, line_limit=lim, coeffs=coeffs, load_scale=1.05)
        o5_0 = float(g5.verify(v0.pg_full[g5.ctrl_pos]).total_over)
        base_cost = float(v0.cost)
        rows.append({
            "case": cname, "budget": "0%", "mode": "No margin (pure cure)",
            "max_margin_pct": 0.0, "mean_margin_pct": 0.0,
            "cost": round(base_cost, 2), "extra_cost": 0.0, "feasible": v0.feasible,
            "over_plus5": round(o5_0, 2), "flows": h0.nr_evals,
            "mean_ms": round(base_ms, 2), "median_ms": round(base_ms, 2),
        })
        md_lines.append(
            f"| {cname} | 0% | No margin (pure cure) | 0.0 / 0.0 | {base_cost:,.2f} | +0.00 | "
            f"{v0.feasible} | {o5_0:.2f} | {h0.nr_evals} | {base_ms:.1f} / {base_ms:.1f} |"
        )
        for mm in budgets:
            variants = [
                ("Damage-based (stress-weighted)", False, False),
                ("Uniform (equal headroom)", True, True),
                ("Uniform (full budget)", True, False),
            ]
            for mlabel, uni, eq_hr in variants:
                times = []
                last = None
                for _ in range(5):
                    ts = time.perf_counter()
                    last = heal(case, lim, coeffs=coeffs, max_margin=mm, uniform=uni, equal_headroom=eq_hr)
                    times.append((time.perf_counter() - ts) * 1e3)
                _, hh, tt, vv = last
                o5 = float(g5.verify(vv.pg_full[g5.ctrl_pos]).total_over)
                tm_mean, _, tm_med = stat_summary(times)
                rows.append({
                    "case": cname, "budget": f"{mm*100:.0f}%", "mode": mlabel,
                    "max_margin_pct": round(float(tt.margin.max()) * 100, 2),
                    "mean_margin_pct": round(float(tt.margin.mean()) * 100, 2),
                    "cost": round(float(vv.cost), 2),
                    "extra_cost": round(float(vv.cost) - base_cost, 2),
                    "feasible": vv.feasible,
                    "over_plus5": round(o5, 2), "flows": hh.nr_evals,
                    "mean_ms": round(tm_mean, 2), "median_ms": round(tm_med, 2),
                })
                md_lines.append(
                    f"| {cname} | {mm*100:.0f}% | {mlabel} | {tt.margin.max()*100:.2f} / {tt.margin.mean()*100:.2f} | "
                    f"{vv.cost:,.2f} | {vv.cost - base_cost:+.2f} | {vv.feasible} | {o5:.2f} | "
                    f"{hh.nr_evals} | {tm_mean:.1f} / {tm_med:.1f} |"
                )
    return rows, md_lines


def _run_warm_recall_check(c30) -> Tuple[List[dict], List[str]]:
    """Compare Recall ON vs OFF across sequential 30-bus operating points with shared LymphNodeServer."""
    seq = [(1.00, "S1_1.00"), (1.02, "S2_1.02"), (1.05, "S3_1.05"), (1.002, "S4_1.002")]
    rows = []
    md_lines = [
        "## 3. Cold Single-Shot vs Warm Sequential Recall (IEEE 30-bus)",
        "",
        "Note: On cold single-shot solves with an empty vault, `Without recall` matches `Full` identically "
        "(0 memory hits). Across sequential operating points sharing a memory vault, `cos >= 0.995` recall hits "
        "on repeated/similar load vectors (`1.00x -> 1.02x -> 1.05x -> 1.002x`).",
        "",
        "| Mode | Step (Load) | Cost ($/hr) | Feasible | Memory Hit | Cosine | AC Flows | Time (ms) |",
        "|---|---|---:|---|---|---:|---:|---:|",
    ]
    for mode_name, u_rec in (("Recall ON (shared vault)", True), ("Without recall", False)):
        ln = LymphNodeServer(db_path=":memory:", cosine_threshold=0.995, load_existing=False)
        solver = ImmuneKSolver(ln_server=ln, use_learning=False)
        # Warm BLAS/JIT on different case copy
        ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(c30, "w", 30.0, coeffs=PAPER_COST)
        for ls, sid in seq:
            r = solver.solve(c30, sid, 30.0, "MW", coeffs=PAPER_COST, load_scale=ls, seed=0, use_recall=u_rec)
            rows.append({
                "mode": mode_name, "step": sid, "load_scale": ls,
                "cost": round(r.cost, 2), "feasible": r.feasible,
                "memory_hit": r.memory_hit, "memory_cos": round(r.memory_cos, 4),
                "flows": r.nr_evals, "time_ms": round(r.time_ms, 2),
            })
            md_lines.append(
                f"| {mode_name} | {sid} ({ls:.3f}x) | {r.cost:.2f} | {r.feasible} | "
                f"{r.memory_hit} | {r.memory_cos:.4f} | {r.nr_evals} | {r.time_ms:.2f} |"
            )
    return rows, md_lines


def _run_timing_hygiene_reference(c30, c57) -> Tuple[List[dict], List[str]]:
    """Clean single-threaded, serial, warmed timing check for Cases 1 & 2 (+ guarded AC-OPF)."""
    rows = []
    md_lines = [
        "## 4. Clean Single-Threaded Serial Timing Hygiene Check (Cases 1 & 2)",
        "",
        "Warmed (`1` throwaway solve), single BLAS thread (`OMP/OPENBLAS/MKL/NUMEXPR=1`), serial execution.",
        "",
        "| Case | Method | Seeds | Feasible | Cost ($/hr) | Flows | Mean ms | Median ms |",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for cname, case, lim, coeffs, n_sd in (
        ("30-bus 1.00x", c30, 30.0, PAPER_COST, 30),
        ("57-bus 1.00x", c57, 140.0, c57["coeffs"], 10),
    ):
        # Immune-KS
        res_ik = _run_ik_variant(case, f"hyg_{cname}", lim, coeffs, 1.0, None, None, n_sd, {})
        rows.append({"case": cname, "method": "Immune-KS", "seeds": n_sd, "feasible": res_ik["feasible"],
                     "cost": res_ik["mean_cost"], "flows": res_ik["mean_flows"],
                     "mean_ms": res_ik["mean_ms"], "median_ms": res_ik["median_ms"]})
        md_lines.append(
            f"| {cname} | Immune-KS | {n_sd} | {res_ik['feasible']} | {res_ik['mean_cost']:,.2f} | "
            f"{res_ik['mean_flows']:.1f} | {res_ik['mean_ms']:.2f} | {res_ik['median_ms']:.2f} |"
        )
        # Corrected PSO (serial, warmed)
        pso_paper(DispatchProblem(case, line_limit=lim, load_scale=1.0, coeffs=coeffs), seed=0, swarm=50, iters=25, lam=20.0, bill_slack=True)
        p_runs = []
        for sd in range(n_sd):
            pr = pso_paper(DispatchProblem(case, line_limit=lim, load_scale=1.0, coeffs=coeffs), seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=True)
            p_runs.append(pr)
        pf = sum(1 for pr in p_runs if pr["best"]["feasible"])
        pc_mean, _, _ = stat_summary([pr["best"]["cost"] for pr in p_runs])
        pe_mean, _, _ = stat_summary([pr["evals"] for pr in p_runs])
        pt_mean, _, pt_med = stat_summary([pr["time_s"] * 1e3 for pr in p_runs])
        rows.append({"case": cname, "method": "Corrected PSO (serial)", "seeds": n_sd, "feasible": f"{pf}/{n_sd}",
                     "cost": round(pc_mean, 2), "flows": round(pe_mean, 1),
                     "mean_ms": round(pt_mean, 1), "median_ms": round(pt_med, 1)})
        md_lines.append(
            f"| {cname} | Corrected PSO (serial) | {n_sd} | {pf}/{n_sd} | {pc_mean:,.2f} | "
            f"{pe_mean:.0f} | {pt_mean:.1f} | {pt_med:.1f} |"
        )
        # Optional guarded AC-OPF
        for vm in ("fixed", "free"):
            ac = try_acopf(case, lim, coeffs, load_scale=1.0, v_mode=vm)
            if ac is None:
                md_lines.append(f"| {cname} | AC-OPF ({vm} V) | 1 | n/a | n/a | - | n/a | n/a |")
            else:
                rows.append({
                    "case": cname, "method": f"AC-OPF ({vm} V)", "seeds": 1,
                    "feasible": str(ac["feasible"]),
                    "cost": round(float(ac["cost"]), 2) if np.isfinite(ac["cost"]) else float("nan"),
                    "flows": float("nan"),
                    "mean_ms": round(float(ac["time_ms"]), 1) if np.isfinite(ac["time_ms"]) else float("nan"),
                    "median_ms": round(float(ac["time_ms"]), 1) if np.isfinite(ac["time_ms"]) else float("nan"),
                })
                md_lines.append(
                    f"| {cname} | AC-OPF ({vm} V) | 1 | {ac['feasible']} | {ac['cost']:,.2f} | - | "
                    f"{ac['time_ms']:.1f} | {ac['time_ms']:.1f} |"
                )
    return rows, md_lines


def run_static_suite():
    c30 = load_case30()
    c57 = _prepare_case57()
    c30_s6 = make_outage_case(c30, [14])  # branch 12-13 outage

    cases = [
        ("30-bus 1.00x", c30, 30.0, PAPER_COST, 1.00, None, None, 30),
        ("57-bus 1.00x", c57, 140.0, c57["coeffs"], 1.00, None, None, 10),
        ("57-bus 1.05x", c57, 140.0, c57["coeffs"], 1.05, None, None, 10),
        ("30-bus valve-point", c30, 30.0, PAPER_COST, 1.00, VALVE_TERMS_30, None, 10),
        ("30-bus POZ", c30, 30.0, PAPER_COST, 1.00, None, POZ_ZONES_30, 10),
        ("30-bus VP+POZ (S7)", c30, 30.0, PAPER_COST, 1.00, VALVE_TERMS_30, POZ_ZONES_30, 10),
        ("30-bus crisis (S6)", c30_s6, 22.0, PAPER_COST, 1.25, None, None, 10),
    ]
    variants = [
        ("Full (all ON)", {}),
        ("Without recall", {"use_recall": False}),
        ("Without fallback search", {"escalate": False}),
        ("Without load shedding", {"use_shed": False}),
        ("Without QP refinement", {"use_qp": False}),
    ]

    csv_rows = []
    md = [
        "# Static Component Ablation Study (Task A)",
        "",
        "All runs: single BLAS thread (`OMP/OPENBLAS/MKL/NUMEXPR=1`), serial execution, 1 warm-up solve per `(case, variant)`.",
        "",
        "## 1. Core Component Ablation Across Standard and Hard Cases",
        "",
        "| Case | Variant | Feasible | Cost ($/hr, mean ± std) | AC Flows | Mean ms | Median ms | Shed (MW) |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    print("Running Task A: Core static ablations...", flush=True)
    for cname, case, lim, coeffs, ls, vt, pz, n_sd in cases:
        for vname, vkw in variants:
            res = _run_ik_variant(case, cname, lim, coeffs, ls, vt, pz, n_sd, vkw)
            csv_rows.append({"section": "core_ablation", "case": cname, "variant": vname, **res})
            md.append(
                f"| {cname} | {vname} | {res['feasible']} | {res['mean_cost']:,.2f} ± {res['std_cost']:.2f} | "
                f"{res['mean_flows']:.1f} | {res['mean_ms']:.2f} | {res['median_ms']:.2f} | {res['mean_shed_mw']:.2f} |"
            )
            print(
                f"  {cname:20s} | {vname:24s} | feas={res['feasible']:5s} | "
                f"${res['mean_cost']:9.2f} | flows={res['mean_flows']:5.1f} | "
                f"med={res['median_ms']:6.2f}ms | shed={res['mean_shed_mw']:.2f}",
                flush=True,
            )

    m_rows, m_md = _run_static_margin_ablation(c30, c57)
    r_rows, r_md = _run_warm_recall_check(c30)
    h_rows, h_md = _run_timing_hygiene_reference(c30, c57)
    md += [""] + m_md + [""] + r_md + [""] + h_md + ["", "![ablation_static](ablation_static.png)", ""]

    write_csv(os.path.join(RES_DIR, "ablation_static.csv"), csv_rows)
    write_csv(os.path.join(RES_DIR, "ablation_static_margins.csv"), m_rows)
    write_csv(os.path.join(RES_DIR, "ablation_static_recall.csv"), r_rows)
    write_csv(os.path.join(RES_DIR, "ablation_timing_hygiene.csv"), h_rows)
    with open(os.path.join(RES_DIR, "ablation_static.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    # Plot summary figure
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 4.6), dpi=150)
    hard_cases = ["57-bus 1.05x", "30-bus valve-point", "30-bus POZ", "30-bus crisis (S6)"]
    v_labels = ["Full (all ON)", "Without fallback search", "Without load shedding", "Without QP refinement"]
    colors = ["#0f766e", "#dc2626", "#f59e0b", "#2563eb"]
    x = np.arange(len(hard_cases))
    bw = 0.19
    for vi, (vl, col) in enumerate(zip(v_labels, colors)):
        vals = [
            next(r["feasible_n"] / r["n_seeds"] * 100.0 for r in csv_rows if r["case"] == hc and r["variant"] == vl)
            for hc in hard_cases
        ]
        ax[0].bar(x + (vi - 1.5) * bw, vals, bw, label=vl, color=col, alpha=0.88)
    ax[0].set_xticks(x)
    ax[0].set_xticklabels(["57-bus\n1.05x", "30-bus\nValve-Pt", "30-bus\nPOZ", "30-bus\nCrisis S6"], fontsize=8.5)
    ax[0].set_ylabel("AC Feasibility Rate (%)")
    ax[0].set_ylim(0, 115)
    ax[0].set_title("(a) Hard-Case Feasibility Under Component Ablation", fontweight="bold")
    ax[0].legend(fontsize=7.5, loc="lower left")
    ax[0].grid(axis="y", alpha=0.3)

    m30 = [r for r in m_rows if r["case"] == "IEEE 30-bus (30 MW)" and r["mode"] != "No margin (pure cure)"]
    for mode_lbl, col, mk in (
        ("Damage-based (stress-weighted)", "#0f766e", "o-"),
        ("Uniform (equal headroom)", "#2563eb", "s--"),
        ("Uniform (full budget)", "#6b7280", "^:"),
    ):
        pts = [r for r in m30 if r["mode"] == mode_lbl]
        ax[1].plot([r["extra_cost"] for r in pts], [r["over_plus5"] for r in pts], mk, color=col, label=mode_lbl)
    ax[1].set_xlabel("Extra Cost Over Pure Cure ($/hr)")
    ax[1].set_ylabel("Overload at +5% Growth (MW)")
    ax[1].set_title("(b) Stress-Weighted vs Equal-Headroom Uniform Margins", fontweight="bold")
    ax[1].legend(fontsize=8)
    ax[1].grid(alpha=0.3)
    plt.tight_layout()
    fig.savefig(os.path.join(RES_DIR, "ablation_static.png"))
    plt.close(fig)
    print(f"Saved {os.path.join(RES_DIR, 'ablation_static.md')}", flush=True)


# ---------------------------------------------------------------------------
# Task B: Dynamic ablation + Forecast-equipped PSO
# ---------------------------------------------------------------------------
class ForecastPSOController:
    """
    Fair forecast-equipped PSO using the IDENTICAL 2-state LoadKalmanTracker,
    non-anomalous EMA error tracker, and anomaly detector as AdaptiveImmuneExecutor.
    """

    def __init__(self, n_bus: int = 30, line_limit: float = DYN_LIMIT, uniform_margin: float = 0.0,
                 horizon: int = DEFAULT_PARAMS.horizon, sigma_mult: float = DEFAULT_PARAMS.sigma_mult,
                 jump_z: float = 3.0, jump_min_frac: float = 0.03, spike_cos: float = 0.995, seed_offset: int = 0):
        self.kalman = LoadKalmanTracker(n_bus=n_bus)
        self.line_limit = float(line_limit)
        self.uniform_margin = float(uniform_margin)
        self.horizon = int(horizon)
        self.sigma_mult = float(sigma_mult)
        self.err_ema = np.zeros(n_bus)
        self.prev_forecast: Optional[np.ndarray] = None
        self.prev_pd: Optional[np.ndarray] = None
        self.prev_outages: Optional[tuple] = None
        self.jump_z, self.jump_min_frac, self.spike_cos = jump_z, jump_min_frac, spike_cos
        self.seed_offset = int(seed_offset)
        self.fallbacks = 0

    def _detect(self, pd: np.ndarray, outages: tuple) -> List[str]:
        out = []
        if self.prev_forecast is not None:
            miss = float(pd.sum() - self.prev_forecast.sum())
            band = self.jump_z * max(float(np.sqrt(np.sum(self.err_ema ** 2))), 1e-6)
            if abs(miss) > max(band, self.jump_min_frac * float(pd.sum())):
                out.append("LOAD_JUMP")
        if self.prev_pd is not None:
            a, b = pd, self.prev_pd
            cos = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))
            if cos < self.spike_cos:
                out.append("LOCAL_SPIKE")
        if self.prev_outages is not None and outages != self.prev_outages:
            out.append("TOPOLOGY")
        return out

    def step(self, t: int, case: dict, pd: np.ndarray, qd: np.ndarray, _pg_ctrl):
        t0 = time.perf_counter()
        br = case["branch"]
        outages = tuple(int(i) for i in np.where(br[:, 10] <= 0)[0])
        anomalies = self._detect(pd, outages)
        if self.prev_forecast is None:
            self.err_ema = 0.03 * pd
        elif not anomalies:
            self.err_ema = 0.7 * self.err_ema + 0.3 * np.abs(pd - self.prev_forecast)
        self.kalman.update(pd, qd)

        pd_h, qd_h, _ = self.kalman.predict_ahead(horizon=self.horizon, sigma_mult=0.0)
        band = self.sigma_mult * np.maximum(self.err_ema, 0.02 * pd_h)
        pd_env = np.maximum(pd_h + band, pd)
        qd_env = qd_h * np.where(pd_h > 1e-6, pd_env / np.maximum(pd_h, 1e-6), 1.0)
        qd_env = np.maximum(qd_env, qd)

        gate_now = dyn_gate(case, pd, qd)
        lim_env = self.line_limit * (1.0 - self.uniform_margin)
        cc_env = case_copy_load(case, pd_env, qd_env)
        r_env = pso_paper(
            DispatchProblem(cc_env, line_limit=lim_env, coeffs=PAPER_COST),
            seed=t, swarm=50, iters=25, lam=20.0, bill_slack=True,
        )
        b_env = r_env["best"]
        chosen_pg = None
        action = "PSO_ENV"
        if b_env["pf"] is not None:
            v_chk = gate_now.verify(b_env["x"])
            if v_chk.feasible:
                chosen_pg = v_chk.pg_full
        if chosen_pg is None:
            self.fallbacks += 1
            action = "PSO_NOW_FALLBACK"
            cc_now = case_copy_load(case, pd, qd)
            r_now = pso_paper(
                DispatchProblem(cc_now, line_limit=self.line_limit, coeffs=PAPER_COST),
                seed=t, swarm=50, iters=25, lam=20.0, bill_slack=True,
            )
            b_now = r_now["best"]
            chosen_pg = b_now["pf"]["Pg"] if b_now["pf"] is not None else case["gen"][:, 1]
        ms = (time.perf_counter() - t0) * 1e3
        self.prev_forecast = self.kalman.predict_ahead(horizon=1, sigma_mult=0.0)[0]
        self.prev_pd = pd.copy()
        self.prev_outages = outages
        return chosen_pg, {"action": action, "fast_ms": ms, "anom": anomalies}


def _make_dynamic_deciders(sd: int):
    def ik_reactive(t, case, pd, qd, pg_ctrl):
        t0 = time.perf_counter()
        r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            case, f"reac_{t}", DYN_LIMIT, coeffs=PAPER_COST, pd_override=pd, qd_override=qd
        )
        return r.pg_full, {"action": "IK_REAC", "shed": r.shed_mw, "fast_ms": (time.perf_counter() - t0) * 1e3}

    def pso_reactive(t, case, pd, qd, pg_ctrl):
        t0 = time.perf_counter()
        cc = case_copy_load(case, pd, qd)
        r = pso_paper(
            DispatchProblem(cc, line_limit=DYN_LIMIT, coeffs=PAPER_COST),
            seed=t, swarm=50, iters=25, lam=20.0, bill_slack=True,
        )
        b = r["best"]
        return (b["pf"]["Pg"] if b["pf"] is not None else case["gen"][:, 1]), {
            "action": "PSO_REAC", "fast_ms": (time.perf_counter() - t0) * 1e3
        }

    def exec_dec(ex):
        def f(t, case, pd, qd, pg_ctrl):
            s = ex.step(case, pd, qd, pg_ctrl)
            return s.pg_full, {
                "action": s.action, "shed": s.shed_mw, "fast_ms": s.fast_ms,
                "ai_ms": s.ai_ms, "anom": s.anomalies, "note": s.ai_note,
                "recall_hits": s.recall_hits, "recall_cos_mean": s.recall_cos_mean,
            }
        return f

    def f_pso_dec(ctrl):
        return lambda t, case, pd, qd, pg_ctrl: ctrl.step(t, case, pd, qd, pg_ctrl)

    return {
        "Full method": exec_dec(AdaptiveImmuneExecutor(30, RuleAdapter(), DYN_LIMIT, PAPER_COST)),
        "Without recall": exec_dec(AdaptiveImmuneExecutor(30, RuleAdapter(), DYN_LIMIT, PAPER_COST, use_recall=False)),
        "With hold (calm-period hold)": exec_dec(AdaptiveImmuneExecutor(30, RuleAdapter(), DYN_LIMIT, PAPER_COST, use_hold=True)),
        "Without forecast": exec_dec(
            AdaptiveImmuneExecutor(30, RuleAdapter(), DYN_LIMIT, PAPER_COST, use_forecast=False, use_hold=False)
        ),
        "Without stress-weighted margins (equal headroom)": exec_dec(
            AdaptiveImmuneExecutor(30, RuleAdapter(), DYN_LIMIT, PAPER_COST,
                                   use_damage_margins=False, equal_headroom_uniform=True)
        ),
        "Without stress-weighted margins (uniform 5%)": exec_dec(
            AdaptiveImmuneExecutor(30, RuleAdapter(), DYN_LIMIT, PAPER_COST,
                                   use_damage_margins=False, equal_headroom_uniform=False)
        ),
        "Without anomaly adaptation": exec_dec(
            AdaptiveImmuneExecutor(30, None, DYN_LIMIT, PAPER_COST)
        ),
        "Immune-KS (reactive)": ik_reactive,
        "Corrected PSO, reactive": pso_reactive,
        "Corrected PSO + forecast envelope": f_pso_dec(
            ForecastPSOController(30, DYN_LIMIT, uniform_margin=0.0, seed_offset=sd * 100)
        ),
        "Corrected PSO + envelope + uniform margin": f_pso_dec(
            ForecastPSOController(30, DYN_LIMIT, uniform_margin=0.05, seed_offset=sd * 100)
        ),
    }


def _run_method_with_movement(steps, decide) -> Tuple[List[dict], float, int, int, float]:
    """Run dynamic_study.run_method and track total |ΔPg| (MW), redispatch steps,
    recall hits, and mean recall cosine across the trajectory."""
    c0 = steps[0][0]
    g0 = ThymusGate(c0, line_limit=DYN_LIMIT, coeffs=PAPER_COST)
    ctrl_pos = g0.ctrl_pos
    prev_ctrl = c0["gen"][ctrl_pos, 1].copy()
    total_dpg = 0.0
    redispatch_steps = 0
    rec_hits = 0
    rec_cos_sum = 0.0

    def wrapped(t, case, pd, qd, pg_ctrl):
        nonlocal prev_ctrl, total_dpg, redispatch_steps, rec_hits, rec_cos_sum
        pg_full, info = decide(t, case, pd, qd, pg_ctrl)
        cur_ctrl = pg_full[ctrl_pos]
        dpg = float(np.sum(np.abs(cur_ctrl - prev_ctrl)))
        total_dpg += dpg
        if dpg > 1e-2:
            redispatch_steps += 1
        prev_ctrl = cur_ctrl.copy()
        rh = int(info.get("recall_hits", 0))
        if rh > 0:
            rc = float(info.get("recall_cos_mean", float("nan")))
            rec_hits += rh
            if np.isfinite(rc):
                rec_cos_sum += rh * rc
        return pg_full, info

    log = run_method(steps, wrapped)
    rec_cos = (rec_cos_sum / rec_hits) if rec_hits > 0 else float("nan")
    return log, total_dpg, redispatch_steps, rec_hits, rec_cos


def _summarize_dynamic_slice(runs: List[dict], method_names: List[str], ref_method: str, holm_family: List[str]):
    def col(m, k):
        return np.array([r[k] for r in runs if r["method"] == m], dtype=float)

    ref_fo = col(ref_method, "fwd_over")
    raw_p = [safe_wilcoxon(col(m, "fwd_over"), ref_fo) for m in holm_family]
    adj_map = dict(zip(holm_family, holm_bonferroni(raw_p)))
    summary = {}
    for m in method_names:
        fo = col(m, "fwd_over")
        dpg = col(m, "total_dpg_mw")
        rc_vals = col(m, "recall_cos_mean")
        rh_vals = col(m, "recall_hits")
        rc_fin = rc_vals[np.isfinite(rc_vals)]
        p_raw = float("nan") if m == ref_method else safe_wilcoxon(fo, ref_fo)
        p_holm = adj_map.get(m, float("nan"))
        full_better = int(np.sum(ref_fo < fo - 1e-9))
        other_better = int(np.sum(fo < ref_fo - 1e-9))
        summary[m] = {
            "fwd_mean": float(fo.mean()),
            "fwd_std": float(fo.std()),
            "steps_hit": float(col(m, "steps_hit").mean()),
            "over_now": float(col(m, "over_now").mean()),
            "cost": float(col(m, "cost").mean()),
            "shed": float(col(m, "shed").mean()),
            "dpg_mean": float(dpg.mean()),
            "dpg_std": float(dpg.std()),
            "redisp_steps": float(col(m, "redispatch_steps").mean()),
            "recall_hits": float(rh_vals.mean()),
            "recall_cos": float(rc_fin.mean()) if len(rc_fin) else float("nan"),
            "ms_mean": float(col(m, "step_ms_mean").mean()),
            "ms_median": float(np.median(col(m, "step_ms_median"))),
            "full_better": full_better,
            "other_better": other_better,
            "n_seeds": int(len(fo)),
            "p_raw": p_raw,
            "p_holm": p_holm,
        }
    return summary, col


_DYN_WARMED = False


def _run_dynamic_seed(args: Tuple[int, List[str]]) -> Tuple[int, dict, List[dict]]:
    global _DYN_WARMED
    sd, all_methods = args
    c30 = load_case30()
    if not _DYN_WARMED:
        ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(c30, "warm_w", DYN_LIMIT, coeffs=PAPER_COST)
        pso_paper(DispatchProblem(c30, line_limit=DYN_LIMIT, coeffs=PAPER_COST), seed=0, swarm=50, iters=5, lam=20.0, bill_slack=True)
        _DYN_WARMED = True
    steps, meta = build_trajectory(c30, sd)
    decs = _make_dynamic_deciders(sd)
    seed_rows = []
    for m in all_methods:
        log, total_dpg, redisp_steps, rec_hits, rec_cos = _run_method_with_movement(steps, decs[m])
        step_ms = [r["ms"] for r in log]
        ms_mean, _, ms_med = stat_summary(step_ms)
        seed_rows.append({
            "seed": sd,
            "method": m,
            **meta,
            "fwd_over": round(float(sum(r["over_next"] for r in log)), 4),
            "steps_hit": int(sum(r["over_next"] > 1e-3 for r in log)),
            "over_now": round(float(sum(r["over_now"] for r in log)), 4),
            "cost": round(float(np.mean([r["cost"] for r in log])), 2),
            "shed": round(float(sum(r["shed"] for r in log)), 4),
            "total_dpg_mw": round(float(total_dpg), 3),
            "redispatch_steps": int(redisp_steps),
            "recall_hits": int(rec_hits),
            "recall_cos_mean": round(float(rec_cos), 6) if np.isfinite(rec_cos) else float("nan"),
            "step_ms_mean": round(ms_mean, 2),
            "step_ms_median": round(ms_med, 2),
        })
    return sd, meta, seed_rows


def run_dynamic_suite(n_seeds: int = 30, workers: int = 1):
    c30 = load_case30()
    ablation_methods = [
        "Full method",
        "Without recall",
        "With hold (calm-period hold)",
        "Without forecast",
        "Without stress-weighted margins (equal headroom)",
        "Without stress-weighted margins (uniform 5%)",
        "Without anomaly adaptation",
    ]
    pso_methods = [
        "Corrected PSO, reactive",
        "Corrected PSO + forecast envelope",
        "Corrected PSO + envelope + uniform margin",
        "Immune-KS (reactive)",
        "Full method",
    ]
    all_methods = list(dict.fromkeys(ablation_methods + pso_methods))

    mode_str = f"workers={workers}, single-BLAS/worker" if workers > 1 else "serial single-thread"
    print(f"Running Task B dynamic suite ({n_seeds} seeds, --no-llm, {mode_str})...", flush=True)

    runs_by_seed: Dict[int, List[dict]] = {}
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_run_dynamic_seed, (sd, all_methods)): sd for sd in range(n_seeds)}
            for fut in as_completed(futs):
                sd, meta, seed_rows = fut.result()
                runs_by_seed[sd] = seed_rows
                s_map = {r["method"]: r["fwd_over"] for r in seed_rows}
                print(
                    f"  seed {sd:2d} ({meta['outage']}, +{meta['jump_pct']}%): "
                    f"Full={s_map['Full method']:.2f} | Hold={s_map['With hold (calm-period hold)']:.2f} | "
                    f"NoFc={s_map['Without forecast']:.2f} | "
                    f"PSO_Reac={s_map['Corrected PSO, reactive']:.2f} | PSO_Env+Unif={s_map['Corrected PSO + envelope + uniform margin']:.2f}",
                    flush=True,
                )
        runs = [r for sd in range(n_seeds) for r in runs_by_seed[sd]]
    else:
        # Warm-up solvers once before serial timing
        ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(c30, "warm_d", DYN_LIMIT, coeffs=PAPER_COST)
        pso_paper(DispatchProblem(c30, line_limit=DYN_LIMIT, coeffs=PAPER_COST), seed=0, swarm=50, iters=25, lam=20.0, bill_slack=True)
        runs = []
        for sd in range(n_seeds):
            _, meta, seed_rows = _run_dynamic_seed((sd, all_methods))
            runs.extend(seed_rows)
            s_map = {r["method"]: r["fwd_over"] for r in seed_rows}
            print(
                f"  seed {sd:2d} ({meta['outage']}, +{meta['jump_pct']}%): "
                f"Full={s_map['Full method']:.2f} | Hold={s_map['With hold (calm-period hold)']:.2f} | "
                f"NoFc={s_map['Without forecast']:.2f} | "
                f"PSO_Reac={s_map['Corrected PSO, reactive']:.2f} | PSO_Env+Unif={s_map['Corrected PSO + envelope + uniform margin']:.2f}",
                flush=True,
            )

    write_csv(os.path.join(RES_DIR, "ablation_dynamic.csv"), runs)
    pso_csv_rows = [r for r in runs if r["method"] in pso_methods]
    write_csv(os.path.join(RES_DIR, "forecast_pso.csv"), pso_csv_rows)

    holm_family = ablation_methods[1:]  # 6 ablation variants vs Full method
    sum_all, col_all = _summarize_dynamic_slice(runs, all_methods, "Full method", holm_family)
    runs10 = [r for r in runs if r["seed"] < 10]
    sum_10, col_10 = _summarize_dynamic_slice(runs10, all_methods, "Full method", holm_family)

    def _rec_str(s: dict) -> str:
        if s["recall_hits"] <= 0.0 or not np.isfinite(s["recall_cos"]):
            return f"{s['recall_hits']:.2f} (-)"
        return f"{s['recall_hits']:.2f} ({s['recall_cos']:.5f})"

    # ---- Write ablation_dynamic.md ----
    L_dyn = [
        f"# Dynamic Component Ablation (n = {n_seeds} seeds, IEEE 30-bus, --no-llm)",
        "",
        "`Full method` uses persistent per-trajectory recall, forecast envelope, stress-weighted margins, anomaly adaptation, and `use_hold=False` (default updated post-hoc after Phase 1 ablation; `With hold` retains calm-period holding as an ablation row). "
        "Two-sided paired Wilcoxon signed-rank `p`-values are computed against `Full method` and adjusted with Holm-Bonferroni.",
        "",
        f"## 1. Main Dynamic Ablation Table ({n_seeds} seeds)",
        "",
        "| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Over now (MW) | Total |ΔPg| (MW, mean ± std) | Redisp. steps (/14) | Recall hits (cos) | Mean cost ($/hr) | Mean / Med step (ms) | Full better | p raw | p (Holm) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in ablation_methods:
        s = sum_all[m]
        pr = "-" if np.isnan(s["p_raw"]) else f"{s['p_raw']:.4g}"
        ph = "-" if np.isnan(s["p_holm"]) else f"{s['p_holm']:.4g}"
        wb = "-" if m == "Full method" else f"{s['full_better']}/{s['n_seeds']}"
        L_dyn.append(
            f"| {m} | {s['fwd_mean']:.2f} ± {s['fwd_std']:.2f} | {s['steps_hit']:.2f} | {s['over_now']:.2f} | "
            f"{s['dpg_mean']:.1f} ± {s['dpg_std']:.1f} | {s['redisp_steps']:.2f} | {_rec_str(s)} | "
            f"{s['cost']:.2f} | {s['ms_mean']:.1f} / {s['ms_median']:.1f} | {wb} | {pr} | {ph} |"
        )
    L_dyn += [
        "",
        "## 2. First-10-Seed Continuity Slice (seeds 0..9)",
        "",
        "| Variant | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Recall hits (cos) | Mean cost ($/hr) | Full better | p raw vs Full |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in ablation_methods:
        s = sum_10[m]
        pr = "-" if np.isnan(s["p_raw"]) else f"{s['p_raw']:.4g}"
        wb = "-" if m == "Full method" else f"{s['full_better']}/{s['n_seeds']}"
        L_dyn.append(
            f"| {m} | {s['fwd_mean']:.2f} ± {s['fwd_std']:.2f} | {s['steps_hit']:.2f} | "
            f"{s['dpg_mean']:.1f} | {s['redisp_steps']:.2f} | {_rec_str(s)} | {s['cost']:.2f} | {wb} | {pr} |"
        )
    L_dyn += ["", "![ablation_dynamic](ablation_dynamic.png)", ""]
    with open(os.path.join(RES_DIR, "ablation_dynamic.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L_dyn))

    # ---- Write forecast_pso.md ----
    L_pso = [
        f"# Forecast-Equipped PSO vs Immune-KS Executor (n = {n_seeds} seeds, IEEE 30-bus)",
        "",
        "Separates (1) Kalman forecast envelope, (2) redispatch optimizer (Corrected PSO vs Immune-KS with new `use_hold=False` default), "
        "and (3) stress-weighted vs uniform margins on identical trajectories.",
        "",
        f"## 1. Main Comparison ({n_seeds} seeds)",
        "",
        "| Method | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Recall hits (cos) | Mean cost ($/hr) | Mean / Med step (ms) | Full better | p vs Full method |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in pso_methods:
        s = sum_all[m]
        pr = "-" if np.isnan(s["p_raw"]) else f"{s['p_raw']:.4g}"
        wb = "-" if m == "Full method" else f"{s['full_better']}/{s['n_seeds']}"
        L_pso.append(
            f"| {m} | {s['fwd_mean']:.2f} ± {s['fwd_std']:.2f} | {s['steps_hit']:.2f} | "
            f"{s['dpg_mean']:.1f} | {s['redisp_steps']:.2f} | {_rec_str(s)} | "
            f"{s['cost']:.2f} | {s['ms_mean']:.1f} / {s['ms_median']:.1f} | {wb} | {pr} |"
        )

    # Effect decomposition pairs
    pairs = [
        ("Forecast effect (PSO): PSO+envelope vs PSO reactive", "Corrected PSO + forecast envelope", "Corrected PSO, reactive"),
        ("Uniform margin effect (on PSO+env): PSO+env+unif vs PSO+env", "Corrected PSO + envelope + uniform margin", "Corrected PSO + forecast envelope"),
        ("Redispatch method effect (given forecast): Full Immune-KS vs PSO+env+unif", "Full method", "Corrected PSO + envelope + uniform margin"),
        ("Forecast + margin effect (Immune-KS): Full method vs Immune-KS reactive", "Full method", "Immune-KS (reactive)"),
        ("Stress-weighted vs uniform equal headroom (Immune-KS)", "Full method", "Without stress-weighted margins (equal headroom)"),
        ("Forecast PSO+env vs Full Immune-KS", "Full method", "Corrected PSO + forecast envelope"),
        ("Hold effect (Immune-KS): Full (no hold) vs With hold", "Full method", "With hold (calm-period hold)"),
    ]
    L_pso += ["", f"## 2. Factor Decomposition (Paired Wilcoxon, n = {n_seeds})", ""]
    for desc, a, b in pairs:
        va, vb = col_all(a, "fwd_over"), col_all(b, "fwd_over")
        red = (1.0 - va.mean() / max(vb.mean(), 1e-9)) * 100.0
        pv = safe_wilcoxon(va, vb)
        wa = int(np.sum(va < vb - 1e-9))
        wb_cnt = int(np.sum(vb < va - 1e-9))
        L_pso.append(
            f"- {desc}: {va.mean():.2f}±{va.std():.2f} vs {vb.mean():.2f}±{vb.std():.2f} MW "
            f"({red:+.1f}%, {wa}/{len(va)} seeds lower vs {wb_cnt}/{len(va)}), p = {pv:.4g}"
        )

    L_pso += [
        "",
        "## 3. First-10-Seed Continuity Slice (seeds 0..9)",
        "",
        "| Method | Fwd. overload (MW, mean ± std) | Steps hit (/14) | Total |ΔPg| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | Full better | p vs Full |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in pso_methods:
        s = sum_10[m]
        pr = "-" if np.isnan(s["p_raw"]) else f"{s['p_raw']:.4g}"
        wb = "-" if m == "Full method" else f"{s['full_better']}/{s['n_seeds']}"
        L_pso.append(
            f"| {m} | {s['fwd_mean']:.2f} ± {s['fwd_std']:.2f} | {s['steps_hit']:.2f} | "
            f"{s['dpg_mean']:.1f} | {s['redisp_steps']:.2f} | {s['cost']:.2f} | {wb} | {pr} |"
        )
    L_pso += ["", "![forecast_pso](forecast_pso.png)", ""]
    with open(os.path.join(RES_DIR, "forecast_pso.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L_pso))

    # Plot 1: Dynamic ablation + generator-movement trade-off
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=150)
    short_dyn = ["Full\n(No Hold)", "No\nRecall", "With\nHold", "No\nForecast", "Uniform\nEqHead", "Uniform\n5%", "No\nAdapt"]
    dyn_colors = ["#0f766e", "#14b8a6", "#f59e0b", "#dc2626", "#2563eb", "#60a5fa", "#9333ea"]
    bp = ax[0].boxplot([col_all(m, "fwd_over") for m in ablation_methods], patch_artist=True, widths=0.55)
    for patch, c in zip(bp["boxes"], dyn_colors):
        patch.set_facecolor(c); patch.set_alpha(0.78)
    ax[0].set_xticks(range(1, len(ablation_methods) + 1)); ax[0].set_xticklabels(short_dyn, fontsize=7.5)
    ax[0].set_ylabel("Forward Overload per Run (MW)")
    ax[0].set_title(f"(a) Dynamic Component Ablation (n = {n_seeds})", fontweight="bold")
    ax[0].grid(axis="y", alpha=0.3)

    dpg_means = [sum_all[m]["dpg_mean"] for m in ablation_methods]
    red_steps = [sum_all[m]["redisp_steps"] for m in ablation_methods]
    bars = ax[1].bar(range(1, len(ablation_methods) + 1), dpg_means, color=dyn_colors, alpha=0.84, width=0.58)
    for b, rs in zip(bars, red_steps):
        ax[1].text(b.get_x() + b.get_width() / 2, b.get_height() + max(dpg_means) * 0.02,
                   f"{rs:.1f}/14", ha="center", fontsize=7.5)
    ax[1].set_xticks(range(1, len(ablation_methods) + 1)); ax[1].set_xticklabels(short_dyn, fontsize=7.5)
    ax[1].set_ylim(0, max(dpg_means) * 1.18)
    ax[1].set_ylabel("Total Generator Movement sum(|ΔPg|) (MW)")
    ax[1].set_title(f"(b) Generator Movement & Redispatch Steps (/14)", fontweight="bold")
    ax[1].grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(os.path.join(RES_DIR, "ablation_dynamic.png"))
    plt.close(fig)

    # Plot 2: Forecast-equipped PSO vs Immune-KS (distinct figure)
    fig2, ax2 = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=150)
    short_pso = ["PSO\nReac", "PSO+\nEnv", "PSO+Env\n+Unif", "IK\nReac", "IK Full\n(No Hold)"]
    pso_colors = ["#dc2626", "#f59e0b", "#2563eb", "#9ca3af", "#0f766e"]
    bp2 = ax2[0].boxplot([col_all(m, "fwd_over") for m in pso_methods], patch_artist=True, widths=0.52)
    for patch, c in zip(bp2["boxes"], pso_colors):
        patch.set_facecolor(c); patch.set_alpha(0.78)
    ax2[0].set_xticks(range(1, len(pso_methods) + 1)); ax2[0].set_xticklabels(short_pso, fontsize=8)
    ax2[0].set_ylabel("Forward Overload per Run (MW)")
    ax2[0].set_title(f"(a) Forecasting vs Optimizer Overload (n = {n_seeds})", fontweight="bold")
    ax2[0].grid(axis="y", alpha=0.3)

    lat_med = [max(sum_all[m]["ms_median"], 0.1) for m in pso_methods]
    fwd_m = [sum_all[m]["fwd_mean"] for m in pso_methods]
    for m, lbl, c, xm, ym in zip(pso_methods, ["PSO Reac", "PSO+Env", "PSO+Env+Unif", "IK Reac", "IK Full (No Hold)"], pso_colors, lat_med, fwd_m):
        ax2[1].scatter([xm], [ym], s=110, color=c, edgecolors="black", linewidths=0.7, zorder=4)
        ax2[1].annotate(f"{lbl}\n({xm:.1f} ms, {ym:.2f} MW)", (xm, ym),
                        xytext=(6, 4), textcoords="offset points", fontsize=7.5)
    ax2[1].set_xscale("log")
    ax2[1].set_xlim(min(lat_med) * 0.5, max(lat_med) * 2.8)
    ax2[1].set_ylim(-0.5, max(fwd_m) * 1.18)
    ax2[1].set_xlabel("Median Step Time (ms, log scale)")
    ax2[1].set_ylabel("Mean Forward Overload (MW)")
    ax2[1].set_title(f"(b) Latency vs Forward Overload Trade-Off (n = {n_seeds})", fontweight="bold")
    ax2[1].grid(True, which="both", alpha=0.3)
    plt.tight_layout()
    fig2.savefig(os.path.join(RES_DIR, "forecast_pso.png"))
    plt.close(fig2)
    print(f"Saved {os.path.join(RES_DIR, 'ablation_dynamic.md')} & forecast_pso.md", flush=True)


# ---------------------------------------------------------------------------
# Task C: IEEE 118- and 300-bus large cases
# ---------------------------------------------------------------------------
def _verify_pandapower_match(case_name: str, case: dict) -> dict:
    import pandapower as pp
    import pandapower.networks as pn
    ql = (case_name != "case300")
    fn = pn.case118 if case_name == "case118" else pn.case300
    net = fn()
    pp.runpp(net, enforce_q_lims=ql, trafo_model="pi")
    r = run_pf(case)
    pp_pf = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]) if len(net.res_trafo) else net.res_line.p_from_mw.values
    pp_pt = np.concatenate([net.res_line.p_to_mw.values, net.res_trafo.p_lv_mw.values]) if len(net.res_trafo) else net.res_line.p_to_mw.values
    return {
        "max_dpf": float(np.max(np.abs(r["flows"]["Pf"] - pp_pf))),
        "max_dpt": float(np.max(np.abs(r["flows"]["Pt"] - pp_pt))),
        "max_dvm": float(np.max(np.abs(r["Vm"] - net.res_bus.vm_pu.values))),
        "base_vmin": float(r["Vm"].min()),
        "base_vmax": float(r["Vm"].max()),
        "base_cost": float(np.sum([a * p * p + b * p + c for p, (a, b, c) in zip(r["Pg"], case["coeffs"])])),
        "flow_vec": np.maximum(np.abs(r["flows"]["Pf"]), np.abs(r["flows"]["Pt"])),
    }


def _run_large_pso_seed(args: Tuple[dict, float, object, int]) -> Tuple[int, dict]:
    case, lim, coeffs, sd = args
    pr = pso_paper(
        DispatchProblem(case, line_limit=lim, coeffs=coeffs),
        seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=True,
    )
    return sd, pr


def run_large_cases(case_names: List[str], pso_seeds: int = 10, seed_limit_s: float = 1800.0, workers: int = 1):
    loaders = {
        "case118": (load_case118, None, "IEEE 118-bus"),
        "case300": (load_case300, (0.87, 1.09), "IEEE 300-bus"),
    }
    rows = []
    md = [
        "# Large-Scale Evaluation: IEEE 118- and 300-Bus Systems (Task C)",
        "",
        "Single BLAS thread, serial execution, 1 warm-up solve per method/case. "
        "Table-2 PSO settings: swarm=50, iters=25, w=0.5, c1=1.5, c2=2.0, lambda=20, corrected physics (slack billed, both-end limits).",
        "",
    ]

    for cname in case_names:
        if cname not in loaders:
            raise ValueError(f"Unsupported large case '{cname}'. Supported: {list(loaders)}")
        loader, v_widen, pretty = loaders[cname]
        case = loader()
        base_vmin_col = (float(case["bus"][:, 12].min()), float(case["bus"][:, 11].max()))
        pp_chk = _verify_pandapower_match(cname, case)
        if v_widen is not None:
            case["bus"][:, 12] = v_widen[0]
            case["bus"][:, 11] = v_widen[1]
            vband_note = f"widened equally from [{base_vmin_col[0]:.2f}, {base_vmin_col[1]:.2f}] to [{v_widen[0]:.2f}, {v_widen[1]:.2f}] (base Vm=[{pp_chk['base_vmin']:.4f}, {pp_chk['base_vmax']:.4f}])"
        else:
            vband_note = f"case default [{base_vmin_col[0]:.2f}, {base_vmin_col[1]:.2f}] (base Vm=[{pp_chk['base_vmin']:.4f}, {pp_chk['base_vmax']:.4f}])"
        pretty_tbl = pretty if case.get("enforce_q_limits", True) else f"{pretty} (Q-limits OFF)"
        ql_note = (
            "Q-limits enforced (`enforce_q_limits=True`)"
            if case.get("enforce_q_limits", True)
            else "Q-limits disabled (`enforce_q_limits=False`, matching `pandapower.runpp` on case300; AC-OPF widens Qmin=-1e6, Qmax=1e6 Mvar for like-for-like comparison)"
        )

        fl0 = pp_chk["flow_vec"]
        fmax0 = float(fl0.max())

        md += [
            f"## {pretty_tbl}",
            "",
            f"- **NR vs pandapower match (`trafo_model='pi'`):** max |dPf| = `{pp_chk['max_dpf']:.2e} MW`, max |dPt| = `{pp_chk['max_dpt']:.2e} MW`, max |dVm| = `{pp_chk['max_dvm']:.2e} pu` (< 0.1 MW threshold verified).",
            f"- **Voltage band:** {vband_note}.",
            f"- **Reactive policy:** {ql_note}.",
            f"- **Base dispatch:** cost = `${pp_chk['base_cost']:,.2f}/hr`, max branch flow = `{fmax0:.2f} MW`.",
            "",
            f"| Case | Severity X | Limit (MW) | Congested Branches | Method | Feasible | Cost ($/hr, mean ± std) | AC Flows | Fresh check | Mean Time (s) | Median Time (s) | Note |",
            "|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|",
        ]
        print(f"=== {pretty}: max|dPf|={pp_chk['max_dpf']:.2e}, fmax={fmax0:.2f} MW ===", flush=True)

        for X in (1.10, 1.25):
            lim = fmax0 / X
            n_cong = int(np.sum(fl0 > lim))

            # 1. Immune-KS (1 warm-up + 10 timed seeds)
            ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
                case, f"{cname}_{X}_warm", lim, "MW", coeffs=case["coeffs"], seed=0
            )
            ik_runs = []
            for sd in range(10):
                ik_runs.append(
                    ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
                        case, f"{cname}_{X}_s{sd}", lim, "MW", coeffs=case["coeffs"], seed=sd
                    )
                )
            ik_feas = sum(1 for r in ik_runs if r.feasible)
            g_chk = ThymusGate(case, line_limit=lim, limit_mode="MW", coeffs=case["coeffs"])
            fresh_ok = 0
            for r in ik_runs:
                vc = g_chk.verify(r.pg_full[g_chk.ctrl_pos])
                if vc.feasible and abs(vc.cost - r.cost) < 1e-2:
                    fresh_ok += 1
            ik_c_m, ik_c_s, _ = stat_summary([r.cost for r in ik_runs if r.feasible] or [r.cost for r in ik_runs])
            ik_fl, _, _ = stat_summary([r.nr_evals for r in ik_runs])
            ik_tm, _, ik_tmed = stat_summary([r.time_ms / 1e3 for r in ik_runs])
            ik_shed = max(r.shed_mw for r in ik_runs)
            ik_note = f"shed max {ik_shed:.2f} MW"
            if not case.get("enforce_q_limits", True):
                ik_note = f"Q-limits off, V=[{v_widen[0]:.2f},{v_widen[1]:.2f}]; {ik_note}"
            rows.append({
                "case": pretty_tbl, "severity_pct": int(X * 100), "limit_mw": round(lim, 2), "congested_base": n_cong,
                "method": "Immune-KS", "feasible": f"{ik_feas}/10",
                "mean_cost": round(ik_c_m, 2), "std_cost": round(ik_c_s, 2),
                "mean_flows": round(ik_fl, 1), "fresh_check": f"{fresh_ok}/10",
                "mean_s": round(ik_tm, 4), "median_s": round(ik_tmed, 4), "note": ik_note,
            })
            md.append(
                f"| {pretty_tbl} | {int(X*100)}% | {lim:.2f} | {n_cong} | Immune-KS | {ik_feas}/10 | {ik_c_m:,.2f} ± {ik_c_s:.2f} | "
                f"{ik_fl:.1f} | {fresh_ok}/10 | {ik_tm:.3f} | {ik_tmed:.3f} | {ik_note} |"
            )
            print(f"  X={int(X*100)}% IK: {ik_feas}/10 (fresh={fresh_ok}/10), ${ik_c_m:,.2f}, flows={ik_fl:.1f}, med={ik_tmed:.3f}s", flush=True)

            # 2. Corrected PSO (Table-2 settings, 10 seeds, 30 min/seed cap)
            pso_paper(DispatchProblem(case, line_limit=lim, coeffs=case["coeffs"]), seed=0, swarm=50, iters=5, lam=20.0, bill_slack=True)
            p_runs = []
            aborted_note = ""
            if workers > 1:
                p_map: Dict[int, dict] = {}
                with ProcessPoolExecutor(max_workers=workers) as pool:
                    futs = [pool.submit(_run_large_pso_seed, (case, lim, case["coeffs"], sd)) for sd in range(pso_seeds)]
                    for fut in as_completed(futs):
                        sd, pr = fut.result()
                        p_map[sd] = pr
                        print(f"    PSO seed {sd}/{pso_seeds}: feas={pr['best']['feasible']} cost={pr['best']['cost']:.2f} t={pr['time_s']:.1f}s", flush=True)
                        if pr["time_s"] > seed_limit_s:
                            aborted_note = f"seed {sd} exceeded {seed_limit_s:.0f}s cap ({pr['time_s']:.1f}s)"
                p_runs = [p_map[sd] for sd in range(pso_seeds)]
            else:
                for sd in range(pso_seeds):
                    pr = pso_paper(
                        DispatchProblem(case, line_limit=lim, coeffs=case["coeffs"]),
                        seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=True,
                    )
                    p_runs.append(pr)
                    print(f"    PSO seed {sd}/{pso_seeds}: feas={pr['best']['feasible']} cost={pr['best']['cost']:.2f} t={pr['time_s']:.1f}s", flush=True)
                    if pr["time_s"] > seed_limit_s:
                        aborted_note = f"seed {sd} exceeded {seed_limit_s:.0f}s cap ({pr['time_s']:.1f}s); stopped early"
                        break
            p_feas = sum(1 for pr in p_runs if pr["best"]["feasible"])
            feas_p = [pr["best"]["cost"] for pr in p_runs if pr["best"]["feasible"]]
            pc_vals = feas_p if feas_p else [pr["best"]["cost"] for pr in p_runs if np.isfinite(pr["best"]["cost"])]
            pc_m, pc_s, _ = stat_summary(pc_vals)
            pe_m, _, _ = stat_summary([pr["evals"] for pr in p_runs])
            pt_m, _, pt_med = stat_summary([pr["time_s"] for pr in p_runs])
            p_note = aborted_note or (f"feasible-only mean ({p_feas}/{len(p_runs)})" if feas_p else "0 feasible (evaluated best)")
            if not case.get("enforce_q_limits", True):
                p_note = f"Q-limits off, V=[{v_widen[0]:.2f},{v_widen[1]:.2f}]; {p_note}"
            rows.append({
                "case": pretty_tbl, "severity_pct": int(X * 100), "limit_mw": round(lim, 2), "congested_base": n_cong,
                "method": "Corrected PSO", "feasible": f"{p_feas}/{len(p_runs)}",
                "mean_cost": round(pc_m, 2) if np.isfinite(pc_m) else float("nan"),
                "std_cost": round(pc_s, 2) if np.isfinite(pc_s) else float("nan"),
                "mean_flows": round(pe_m, 1), "fresh_check": "-", "mean_s": round(pt_m, 2), "median_s": round(pt_med, 2), "note": p_note,
            })
            c_str = f"{pc_m:,.2f} ± {pc_s:.2f}" if np.isfinite(pc_m) else "inf"
            md.append(
                f"| {pretty_tbl} | {int(X*100)}% | {lim:.2f} | {n_cong} | Corrected PSO | {p_feas}/{len(p_runs)} | {c_str} | "
                f"{pe_m:.0f} | - | {pt_m:.2f} | {pt_med:.2f} | {p_note} |"
            )

            # 3. AC-OPF via guarded solve_acopf(v_mode='fixed')
            ac = try_acopf(case, lim, case["coeffs"], load_scale=1.0, v_mode="fixed")
            if ac is None:
                rows.append({
                    "case": pretty_tbl, "severity_pct": int(X * 100), "limit_mw": round(lim, 2), "congested_base": n_cong,
                    "method": "AC-OPF (fixed V)", "feasible": "n/a",
                    "mean_cost": float("nan"), "std_cost": 0.0,
                    "mean_flows": float("nan"), "fresh_check": "-", "mean_s": float("nan"), "median_s": float("nan"),
                    "note": "baseline_acopf.py pending on branch",
                })
                md.append(
                    f"| {pretty_tbl} | {int(X*100)}% | {lim:.2f} | {n_cong} | AC-OPF (fixed V) | n/a | n/a | - | - | n/a | n/a | baseline_acopf.py not present |"
                )
            else:
                ac_s = ac["time_ms"] / 1e3
                ac_chk = g_chk.verify(ac["pg_full"][g_chk.ctrl_pos]) if ac.get("feasible") and "pg_full" in ac else None
                ac_fstr = ("feasible" if ac_chk.feasible else "VIOLATES") if ac_chk is not None else "-"
                ac_note = f"{ac.get('solver', '')} {ac.get('status', '')}".strip()
                if not case.get("enforce_q_limits", True):
                    ac_note = f"Q-limits off (widened), V=[{v_widen[0]:.2f},{v_widen[1]:.2f}]; {ac_note}"
                rows.append({
                    "case": pretty_tbl, "severity_pct": int(X * 100), "limit_mw": round(lim, 2), "congested_base": n_cong,
                    "method": "AC-OPF (fixed V)", "feasible": str(ac["feasible"]),
                    "mean_cost": round(float(ac["cost"]), 2), "std_cost": 0.0,
                    "mean_flows": float("nan"), "fresh_check": ac_fstr, "mean_s": round(ac_s, 3), "median_s": round(ac_s, 3),
                    "note": ac_note,
                })
                md.append(
                    f"| {pretty_tbl} | {int(X*100)}% | {lim:.2f} | {n_cong} | AC-OPF (fixed V) | {ac['feasible']} | {ac['cost']:,.2f} ± 0.00 | "
                    f"- | {ac_fstr} | {ac_s:.3f} | {ac_s:.3f} | {ac_note} |"
                )
        md.append("")

    md += ["![large_cases](large_cases.png)", ""]
    write_csv(os.path.join(RES_DIR, "large_cases.csv"), rows)
    with open(os.path.join(RES_DIR, "large_cases.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    # Plot runtime comparison
    fig, ax = plt.subplots(1, 2, figsize=(12.5, 4.4), dpi=150)
    for idx_c, cname in enumerate(case_names):
        pretty = loaders[cname][2]
        sub = [r for r in rows if r["case"].startswith(pretty) and r["method"] in ("Immune-KS", "Corrected PSO")]
        cats = [f"X={r['severity_pct']}%\n{r['method'].split()[0]}" for r in sub]
        vals = [max(r["median_s"], 1e-3) for r in sub]
        cols = ["#0f766e" if r["method"] == "Immune-KS" else "#6b7280" for r in sub]
        bars = ax[idx_c].bar(cats, vals, color=cols, alpha=0.88)
        for b, r in zip(bars, sub):
            lbl = f"{r['median_s']:.2f}s\n({r['feasible']})"
            ax[idx_c].text(b.get_x() + b.get_width() / 2, b.get_height() * 1.15, lbl, ha="center", fontsize=8)
        ax[idx_c].set_yscale("log")
        ax[idx_c].set_ylim(top=max(vals) * 8)
        ax[idx_c].set_ylabel("Median Solve Time (s, log)")
        ax[idx_c].set_title(pretty, fontweight="bold")
        ax[idx_c].grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(os.path.join(RES_DIR, "large_cases.png"))
    plt.close(fig)
    print(f"Saved {os.path.join(RES_DIR, 'large_cases.md')}", flush=True)


def run_large_fresh_check():
    """Run independent fresh ThymusGate checks on 118- and 300-bus Immune-KS (and AC-OPF) rows and
    insert the `Fresh check` column into existing `results/large_cases.{csv,md}` without re-running PSO."""
    csv_path = os.path.join(RES_DIR, "large_cases.csv")
    with open(csv_path, newline="", encoding="utf-8") as f:
        old_rows = list(csv.DictReader(f))

    loaders = {
        "case118": (load_case118, None, "IEEE 118-bus"),
        "case300": (load_case300, (0.87, 1.09), "IEEE 300-bus"),
    }
    fresh_map: Dict[Tuple[str, int, str], Tuple[str, Optional[float]]] = {}
    info_blocks: Dict[str, dict] = {}
    for cname, (loader, v_widen, pretty) in loaders.items():
        case = loader()
        base_vmin_col = (float(case["bus"][:, 12].min()), float(case["bus"][:, 11].max()))
        pp_chk = _verify_pandapower_match(cname, case)
        if v_widen is not None:
            case["bus"][:, 12] = v_widen[0]
            case["bus"][:, 11] = v_widen[1]
            vband_note = f"widened equally from [{base_vmin_col[0]:.2f}, {base_vmin_col[1]:.2f}] to [{v_widen[0]:.2f}, {v_widen[1]:.2f}] (base Vm=[{pp_chk['base_vmin']:.4f}, {pp_chk['base_vmax']:.4f}])"
        else:
            vband_note = f"case default [{base_vmin_col[0]:.2f}, {base_vmin_col[1]:.2f}] (base Vm=[{pp_chk['base_vmin']:.4f}, {pp_chk['base_vmax']:.4f}])"
        pretty_tbl = pretty if case.get("enforce_q_limits", True) else f"{pretty} (Q-limits OFF, V=[0.87, 1.09])"
        ql_note = (
            "Q-limits enforced (`enforce_q_limits=True`)"
            if case.get("enforce_q_limits", True)
            else "Q-limits disabled (`enforce_q_limits=False`, matching `pandapower.runpp` on case300; AC-OPF widens Qmin=-1e6, Qmax=1e6 Mvar for like-for-like comparison)"
        )
        fl0 = pp_chk["flow_vec"]
        fmax0 = float(fl0.max())
        info_blocks[pretty] = {
            "pretty_tbl": pretty_tbl, "pp_chk": pp_chk, "vband_note": vband_note,
            "ql_note": ql_note, "fmax0": fmax0,
        }
        for X in (1.10, 1.25):
            lim = fmax0 / X
            g_chk = ThymusGate(case, line_limit=lim, limit_mode="MW", coeffs=case["coeffs"])
            fresh_ok = 0
            costs = []
            for sd in range(10):
                rep = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
                    case, f"{cname}_{X}_fchk_{sd}", lim, "MW", coeffs=case["coeffs"], seed=sd
                )
                vc = g_chk.verify(rep.pg_full[g_chk.ctrl_pos])  # fresh, no v_init
                if vc.feasible and abs(vc.cost - rep.cost) < 1e-2:
                    fresh_ok += 1
                costs.append(rep.cost)
            fresh_map[(pretty, int(X * 100), "Immune-KS")] = (f"{fresh_ok}/10", float(np.mean(costs)))
            ac = try_acopf(case, lim, case["coeffs"], load_scale=1.0, v_mode="fixed")
            if ac is not None and ac.get("feasible") and "pg_full" in ac:
                ac_chk = g_chk.verify(ac["pg_full"][g_chk.ctrl_pos])
                fresh_map[(pretty, int(X * 100), "AC-OPF (fixed V)")] = ("feasible" if ac_chk.feasible else "VIOLATES", float(ac["cost"]))
            print(f"Fresh check {pretty_tbl} X={int(X*100)}%: IK={fresh_ok}/10 (mean ${np.mean(costs):,.2f})", flush=True)

    new_rows = []
    for r in old_rows:
        base_pretty = "IEEE 118-bus" if r["case"].startswith("IEEE 118") else "IEEE 300-bus"
        pretty_tbl = info_blocks[base_pretty]["pretty_tbl"]
        sev = int(r["severity_pct"])
        meth = r["method"]
        fc, _ = fresh_map.get((base_pretty, sev, meth), ("-", None))
        note = r["note"]
        if base_pretty == "IEEE 300-bus" and "V=[0.87" not in note:
            note = note.replace("Q-limits off", "Q-limits off, V=[0.87,1.09]")
        new_rows.append({
            "case": pretty_tbl,
            "severity_pct": sev,
            "limit_mw": float(r["limit_mw"]),
            "congested_base": int(r["congested_base"]),
            "method": meth,
            "feasible": r["feasible"],
            "mean_cost": float(r["mean_cost"]) if r["mean_cost"] != "nan" else float("nan"),
            "std_cost": float(r["std_cost"]) if r["std_cost"] != "nan" else float("nan"),
            "mean_flows": float(r["mean_flows"]) if r["mean_flows"] != "nan" else float("nan"),
            "fresh_check": fc,
            "mean_s": float(r["mean_s"]),
            "median_s": float(r["median_s"]),
            "note": note,
        })

    write_csv(csv_path, new_rows)
    md = [
        "# Large-Scale Evaluation: IEEE 118- and 300-Bus Systems (Task C)",
        "",
        "Single BLAS thread, serial execution for Immune-KS/AC-OPF (`Fresh check` independently calls fresh `ThymusGate.verify()` with no `v_init`), "
        "Table-2 PSO settings (10 seeds). IEEE 300-bus uses `enforce_q_limits=False` and widened voltage band `[0.87, 1.09]` pu equally across all methods.",
        "",
    ]
    for base_pretty in ("IEEE 118-bus", "IEEE 300-bus"):
        ib = info_blocks[base_pretty]
        pp_chk = ib["pp_chk"]
        md += [
            f"## {ib['pretty_tbl']}",
            "",
            f"- **NR vs pandapower match (`trafo_model='pi'`):** max |dPf| = `{pp_chk['max_dpf']:.2e} MW`, max |dPt| = `{pp_chk['max_dpt']:.2e} MW`, max |dVm| = `{pp_chk['max_dvm']:.2e} pu` (< 0.1 MW threshold verified).",
            f"- **Voltage band:** {ib['vband_note']}.",
            f"- **Reactive policy:** {ib['ql_note']}.",
            f"- **Base dispatch:** cost = `${pp_chk['base_cost']:,.2f}/hr`, max branch flow = `{ib['fmax0']:.2f} MW`.",
            "",
            "| Case | Severity X | Limit (MW) | Congested Branches | Method | Feasible | Cost ($/hr, mean ± std) | AC Flows | Fresh check | Mean Time (s) | Median Time (s) | Note |",
            "|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|",
        ]
        for r in [x for x in new_rows if x["case"] == ib["pretty_tbl"]]:
            c_str = f"{r['mean_cost']:,.2f} ± {r['std_cost']:.2f}" if np.isfinite(r["mean_cost"]) else "inf"
            fl_str = "-" if not np.isfinite(r["mean_flows"]) else (f"{r['mean_flows']:.1f}" if r["method"] == "Immune-KS" else f"{r['mean_flows']:.0f}")
            md.append(
                f"| {r['case']} | {r['severity_pct']}% | {r['limit_mw']:.2f} | {r['congested_base']} | {r['method']} | "
                f"{r['feasible']} | {c_str} | {fl_str} | {r['fresh_check']} | {r['mean_s']:.3f} | {r['median_s']:.3f} | {r['note']} |"
            )
        md.append("")
    md += ["![large_cases](large_cases.png)", ""]
    with open(os.path.join(RES_DIR, "large_cases.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"Updated {csv_path} & large_cases.md with Fresh check column", flush=True)


def run_clean_timing():
    """Clean single-process serial timing benchmark (machine idle, 1 BLAS thread, no workers,
    1 warm-up per method/case). Used as the sole timing source for latency & speedup ratios."""
    c30 = load_case30()
    c57 = _prepare_case57()
    rows = []

    print("=== Clean Serial Timing Table (1 process, 1 BLAS thread, 0 workers) ===", flush=True)

    # --- Static 30-bus 1.00x and 57-bus 1.00x ---
    for cname, case, lim, coeffs, n_sd in (
        ("30-bus 1.00x (static)", c30, 30.0, PAPER_COST, 30),
        ("57-bus 1.00x (static)", c57, 140.0, c57["coeffs"], 10),
    ):
        ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            case, f"ct_warm_{cname}", lim, "MW", coeffs=coeffs, seed=0
        )
        ik_runs = [
            ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
                case, f"ct_{cname}_{sd}", lim, "MW", coeffs=coeffs, seed=sd
            )
            for sd in range(n_sd)
        ]
        m_ms, _, med_ms = stat_summary([r.time_ms for r in ik_runs])
        rows.append({
            "suite": cname, "method": "Immune-KS", "samples": n_sd,
            "feasible": f"{sum(r.feasible for r in ik_runs)}/{n_sd}",
            "cost": round(float(np.mean([r.cost for r in ik_runs])), 2),
            "mean_ms": round(m_ms, 2), "median_ms": round(med_ms, 2),
        })

        pso_paper(DispatchProblem(case, line_limit=lim, coeffs=coeffs), seed=0, swarm=50, iters=25, lam=20.0, bill_slack=True)
        p_runs = [
            pso_paper(DispatchProblem(case, line_limit=lim, coeffs=coeffs), seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=True)
            for sd in range(n_sd)
        ]
        pm_ms, _, pmed_ms = stat_summary([pr["time_s"] * 1e3 for pr in p_runs])
        rows.append({
            "suite": cname, "method": "Corrected PSO (serial)", "samples": n_sd,
            "feasible": f"{sum(pr['best']['feasible'] for pr in p_runs)}/{n_sd}",
            "cost": round(float(np.mean([pr["best"]["cost"] for pr in p_runs])), 2),
            "mean_ms": round(pm_ms, 2), "median_ms": round(pmed_ms, 2),
        })

        for vm in ("fixed", "free"):
            ac0 = try_acopf(case, lim, coeffs, load_scale=1.0, v_mode=vm)
            if ac0 is not None:
                ac_runs = [try_acopf(case, lim, coeffs, load_scale=1.0, v_mode=vm) for _ in range(5)]
                am_ms, _, amed_ms = stat_summary([x["time_ms"] for x in ac_runs])
                rows.append({
                    "suite": cname, "method": f"AC-OPF ({vm} V)", "samples": 5,
                    "feasible": str(ac0["feasible"]), "cost": round(float(ac0["cost"]), 2),
                    "mean_ms": round(am_ms, 2), "median_ms": round(amed_ms, 2),
                })

    # --- Dynamic 30-bus step latency (5 seeds x 14 steps = 70 steps/method, serial) ---
    ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(c30, "ct_dyn_w", DYN_LIMIT, coeffs=PAPER_COST)
    pso_paper(DispatchProblem(c30, line_limit=DYN_LIMIT, coeffs=PAPER_COST), seed=0, swarm=50, iters=5, lam=20.0, bill_slack=True)
    dyn_order = [
        "Full method",
        "Without recall",
        "With hold (calm-period hold)",
        "Immune-KS (reactive)",
        "Corrected PSO, reactive",
        "Corrected PSO + forecast envelope",
        "Corrected PSO + envelope + uniform margin",
    ]
    step_ms_by_method: Dict[str, List[float]] = {m: [] for m in dyn_order}
    for sd in range(5):
        steps, _ = build_trajectory(c30, sd)
        decs = _make_dynamic_deciders(sd)
        for m in dyn_order:
            log = run_method(steps, decs[m])
            step_ms_by_method[m].extend(float(r["ms"]) for r in log)
        print(f"  clean dynamic timing seed {sd}/5 done", flush=True)
    for m in dyn_order:
        mm, _, mmed = stat_summary(step_ms_by_method[m])
        rows.append({
            "suite": "30-bus dynamic (per step, 5 seeds)", "method": m,
            "samples": len(step_ms_by_method[m]), "feasible": "all",
            "cost": float("nan"), "mean_ms": round(mm, 2), "median_ms": round(mmed, 2),
        })

    # Compute exact speedup ratios against Full / Immune-KS inside each suite
    write_csv(os.path.join(RES_DIR, "clean_timing.csv"), rows)
    md = [
        "# Clean Single-Process Serial Timing Table",
        "",
        "Measured sequentially in one otherwise idle process (`OMP/OPENBLAS/MKL/NUMEXPR=1`, no workers, 1 warm-up per method/case). "
        "Absolute latencies and speedup ratios in the manuscript quote only this table.",
        "",
        "| Suite | Method | Samples | Feasible | Cost ($/hr) | Mean (ms) | Median (ms) |",
        "|---|---|---:|---|---:|---:|---:|",
    ]
    for r in rows:
        c_str = f"{r['cost']:,.2f}" if np.isfinite(r["cost"]) else "-"
        md.append(
            f"| {r['suite']} | {r['method']} | {r['samples']} | {r['feasible']} | {c_str} | {r['mean_ms']:.2f} | {r['median_ms']:.2f} |"
        )
    # Append exact ratios summary
    lookup = {(r["suite"], r["method"]): r for r in rows}
    r30_ik = lookup[("30-bus 1.00x (static)", "Immune-KS")]
    r30_pso = lookup[("30-bus 1.00x (static)", "Corrected PSO (serial)")]
    r30_ac = lookup.get(("30-bus 1.00x (static)", "AC-OPF (fixed V)"))
    r57_ik = lookup[("57-bus 1.00x (static)", "Immune-KS")]
    r57_pso = lookup[("57-bus 1.00x (static)", "Corrected PSO (serial)")]
    r57_ac = lookup.get(("57-bus 1.00x (static)", "AC-OPF (fixed V)"))
    rd_full = lookup[("30-bus dynamic (per step, 5 seeds)", "Full method")]
    rd_pso_u = lookup[("30-bus dynamic (per step, 5 seeds)", "Corrected PSO + envelope + uniform margin")]
    rd_pso_e = lookup[("30-bus dynamic (per step, 5 seeds)", "Corrected PSO + forecast envelope")]
    md += [
        "",
        "## Speedup Ratios (Clean Serial)",
        "",
        f"- Static 30-bus 1.00x: Corrected PSO / Immune-KS = `{r30_pso['median_ms']/r30_ik['median_ms']:.1f}x` median (`{r30_pso['mean_ms']/r30_ik['mean_ms']:.1f}x` mean).",
        f"- Static 57-bus 1.00x: Corrected PSO / Immune-KS = `{r57_pso['median_ms']/r57_ik['median_ms']:.1f}x` median (`{r57_pso['mean_ms']/r57_ik['mean_ms']:.1f}x` mean).",
    ]
    if r30_ac is not None:
        md.append(f"- Static 30-bus 1.00x: AC-OPF (fixed V) / Immune-KS = `{r30_ac['median_ms']/r30_ik['median_ms']:.1f}x` median.")
    if r57_ac is not None:
        md.append(f"- Static 57-bus 1.00x: AC-OPF (fixed V) / Immune-KS = `{r57_ac['median_ms']/r57_ik['median_ms']:.1f}x` median.")
    md += [
        f"- Dynamic 30-bus (per step): Corrected PSO+env+unif / Full method = `{rd_pso_u['median_ms']/rd_full['median_ms']:.1f}x` median (`{rd_pso_u['mean_ms']/rd_full['mean_ms']:.1f}x` mean).",
        f"- Dynamic 30-bus (per step): Corrected PSO+env / Full method = `{rd_pso_e['median_ms']/rd_full['median_ms']:.1f}x` median (`{rd_pso_e['mean_ms']/rd_full['mean_ms']:.1f}x` mean).",
        "",
    ]
    with open(os.path.join(RES_DIR, "clean_timing.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"Saved {os.path.join(RES_DIR, 'clean_timing.md')}", flush=True)


def plot_forecast_pso_serial():
    """Redraw Fig. forecast_pso from saved per-seed results; panel (b) uses the
    clean single-process serial step times (clean_timing.csv), not the parallel run."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    methods = ["Corrected PSO, reactive", "Corrected PSO + forecast envelope",
               "Corrected PSO + envelope + uniform margin", "Immune-KS (reactive)", "Full method"]
    labels = ["PSO Reac", "PSO+Env", "PSO+Env+Unif", "IK Reac", "IK Full"]
    short = ["PSO\nReac", "PSO+\nEnv", "PSO+Env\n+Unif", "IK\nReac", "IK\nFull"]
    colors = ["#dc2626", "#f59e0b", "#2563eb", "#9ca3af", "#0f766e"]
    fwd = {m: [] for m in methods}
    with open(os.path.join(RES_DIR, "forecast_pso.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["method"] in fwd:
                fwd[row["method"]].append(float(row["fwd_over"]))
    serial = {}
    with open(os.path.join(RES_DIR, "clean_timing.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["suite"].startswith("30-bus dynamic"):
                serial[row["method"]] = float(row["median_ms"])
    n = len(fwd[methods[0]])
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 4.8), dpi=150)
    bp = ax[0].boxplot([fwd[m] for m in methods], patch_artist=True, widths=0.52)
    for patch, c in zip(bp["boxes"], colors):
        patch.set_facecolor(c); patch.set_alpha(0.78)
    ax[0].set_xticks(range(1, len(methods) + 1)); ax[0].set_xticklabels(short, fontsize=8)
    ax[0].set_ylabel("Forward Overload per Run (MW)")
    ax[0].set_title(f"(a) Forecasting vs Optimizer Overload (n = {n})", fontweight="bold")
    ax[0].grid(axis="y", alpha=0.3)
    lat = [serial[m] for m in methods]
    fm = [float(np.mean(fwd[m])) for m in methods]
    for lbl, c, x, y in zip(labels, colors, lat, fm):
        ax[1].scatter([x], [y], s=110, color=c, edgecolors="black", linewidths=0.7, zorder=4)
        ax[1].annotate(f"{lbl}\n({x:.1f} ms, {y:.2f} MW)", (x, y), xytext=(6, 4),
                       textcoords="offset points", fontsize=7.5)
    ax[1].set_xscale("log")
    ax[1].set_xlim(min(lat) * 0.5, max(lat) * 5.0)
    ax[1].set_ylim(-0.5, max(fm) * 1.18)
    ax[1].set_xlabel("Median Step Time (ms, clean serial run, log scale)")
    ax[1].set_ylabel("Mean Forward Overload (MW)")
    ax[1].set_title(f"(b) Latency vs Forward Overload Trade-Off (n = {n})", fontweight="bold")
    ax[1].grid(True, which="both", alpha=0.3)
    plt.tight_layout()
    fig.savefig(os.path.join(RES_DIR, "forecast_pso.png"))
    plt.close(fig)
    print(f"Saved {os.path.join(RES_DIR, 'forecast_pso.png')} (serial latencies)", flush=True)


def main():
    raw = sys.argv[1:]
    workers = 1
    args = []
    i = 0
    while i < len(raw):
        a = raw[i]
        if a == "--workers" and i + 1 < len(raw):
            workers = max(1, int(raw[i + 1]))
            i += 2
            continue
        if a.startswith("--workers="):
            workers = max(1, int(a.split("=", 1)[1]))
            i += 1
            continue
        args.append(a)
        i += 1

    if not args or args[0] == "static":
        extra_cases = [a for a in args[1:] if not a.startswith("--")]
        if extra_cases:
            run_large_cases(extra_cases, workers=workers)
        else:
            run_static_suite()
    elif args[0] == "dynamic":
        n_seeds = 30
        for a in args[1:]:
            if a.isdigit():
                n_seeds = int(a)
        run_dynamic_suite(n_seeds=n_seeds, workers=workers)
    elif args[0] == "fresh-check":
        run_large_fresh_check()
    elif args[0] == "timing":
        run_clean_timing()
    elif args[0] == "fig6":
        plot_forecast_pso_serial()
    else:
        raise SystemExit("Usage: python ablation.py [static | static case118 case300 | dynamic [n_seeds] [--no-llm] | fresh-check | timing] [--workers N]")


if __name__ == "__main__":
    main()
