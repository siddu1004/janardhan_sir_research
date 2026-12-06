"""
Full 5-Scenario Study: HIS-CM + Two-Way AI-MAS vs. Paper PSO, GA & SLSQP
=========================================================================
Outputs saved under results/:
  - immune_benchmark_report.md
  - benchmark_summary.csv
  - mas_message_log.json
  - fig_convergence_comparison.png
  - fig_lineflows_before_after.png
  - fig_scenarios_summary.png
"""
import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from loadflow_nr import load_case30
from ai_cortex import DeterministicExpertCortex
from congestion import (
    DispatchProblem,
    ImmuneCongestionManager,
    make_outage_case,
    pso_paper,
    ga_baseline,
    reference_optimum,
)
from mas_immune_agents import MessageBus, ImmuneManagerAgent

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
LIMIT = 30.0


def _pick_best(eval_list):
    feas = [e for e in eval_list if e["feasible"]]
    return min(feas, key=lambda e: e["cost"]) if feas else min(eval_list, key=lambda e: e["viol"])


def run_multi_seed(fn, seeds=(0, 1, 2)):
    runs = [fn(s) for s in seeds]
    costs = [r["best"]["cost"] if r["best"]["feasible"] else np.inf for r in runs]
    evals = [r["evals"] for r in runs]
    times = [r["time_s"] * 1000.0 for r in runs]
    best_idx = int(np.argmin([r["best"]["cost"] if r["best"]["feasible"] else 1e9 + r["best"]["viol"] for r in runs]))
    return {
        "runs": runs,
        "best_run": runs[best_idx],
        "best_cost": float(min(costs)) if np.any(np.isfinite(costs)) else np.nan,
        "mean_cost": float(np.mean(costs)) if np.all(np.isfinite(costs)) else np.nan,
        "mean_evals": float(np.mean(evals)),
        "mean_ms": float(np.mean(times)),
        "feasible_count": int(sum(1 for r in runs if r["best"]["feasible"])),
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    base_case = load_case30()
    x0_base = base_case["gen"][1:, 1].copy()
    bus_log = MessageBus()
    rows_csv = []

    # ======================================================================
    # SCENARIO 1: Paper Base Case (load_scale = 1.00)
    # ======================================================================
    p1 = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.00)
    e0_s1 = p1.evaluate(x0_base)

    # 1a. Paper PSO (unbilled slack flaw - matches paper's 639.87)
    p1_unb = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.00)
    pso_unb = run_multi_seed(lambda s: pso_paper(p1_unb, seed=s, bill_slack=False))

    # 1b. Paper PSO (corrected: true slack billed, both-end flows, lam=200)
    p1_pso = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.00)
    pso_corr = run_multi_seed(lambda s: pso_paper(p1_pso, seed=s, bill_slack=True, lam=200.0))

    # 1c. Real-coded GA baseline
    p1_ga = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.00)
    ga_s1 = run_multi_seed(lambda s: ga_baseline(p1_ga, seed=s))

    # 1d. HIS-CM + Two-Way AI-MAS (Cold Start)
    p1_his = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.00)
    # Keep seed=0 manager to carry its immunological memory into Scenario 3!
    his_managers_s1 = {}
    def run_his_s1(s):
        eng = ImmuneCongestionManager(seed=s)
        mgr = ImmuneManagerAgent(
            cortex=DeterministicExpertCortex(),
            engine=eng,
            bus=bus_log if s == 0 else MessageBus(),
        )
        res = mgr.solve(p1_his, x0_base, scenario_name="S1_Base_1.00x")
        his_managers_s1[s] = mgr
        return res
    his_s1 = run_multi_seed(run_his_s1)

    # 1e. SLSQP AC-OPF yardstick
    p1_ref = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.00)
    ref_s1 = reference_optimum(p1_ref, [x0_base, his_s1["best_run"]["best"]["x"]])

    # ======================================================================
    # SCENARIO 2: Dynamic Load Surge (load_scale = 1.15)
    # ======================================================================
    load_s2 = 1.15
    p2_chk = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
    e0_s2 = p2_chk.evaluate(x0_base)
    p2_ref = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
    ref_s2 = reference_optimum(p2_ref, [x0_base, his_s1["best_run"]["best"]["x"]])
    if ref_s2 is None:
        load_s2 = 1.10
        p2_chk = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
        e0_s2 = p2_chk.evaluate(x0_base)
        p2_ref = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
        ref_s2 = reference_optimum(p2_ref, [x0_base, his_s1["best_run"]["best"]["x"]])

    p2_pso = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
    pso_s2 = run_multi_seed(lambda s: pso_paper(p2_pso, seed=s, bill_slack=True, lam=200.0))
    p2_ga = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
    ga_s2 = run_multi_seed(lambda s: ga_baseline(p2_ga, seed=s))
    p2_his = DispatchProblem(base_case, line_limit=LIMIT, load_scale=load_s2)
    his_s2 = run_multi_seed(
        lambda s: ImmuneManagerAgent(
            cortex=DeterministicExpertCortex(),
            engine=ImmuneCongestionManager(seed=s),
        ).solve(p2_his, x0_base, scenario_name=f"S2_Surge_{load_s2:.2f}x")
    )

    # ======================================================================
    # SCENARIO 3: Repeat Infection / Immunological Memory (load_scale = 1.02)
    # ======================================================================
    p3_cold = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.02)
    e0_s3 = p3_cold.evaluate(x0_base)
    his_s3_cold = run_multi_seed(
        lambda s: ImmuneManagerAgent(
            cortex=DeterministicExpertCortex(),
            engine=ImmuneCongestionManager(seed=s),
        ).solve(p3_cold, x0_base, scenario_name="S3_Cold_1.02x")
    )
    p3_mem = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.02)
    def run_his_s3_mem(s):
        mgr = his_managers_s1[s]
        mgr.bus = bus_log if s == 0 else MessageBus()
        return mgr.solve(p3_mem, x0_base, scenario_name="S3_MemoryRecall_1.02x")
    his_s3_mem = run_multi_seed(run_his_s3_mem)

    p3_pso = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.02)
    pso_s3 = run_multi_seed(lambda s: pso_paper(p3_pso, seed=s, bill_slack=True, lam=200.0))
    p3_ga = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.02)
    ga_s3 = run_multi_seed(lambda s: ga_baseline(p3_ga, seed=s))
    p3_ref = DispatchProblem(base_case, line_limit=LIMIT, load_scale=1.02)
    ref_s3 = reference_optimum(p3_ref, [x0_base, his_s3_mem["best_run"]["best"]["x"]])

    # ======================================================================
    # SCENARIO 4: N-1 Line Outage Contingency (Line 2-6, index 5 out)
    # ======================================================================
    out_idx = 5
    case_n1 = make_outage_case(base_case, [out_idx])
    p4_chk = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
    e0_s4 = p4_chk.evaluate(x0_base)
    p4_ref = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
    ref_s4 = reference_optimum(p4_ref, [x0_base, his_s1["best_run"]["best"]["x"]])
    if ref_s4 is None:
        out_idx = 1  # fallback to Line 1-3 if 2-6 infeasible
        case_n1 = make_outage_case(base_case, [out_idx])
        p4_chk = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
        e0_s4 = p4_chk.evaluate(x0_base)
        p4_ref = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
        ref_s4 = reference_optimum(p4_ref, [x0_base, his_s1["best_run"]["best"]["x"]])

    p4_pso = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
    pso_s4 = run_multi_seed(lambda s: pso_paper(p4_pso, seed=s, bill_slack=True, lam=200.0))
    p4_ga = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
    ga_s4 = run_multi_seed(lambda s: ga_baseline(p4_ga, seed=s))
    p4_his = DispatchProblem(case_n1, line_limit=LIMIT, load_scale=1.00)
    his_s4 = run_multi_seed(
        lambda s: ImmuneManagerAgent(
            cortex=DeterministicExpertCortex(),
            engine=ImmuneCongestionManager(seed=s),
        ).solve(p4_his, x0_base, scenario_name=f"S4_N1_Outage_idx{out_idx}")
    )

    # ======================================================================
    # SCENARIO 5: Self-Tolerance / Healthy Grid (load_scale = 0.80)
    # Note: Even at 0.80x load, Gen 5 (Bus 13) starts at 37 MW -> Line 15 = 37 MW
    # unless generator dispatch starts from a healthy dispatch! Let's check both
    # healthy dispatch (e.g. his_s1 optimal x) under 0.80x load AND raw x0_base.
    # ======================================================================
    p5 = DispatchProblem(base_case, line_limit=LIMIT, load_scale=0.80)
    x_healthy = his_s1["best_run"]["best"]["x"]
    mgr_s5 = ImmuneManagerAgent(cortex=DeterministicExpertCortex(), engine=ImmuneCongestionManager(seed=0), bus=bus_log)
    his_s5 = mgr_s5.solve(p5, x_healthy, scenario_name="S5_Healthy_SelfTolerance_0.80x")

    # Export full two-way MAS message log
    bus_log.export_json(os.path.join(OUT, "mas_message_log.json"))

    # ======================================================================
    # Summarize CSV & Markdown Report
    # ======================================================================
    def record(scen, method, best_cost, mean_cost, best_eval, mean_evals, mean_ms, extra=""):
        max_fl = float(best_eval["flow"].max()) if best_eval and best_eval["pf"] else np.nan
        over = float(best_eval["over"].sum()) if best_eval and best_eval["pf"] else np.nan
        feas = bool(best_eval["feasible"]) if best_eval else False
        rows_csv.append({
            "scenario": scen, "method": method, "feasible": feas,
            "best_cost_usd": round(best_cost, 2) if np.isfinite(best_cost) else "inf",
            "mean_cost_usd": round(mean_cost, 2) if np.isfinite(mean_cost) else "inf",
            "max_flow_MW": round(max_fl, 3), "overload_MW": round(over, 4),
            "mean_evals": round(mean_evals, 1), "mean_ms": round(mean_ms, 1),
            "notes": extra,
        })

    # S1 records
    r_unb = pso_unb["best_run"]
    record("S1_Base_1.00x", "Paper_PSO_Unbilled_Reported",
           r_unb["billed_fitness"], pso_unb["mean_cost"], r_unb["best"],
           pso_unb["mean_evals"], pso_unb["mean_ms"],
           f"True NR cost={r_unb['best']['cost']:.2f} (slack unbilled bug)")
    record("S1_Base_1.00x", "PSO_Corrected",
           pso_corr["best_cost"], pso_corr["mean_cost"], pso_corr["best_run"]["best"],
           pso_corr["mean_evals"], pso_corr["mean_ms"])
    record("S1_Base_1.00x", "GA_RealCoded",
           ga_s1["best_cost"], ga_s1["mean_cost"], ga_s1["best_run"]["best"],
           ga_s1["mean_evals"], ga_s1["mean_ms"])
    record("S1_Base_1.00x", "HIS-CM_TwoWay_AI_MAS",
           his_s1["best_cost"], his_s1["mean_cost"], his_s1["best_run"]["best"],
           his_s1["mean_evals"], his_s1["mean_ms"],
           his_s1["best_run"]["directive"]["mode"])
    record("S1_Base_1.00x", "SLSQP_ACOPF_Yardstick",
           ref_s1["cost"], ref_s1["cost"], ref_s1, p1_ref.evals, 0.0)

    # S2 records
    s2_name = f"S2_Surge_{load_s2:.2f}x"
    record(s2_name, "PSO_Corrected", pso_s2["best_cost"], pso_s2["mean_cost"], pso_s2["best_run"]["best"], pso_s2["mean_evals"], pso_s2["mean_ms"])
    record(s2_name, "GA_RealCoded", ga_s2["best_cost"], ga_s2["mean_cost"], ga_s2["best_run"]["best"], ga_s2["mean_evals"], ga_s2["mean_ms"])
    record(s2_name, "HIS-CM_TwoWay_AI_MAS", his_s2["best_cost"], his_s2["mean_cost"], his_s2["best_run"]["best"], his_s2["mean_evals"], his_s2["mean_ms"], his_s2["best_run"]["directive"]["mode"])
    record(s2_name, "SLSQP_ACOPF_Yardstick", ref_s2["cost"], ref_s2["cost"], ref_s2, p2_ref.evals, 0.0)

    # S3 records
    record("S3_Repeat_1.02x", "PSO_Corrected", pso_s3["best_cost"], pso_s3["mean_cost"], pso_s3["best_run"]["best"], pso_s3["mean_evals"], pso_s3["mean_ms"])
    record("S3_Repeat_1.02x", "GA_RealCoded", ga_s3["best_cost"], ga_s3["mean_cost"], ga_s3["best_run"]["best"], ga_s3["mean_evals"], ga_s3["mean_ms"])
    record("S3_Repeat_1.02x", "HIS-CM_Cold", his_s3_cold["best_cost"], his_s3_cold["mean_cost"], his_s3_cold["best_run"]["best"], his_s3_cold["mean_evals"], his_s3_cold["mean_ms"])
    record("S3_Repeat_1.02x", "HIS-CM_MemoryRecall", his_s3_mem["best_cost"], his_s3_mem["mean_cost"], his_s3_mem["best_run"]["best"], his_s3_mem["mean_evals"], his_s3_mem["mean_ms"], f"memory_hit={his_s3_mem['best_run']['memory_hit']}")
    record("S3_Repeat_1.02x", "SLSQP_ACOPF_Yardstick", ref_s3["cost"], ref_s3["cost"], ref_s3, p3_ref.evals, 0.0)

    # S4 records
    s4_name = f"S4_N1_Line{out_idx}_Out"
    record(s4_name, "PSO_Corrected", pso_s4["best_cost"], pso_s4["mean_cost"], pso_s4["best_run"]["best"], pso_s4["mean_evals"], pso_s4["mean_ms"])
    record(s4_name, "GA_RealCoded", ga_s4["best_cost"], ga_s4["mean_cost"], ga_s4["best_run"]["best"], ga_s4["mean_evals"], ga_s4["mean_ms"])
    record(s4_name, "HIS-CM_TwoWay_AI_MAS", his_s4["best_cost"], his_s4["mean_cost"], his_s4["best_run"]["best"], his_s4["mean_evals"], his_s4["mean_ms"], his_s4["best_run"]["directive"]["mode"])
    record(s4_name, "SLSQP_ACOPF_Yardstick", ref_s4["cost"], ref_s4["cost"], ref_s4, p4_ref.evals, 0.0)

    # S5 records
    record("S5_Healthy_0.80x", "HIS-CM_SelfTolerance", his_s5["best"]["cost"], his_s5["best"]["cost"],
           his_s5["best"], his_s5["evals"], his_s5["time_s"] * 1000.0,
           f"gens={his_s5['generations']} memory_hit={his_s5['memory_hit']}")

    with open(os.path.join(OUT, "benchmark_summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_csv[0].keys()))
        w.writeheader()
        w.writerows(rows_csv)

    # ======================================================================
    # PLOTS
    # ======================================================================
    # Plot 1: Two-panel Convergence (S1 Base 1.00x | S3 Repeat 1.02x Cold vs Memory Recall)
    fig, axes_c = plt.subplots(1, 2, figsize=(13.0, 4.6))
    for label, hist, ls, col in [
        ("PSO (Corrected, 50x25)", pso_corr["best_run"]["feas_history"], "--", "#d95f02"),
        ("GA (Real-Coded, 30x35)", ga_s1["best_run"]["feas_history"], "-.", "#7570b3"),
        ("HIS-CM + AI-MAS (Cold)", his_s1["best_run"]["feas_history"], "-", "#1b9e77"),
    ]:
        xs = [h[0] for h in hist if np.isfinite(h[1])]
        ys = [h[1] for h in hist if np.isfinite(h[1])]
        axes_c[0].plot(xs, ys, ls, color=col, lw=2.2, marker="o", ms=3.5, label=label)
    axes_c[0].axhline(ref_s1["cost"], color="black", ls=":", lw=1.6, label=f"Exact AC-OPF SLSQP (${ref_s1['cost']:.2f})")
    axes_c[0].set(
        title="S1 Base Case (1.00x Load) Convergence",
        xlabel="Cumulative AC-NR Load Flow Evaluations",
        ylabel="Best Feasible Generation Cost ($)",
        xlim=(0, 350),
    )
    axes_c[0].grid(True, alpha=0.3)
    axes_c[0].legend(fontsize=8.2, loc="upper right")

    for label, hist, ls, col in [
        ("PSO (Corrected, 50x25)", pso_s3["best_run"]["feas_history"], "--", "#d95f02"),
        ("GA (Real-Coded, 30x35)", ga_s3["best_run"]["feas_history"], "-.", "#7570b3"),
        ("HIS-CM (Cold)", his_s3_cold["best_run"]["feas_history"], "-", "#1b9e77"),
        ("HIS-CM (Memory Recall)", his_s3_mem["best_run"]["feas_history"], "-", "#e7298a"),
    ]:
        xs = [h[0] for h in hist if np.isfinite(h[1])]
        ys = [h[1] for h in hist if np.isfinite(h[1])]
        axes_c[1].plot(xs, ys, ls, color=col, lw=2.2, marker="o", ms=3.5, label=label)
    axes_c[1].axhline(ref_s3["cost"], color="black", ls=":", lw=1.6, label=f"Exact AC-OPF SLSQP (${ref_s3['cost']:.2f})")
    axes_c[1].set(
        title="S3 Repeat Infection (1.02x Load) — Memory Acceleration",
        xlabel="Cumulative AC-NR Load Flow Evaluations",
        ylabel="Best Feasible Generation Cost ($)",
        xlim=(0, 500),
    )
    axes_c[1].grid(True, alpha=0.3)
    axes_c[1].legend(fontsize=8.2, loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_convergence_comparison.png"), dpi=160)
    plt.close(fig)

    # Plot 2: Line flows before vs after HIS-CM + ATC (matching Paper Fig. 3 style)
    pf0 = e0_s1["pf"]["flows"]["Pf"]
    pf1 = his_s1["best_run"]["best"]["pf"]["flows"]["Pf"]
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 7.2))
    axes[0, 0].plot(np.abs(pf0), "b-", lw=1.6, label="Power Flow Before")
    axes[0, 0].axhline(LIMIT, color="r", ls="--", label="Limit (30 MW)")
    axes[0, 0].set(title="Power Flow vs Line Limits Before Re-dispatch", xlabel="Line Index", ylabel="Power Flow (MW)")
    axes[0, 0].legend(fontsize=8)

    axes[0, 1].plot(np.abs(pf1), "g-", lw=1.6, label="Power Flow After (HIS-CM)")
    axes[0, 1].axhline(LIMIT, color="r", ls="--", label="Limit (30 MW)")
    axes[0, 1].set(title=f"After HIS-CM + AI-MAS (${his_s1['best_cost']:.2f}, 0 Overloads)", xlabel="Line Index", ylabel="Power Flow (MW)")
    axes[0, 1].legend(fontsize=8)

    atc0 = LIMIT - np.abs(pf0)
    atc1 = LIMIT - np.abs(pf1)
    axes[1, 0].bar(range(len(atc0)), atc0, color=["r" if v < 0 else "#2b5c8f" for v in atc0])
    axes[1, 0].axhline(0, color="k", lw=0.8)
    axes[1, 0].set(title=f"ATC Before Re-dispatch (Line 15 ATC = {atc0[15]:.2f} MW)", xlabel="Line Index", ylabel="ATC (MW)")

    axes[1, 1].bar(range(len(atc1)), atc1, color="#1b9e77")
    axes[1, 1].axhline(0, color="k", lw=0.8)
    axes[1, 1].set(title=f"ATC After HIS-CM (Line 15 ATC = {atc1[15]:.2f} MW)", xlabel="Line Index", ylabel="ATC (MW)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_lineflows_before_after.png"), dpi=160)
    plt.close(fig)

    # Plot 3: Multi-scenario bar comparison (Evals & Cost)
    fig, ax = plt.subplots(1, 2, figsize=(13.0, 4.6))
    scen_labels = ["S1 Base\n(1.00x)", f"S2 Surge\n({load_s2:.2f}x)", "S3 Repeat\n(1.02x)", f"S4 N-1\n(Line {out_idx})"]
    x_pos = np.arange(len(scen_labels))
    w_bar = 0.20
    pso_evals = [pso_corr["mean_evals"], pso_s2["mean_evals"], pso_s3["mean_evals"], pso_s4["mean_evals"]]
    ga_evals = [ga_s1["mean_evals"], ga_s2["mean_evals"], ga_s3["mean_evals"], ga_s4["mean_evals"]]
    his_evals = [his_s1["mean_evals"], his_s2["mean_evals"], his_s3_mem["mean_evals"], his_s4["mean_evals"]]

    ax[0].bar(x_pos - w_bar, pso_evals, width=w_bar, color="#d95f02", label="PSO (Corrected)")
    ax[0].bar(x_pos, ga_evals, width=w_bar, color="#7570b3", label="GA (Real-Coded)")
    ax[0].bar(x_pos + w_bar, his_evals, width=w_bar, color="#1b9e77", label="HIS-CM + AI-MAS (S3 w/ Memory)")
    ax[0].set_xticks(x_pos, scen_labels)
    ax[0].set(title="AC-NR Load-Flow Evaluations Needed", ylabel="Mean AC-PF Evaluations")
    ax[0].legend(fontsize=8)
    ax[0].grid(axis="y", alpha=0.3)

    ref_costs = [ref_s1["cost"], ref_s2["cost"], ref_s3["cost"], ref_s4["cost"]]
    pso_costs = [pso_corr["best_cost"], pso_s2["best_cost"], pso_s3["best_cost"], pso_s4["best_cost"]]
    ga_costs = [ga_s1["best_cost"], ga_s2["best_cost"], ga_s3["best_cost"], ga_s4["best_cost"]]
    his_costs = [his_s1["best_cost"], his_s2["best_cost"], his_s3_mem["best_cost"], his_s4["best_cost"]]
    finite_c = [c for c in (ref_costs + pso_costs + ga_costs + his_costs) if np.isfinite(c)]
    y_lo = min(finite_c) * 0.9 if finite_c else 0.0
    y_hi = max(finite_c) * 1.06 if finite_c else 1000.0
    ax[1].bar(x_pos - 1.5 * w_bar, [c if np.isfinite(c) else 0 for c in pso_costs], width=w_bar, color="#d95f02", label="PSO (Corrected)")
    ax[1].bar(x_pos - 0.5 * w_bar, [c if np.isfinite(c) else 0 for c in ga_costs], width=w_bar, color="#7570b3", label="GA (Real-Coded)")
    ax[1].bar(x_pos + 0.5 * w_bar, [c if np.isfinite(c) else 0 for c in his_costs], width=w_bar, color="#1b9e77", label="HIS-CM + AI-MAS")
    ax[1].bar(x_pos + 1.5 * w_bar, [c if np.isfinite(c) else 0 for c in ref_costs], width=w_bar, color="#333333", label="Exact AC-OPF (SLSQP)")
    for idx_bar, c in enumerate(pso_costs):
        if not np.isfinite(c):
            ax[1].text(x_pos[idx_bar] - 1.5 * w_bar, y_lo + 0.03 * (y_hi - y_lo), "Infeas.", ha="center", va="bottom", fontsize=7.5, color="#d95f02", rotation=90)
    ax[1].set_xticks(x_pos, scen_labels)
    ax[1].set(title="True Generation Cost Comparison ($)", ylabel="Total Generation Cost ($)",
              ylim=(y_lo, y_hi))
    ax[1].legend(fontsize=8)
    ax[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_scenarios_summary.png"), dpi=160)
    plt.close(fig)

    # ======================================================================
    # Markdown Report + Console Summary
    # ======================================================================
    b_s1 = his_s1["best_run"]
    pg_s1 = b_s1["best"]["pf"]["Pg"]
    md = [
        "# HIS-CM + Two-Way AI-MAS Benchmark Report (IEEE 30-Bus)\n\n",
        f"- **Baseline (1.00x):** Initial overload on Line {e0_s1['infected'].tolist()} = "
        f"`{e0_s1['flow'][15]:.2f} MW` (ATC = `{LIMIT - e0_s1['flow'][15]:.2f} MW`), initial true cost = `${e0_s1['cost']:.2f}`.\n",
        f"- **HIS-CM S1 Dispatch (MW):** `[G0(slack)={pg_s1[0]:.2f}, G1={pg_s1[1]:.2f}, G2={pg_s1[2]:.2f}, "
        f"G3={pg_s1[3]:.2f}, G4={pg_s1[4]:.2f}, G5={pg_s1[5]:.2f}]` -> Cost `${b_s1['best']['cost']:.2f}`, "
        f"Line 15 flow `{b_s1['best']['flow'][15]:.2f} MW` (ATC `{LIMIT - b_s1['best']['flow'][15]:.2f} MW`).\n",
        f"- **AI Cortex Directive (S1):** `{b_s1['directive']['mode']}` — {b_s1['directive']['rationale']}\n",
        f"- **AI Audit Verdict (S1):** {b_s1['audit']['notes']}\n\n",
        "## Benchmark Table (3 seeds each for PSO / GA / HIS-CM)\n\n",
        "| Scenario | Method | Feasible | Best Cost ($) | Mean Cost ($) | Max Flow (MW) | Overload (MW) | Mean AC-PF Evals | Mean Time (ms) | Notes |\n",
        "|---|---|---|---|---|---|---|---|---|---|\n",
    ]
    for r in rows_csv:
        md.append(
            f"| {r['scenario']} | {r['method']} | {r['feasible']} | {r['best_cost_usd']} | "
            f"{r['mean_cost_usd']} | {r['max_flow_MW']} | {r['overload_MW']} | {r['mean_evals']} | "
            f"{r['mean_ms']} | {r['notes']} |\n"
        )
    md.append("\n## Sample Two-Way MAS + AI Message Trace (`mas_message_log.json`, first 14 messages)\n\n```text\n")
    for m in bus_log.log[:14]:
        md.append(f"[{m.seq:02d}] {m.sender} -> {m.recipient} ({m.msg_type})\n")
    md.append("```\n")

    with open(os.path.join(OUT, "immune_benchmark_report.md"), "w", encoding="utf-8") as fh:
        fh.writelines(md)

    print("=== BENCHMARK SUMMARY ===")
    for r in rows_csv:
        print(f"{r['scenario']:<18} | {r['method']:<28} | feas={str(r['feasible']):<5} | "
              f"best=${str(r['best_cost_usd']):<7} | max={r['max_flow_MW']:6.2f} MW | "
              f"evals={r['mean_evals']:6.1f} | {r['mean_ms']:6.1f} ms | {r['notes']}")
    print(f"\nTotal MAS messages logged: {len(bus_log.log)}")
    print(f"Saved report, CSV, JSON log, and 3 figures to {OUT}")


if __name__ == "__main__":
    main()
