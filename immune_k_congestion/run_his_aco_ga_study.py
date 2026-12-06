"""
Complete Immune-K + Multi-LLM & SQLite Memory Benchmark Study
=============================================================
Benchmarks the named **Immune-K** algorithm (with persistent SQLite Memory Vault,
Jacobian Surrogate-QP K-Cell kernel, Directional Queen Ant / B-Cell swarm,
confirmed CD8+ virus shedding, and Free/Local/OmniRoute LLM MAS) against:
  - Immune-K (GA) [ablation without directional ACO]
  - SLSQP-OPF     [deterministic nonlinear continuous OPF baseline]
  - PSO-Valid     [physically consistent PSO baseline]
  - GA-Valid      [physically consistent real-coded GA baseline]
Across IEEE 30-Bus (S1-S7 including MVA, N-1 outages, localized spikes, Valve-Point+POZ,
and Virus Crisis) and IEEE 57-Bus (S8, 140 MVA).
"""
import csv
import json
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from loadflow_nr import load_case30, load_case57, run_pf
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver
from llm_router import LLMRouter
from baselines import (
    run_pso_baseline,
    run_ga_baseline,
    run_slsqp_baseline,
    VALVE_TERMS_30,
    POZ_ZONES_30,
)


def make_outage(case: dict, branch_indices: tuple) -> dict:
    c = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
    for idx in branch_indices:
        c["branch"][idx, 10] = 0.0
    return c


def run_benchmark():
    res_dir = os.path.join(DIR, "results")
    os.makedirs(res_dir, exist_ok=True)
    db_path = os.path.join(res_dir, "immune_memory.db")
    if os.path.exists(db_path):
        os.remove(db_path)

    c30 = load_case30()
    c57 = load_case57()
    c57["bus"][:, 12] = 0.92
    c57["bus"][:, 11] = 1.07

    # Warm up BLAS/SciPy once so cold-import jitter does not distort ms measurements
    _ = run_pf(c30, return_jacobian=True)

    router = LLMRouter(timeout_s=15.0)
    shared_ln = LymphNodeServer(db_path=db_path, cosine_threshold=0.995, load_existing=False)
    solver_ik = ImmuneKSolver(ln_server=shared_ln, llm_router=router)
    solver_ga = ImmuneKSolver(ln_server=LymphNodeServer(db_path=":memory:", cosine_threshold=0.995), llm_router=None)

    rows = []
    traces_s1 = {}

    # ------------------------------------------------------------------
    # 1. Multi-Seed Statistical Comparison on IEEE 30-bus S1 (seeds 0..4)
    # ------------------------------------------------------------------
    print("\n=== [1] S1 Base IEEE 30-bus (30 MW, 5 seeds statistical benchmark) ===")
    s1_stats = {"Immune-K": [], "Immune-K (GA)": [], "SLSQP-OPF": [], "PSO-Valid": [], "GA-Valid": []}
    for sd in range(5):
        r_ik = ImmuneKSolver(LymphNodeServer(db_path=":memory:")).solve(c30, "S1_base", 30.0, "MW", seed=sd, use_aco=True)
        r_ga_h = ImmuneKSolver(LymphNodeServer(db_path=":memory:")).solve(c30, "S1_base", 30.0, "MW", seed=sd, use_aco=False)
        r_pso = run_pso_baseline(c30, "S1_base", 30.0, "MW", seed=sd)
        r_ga = run_ga_baseline(c30, "S1_base", 30.0, "MW", seed=sd)
        s1_stats["Immune-K"].append(r_ik)
        s1_stats["Immune-K (GA)"].append(r_ga_h)
        s1_stats["PSO-Valid"].append(r_pso)
        s1_stats["GA-Valid"].append(r_ga)
        if sd == 0:
            r_slsqp = run_slsqp_baseline(c30, "S1_base", 30.0, "MW")
            s1_stats["SLSQP-OPF"].append(r_slsqp)
            traces_s1["Immune-K"] = r_ik.trace
            traces_s1["PSO-Valid"] = r_pso.trace
            traces_s1["GA-Valid"] = r_ga.trace

    for name, reps in s1_stats.items():
        costs = [r.cost for r in reps]
        evals = [r.nr_evals for r in reps]
        tms = [r.time_ms for r in reps]
        feas = sum(1 for r in reps if r.feasible)
        print(
            f"  {name:<15} | feas={feas}/{len(reps)} | mean=${np.mean(costs):7.2f} +/- {np.std(costs):4.2f} "
            f"| min=${np.min(costs):7.2f} | evals={np.mean(evals):5.1f} | time={np.mean(tms):6.1f} ms"
        )

    # ------------------------------------------------------------------
    # 2. Full Scenario Suite S1 .. S8
    # ------------------------------------------------------------------
    pd_spike = c30["bus"][:, 2].copy()
    pd_spike[11] += 35.0  # localized +35 MW spike at Bus 12

    scenarios = [
        ("S1_Base_30MW", c30, 30.0, "MW", 1.0, None, None, None, True),
        ("S2_Base_30MVA", c30, 30.0, "MVA", 1.0, None, None, None, False),
        ("S3_Outage_12_13", make_outage(c30, (14,)), 30.0, "MW", 1.0, None, None, None, False),
        ("S4_Peak_1.15x_MemHit", c30, 30.0, "MW", 1.15, None, None, None, True),
        ("S4b_LocalSpike_Bus12", c30, 30.0, "MW", 1.0, pd_spike, None, None, False),
        ("S5_Outage_6_8_Peak1.20x", make_outage(c30, (9,)), 30.0, "MW", 1.20, None, None, None, False),
        ("S6_Virus_Out12_13_22MW", make_outage(c30, (14,)), 22.0, "MW", 1.25, None, None, None, True),
        ("S7_ValvePoint_POZ", c30, 30.0, "MW", 1.0, None, VALVE_TERMS_30, POZ_ZONES_30, False),
        ("S8_IEEE57_140MVA", c57, 140.0, "MVA", 1.0, None, None, None, False),
    ]

    llm_traces = []
    print("\n=== [2] Full Cross-Scenario Benchmark (S1-S8 + Immune-K vs Normal Algorithms) ===")
    for sid, case, lim, lmode, lscale, pd_ov, vterms, poz, run_llm in scenarios:
        r_ik = solver_ik.solve(
            case, sid, lim, lmode, valve_terms=vterms, load_scale=lscale,
            pd_override=pd_ov, poz_zones=poz, seed=0, use_aco=True, with_llm=run_llm,
        )
        r_ga_h = solver_ga.solve(
            case, sid, lim, lmode, valve_terms=vterms, load_scale=lscale,
            pd_override=pd_ov, poz_zones=poz, seed=0, use_aco=False, with_llm=False,
        )
        r_slsqp = run_slsqp_baseline(case, sid, lim, lmode, valve_terms=vterms, load_scale=lscale, pd_override=pd_ov, poz_zones=poz)
        r_pso = run_pso_baseline(
            case, sid, lim, lmode, valve_terms=vterms, load_scale=lscale,
            pd_override=pd_ov, poz_zones=poz, seed=0,
            swarm_size=28 if sid == "S8_IEEE57_140MVA" else 36,
            iters=16 if sid == "S8_IEEE57_140MVA" else 24,
        )
        r_ga = run_ga_baseline(
            case, sid, lim, lmode, valve_terms=vterms, load_scale=lscale,
            pd_override=pd_ov, poz_zones=poz, seed=0,
            pop_size=28 if sid == "S8_IEEE57_140MVA" else 36,
            gens=16 if sid == "S8_IEEE57_140MVA" else 24,
        )

        if r_ik.llm_log:
            llm_traces.append({"scenario": sid, "severity": r_ik.severity, "memory_hit": r_ik.memory_hit, "memory_cos": r_ik.memory_cos, "logs": r_ik.llm_log})

        print(f"\n--- {sid} (limit={lim} {lmode}, severity={r_ik.severity}, mem_hit={r_ik.memory_hit}, cos={r_ik.memory_cos:.4f}) ---")
        for rep in (r_ik, r_ga_h, r_slsqp, r_pso, r_ga):
            shed = getattr(rep, "shed_mw", 0.0)
            print(
                f"  {rep.algorithm:<16} | feas={str(rep.feasible):<5} | cost=${rep.cost:9.2f}/hr "
                f"| over={rep.total_over:6.3f} | shed={shed:5.2f} | Vmin={rep.min_v_pu:.3f} "
                f"| evals={rep.nr_evals:4d} | time={rep.time_ms:7.1f} ms"
            )
            rows.append({
                "scenario": sid,
                "algorithm": rep.algorithm,
                "feasible": rep.feasible,
                "cost_hr": round(rep.cost, 4),
                "over_mw_mva": round(rep.total_over, 5),
                "shed_mw": round(shed, 4),
                "vmin_pu": round(rep.min_v_pu, 5),
                "vmax_pu": round(rep.max_v_pu, 5),
                "losses_mw": round(rep.losses_mw, 4),
                "slack_mw": round(rep.slack_mw, 4),
                "nr_evals": rep.nr_evals,
                "time_ms": round(rep.time_ms, 2),
                "memory_hit": getattr(rep, "memory_hit", False),
                "memory_cos": round(getattr(rep, "memory_cos", 0.0), 5),
            })

    # ------------------------------------------------------------------
    # 3. Persistent SQLite DB Replay + Predictive Conscious Kalman-Markov Loop (S10)
    # ------------------------------------------------------------------
    from queen_manager import ThymusGate
    shared_ln.vault.close()
    reopened_ln = LymphNodeServer(db_path=db_path, cosine_threshold=0.995, load_existing=True)
    replay_solver = ImmuneKSolver(ln_server=reopened_ln, llm_router=router)
    r_replay = replay_solver.solve(c30, "S9_SQLite_DB_Replay_1.08x", 30.0, "MW", load_scale=1.08, seed=0)

    # S10: 8-step noisy diurnal ramp testing Predictive Conscious Immune-K vs Reactive Baseline
    # At each step t, we dispatch for t and check ACTUAL thermal overload when load transitions to t+1!
    pd0, qd0 = c30["bus"][:, 2].copy(), c30["bus"][:, 3].copy()
    rng_s10 = np.random.default_rng(123)
    scales_s10 = [0.85, 0.90, 0.96, 1.02, 1.08, 1.14, 1.20, 1.24]
    pg_ik_cur = None
    pg_reac_cur = None
    ik_fwd_over, reac_fwd_over = 0.0, 0.0
    ik_preemptions = 0
    s10_logs = []

    for t in range(len(scales_s10) - 1):
        sc_now, sc_nxt = scales_s10[t], scales_s10[t + 1]
        noise = rng_s10.normal(0.0, 0.15, size=len(pd0))
        pd_now = np.maximum(0.0, pd0 * sc_now + noise)
        qd_now = np.maximum(0.0, qd0 * sc_now)
        pd_nxt = np.maximum(0.0, pd0 * sc_nxt)
        qd_nxt = np.maximum(0.0, qd0 * sc_nxt)

        # Conscious Predictive Immune-K (with free/local LLM reflection on preemption steps)
        do_llm = (t in (2, 4))
        dec, rep_ik = replay_solver.predict_and_act(
            c30, pd_now, qd_now, pg_ik_cur, scenario_id=f"S10_t{t}", line_limit=30.0, reflect_with_llm=do_llm
        )
        pg_ik_cur = rep_ik.pg_full[np.array([i for i in range(6) if i != 0])]
        if dec.intent == "AUTONOMOUS_PREEMPTIVE_REDISPATCH":
            ik_preemptions += 1

        # Standard Reactive Baseline (reacts only to t's measured load, oblivious to Kalman/Markov ramp)
        rep_reac = run_slsqp_baseline(c30, f"S10_Reac_t{t}", 30.0, "MW", pd_override=pd_now, qd_override=qd_now)
        pg_reac_cur = rep_reac.pg_full[np.array([i for i in range(6) if i != 0])]

        # Measure real overload suffered when next load step t+1 hits before next dispatch cycle!
        gate_nxt = ThymusGate(c30, line_limit=30.0, limit_mode="MW", pd_override=pd_nxt, qd_override=qd_nxt)
        v_ik_nxt = gate_nxt.verify(pg_ik_cur)
        v_rc_nxt = gate_nxt.verify(pg_reac_cur)
        ik_fwd_over += float(v_ik_nxt.total_over)
        reac_fwd_over += float(v_rc_nxt.total_over)
        s10_logs.append({
            "t": t, "scale_now": sc_now, "scale_next": sc_nxt,
            "intent": dec.intent, "pred_regime": dec.predicted_regime,
            "esc_risk": dec.escalation_risk, "kalman_pred_mw": dec.kalman_pred_mw,
            "ik_fwd_over_mw": round(v_ik_nxt.total_over, 3),
            "reac_fwd_over_mw": round(v_rc_nxt.total_over, 3),
            "llm_reflection": dec.llm_reflection,
        })

    db_stats = reopened_ln.vault.stats()

    # ------------------------------------------------------------------
    # 3b. S11: Online Learning Layer Curve (12 unseen shifted loads from fresh RLS isolate)
    # ------------------------------------------------------------------
    s11_ln = LymphNodeServer(db_path=":memory:", cosine_threshold=0.995, load_existing=False)
    s11_solver = ImmuneKSolver(ln_server=s11_ln, llm_router=None, use_learning=True)
    s11_logs = []
    shift_buses = [1, 2, 3, 6, 10, 14, 16, 18, 20, 23, 25, 28]
    for ep in range(12):
        sc = 0.94 + 0.018 * ep
        pd_ep = pd0 * sc
        b_pick = shift_buses[ep]
        pd_ep[b_pick] += 2.5 + 0.3 * (ep % 4)
        rep_ep = s11_solver.solve(
            c30, scenario_id=f"S11_Ep{ep}", line_limit=30.0, limit_mode="MW",
            pd_override=pd_ep, qd_override=qd0 * sc, seed=0,
        )
        # Also persist into shared SQLite vault
        replay_solver.solve(
            c30, scenario_id=f"S11_Ep{ep}", line_limit=30.0, limit_mode="MW",
            pd_override=pd_ep, qd_override=qd0 * sc, seed=0,
        )
        lr = rep_ep.extra["learning"]
        s11_logs.append({
            "ep": ep, "scale": round(sc, 3), "bus": b_pick + 1,
            "feasible": rep_ep.feasible, "cost": round(rep_ep.cost, 2),
            "nr_evals": rep_ep.nr_evals, "time_ms": round(rep_ep.time_ms, 2),
            "arm": lr.arm_name, "mae_mw": lr.policy_mae_mw,
            "ema_mae_mw": lr.ema_mae_mw, "rls_samples": lr.rls_samples,
            "reward": lr.reward, "mem_hit": rep_ep.memory_hit,
        })
    s11_ln.vault.close()

    # ------------------------------------------------------------------
    # 3c. Direct Comparison vs Literature Paper Algorithm (Varghese et al., Franklin Open 2025 PSO)
    # ------------------------------------------------------------------
    from congestion import DispatchProblem, pso_paper
    paper_rows = []
    # Paper S1 Flawed Reproduction (unbilled slack + sending-end |Pf| only, matching $639.87/hr claim)
    p1_bug = DispatchProblem(c30, line_limit=30.0, load_scale=1.0)
    res_bug = pso_paper(p1_bug, seed=0, swarm=50, iters=25, bill_slack=False)
    # Re-evaluate reported unbilled particle under TRUE physical AC-NR + both-end check
    true_chk = ThymusGate(c30, line_limit=30.0, limit_mode="MW").verify(res_bug["particle"][1:])
    paper_rows.append({
        "scenario": "S1_Base_30MW", "method": "Paper PSO (Unbilled/One-End Bug)",
        "feasible": true_chk.feasible, "cost": round(true_chk.cost, 2),
        "reported_unbilled": round(res_bug["billed_fitness"], 2),
        "over": round(true_chk.total_over, 4), "evals": res_bug["evals"],
        "time_ms": round(res_bug["time_s"] * 1000.0, 1),
    })

    paper_cases = [
        ("S1_Base_30MW", c30, 30.0, 1.0),
        ("S3_Outage_12_13", make_outage(c30, (14,)), 30.0, 1.0),
        ("S4_Peak_1.15x", c30, 30.0, 1.15),
        ("S6_Virus_Out12_13_22MW", make_outage(c30, (14,)), 22.0, 1.25),
    ]
    for p_sid, p_case, p_lim, p_sc in paper_cases:
        dp = DispatchProblem(p_case, line_limit=p_lim, load_scale=p_sc)
        res_p = pso_paper(dp, seed=0, swarm=50, iters=25, lam=200.0, bill_slack=True)
        b_p = res_p["best"]
        paper_rows.append({
            "scenario": p_sid, "method": "Paper PSO (Corrected Physical)",
            "feasible": bool(b_p["feasible"]), "cost": round(float(b_p["cost"]), 2),
            "reported_unbilled": None, "over": round(float(b_p["viol"]), 4),
            "evals": int(res_p["evals"]), "time_ms": round(float(res_p["time_s"]) * 1000.0, 1),
        })

    db_stats = reopened_ln.vault.stats()
    reopened_ln.vault.close()

    early_mae = float(np.mean([r["mae_mw"] for r in s11_logs[:4]]))
    late_mae = float(np.mean([r["mae_mw"] for r in s11_logs[-4:]]))
    print(
        f"\n=== [3b] S11 Online Learning Layer (12 unseen shifted loads) ===\n"
        f"  RLS Policy MAE: Early Ep(0-3) = {early_mae:.3f} MW -> Late Ep(8-11) = {late_mae:.3f} MW\n"
        f"  Updated SQLite DB Stats: {db_stats}"
    )
    print("\n=== [3c] Head-to-Head vs Varghese et al. (Franklin Open 2025) Paper PSO ===")
    for pr in paper_rows:
        note = f" (claimed ${pr['reported_unbilled']:.2f} unbilled)" if pr["reported_unbilled"] else ""
        print(f"  {pr['scenario']:<23} | {pr['method']:<32} | feas={str(pr['feasible']):<5} | ${pr['cost']:8.2f}/hr | over={pr['over']:6.3f} | evals={pr['evals']:4d} | {pr['time_ms']:6.1f} ms{note}")

    print(
        f"\n=== [3] SQLite Memory DB Replay & Predictive Conscious S10 ===\n"
        f"  {r_replay.scenario_id} | mem_hit={r_replay.memory_hit} (cos={r_replay.memory_cos:.5f}) "
        f"| cost=${r_replay.cost:.2f}/hr | evals={r_replay.nr_evals} | time={r_replay.time_ms:.1f} ms\n"
        f"  S10 Predictive Conscious Loop (7 ramp transitions):\n"
        f"    Autonomous Preemptions={ik_preemptions} | Predictive Immune-K Total Fwd Overload={ik_fwd_over:.3f} MW "
        f"vs Reactive Baseline={reac_fwd_over:.3f} MW\n"
        f"  DB Stats: {db_stats}"
    )
    for row_s10 in s10_logs:
        print(f"    t={row_s10['t']} ({row_s10['scale_now']}->{row_s10['scale_next']}): {row_s10['intent']:<32} | esc={row_s10['esc_risk']:.2f} | IK_over={row_s10['ik_fwd_over_mw']:5.2f} MW vs Reac_over={row_s10['reac_fwd_over_mw']:5.2f} MW")
        if row_s10["llm_reflection"]:
            print(f"      Conscious LLM Reflection: {row_s10['llm_reflection']}")
            llm_traces.append({"scenario": f"S10_Conscious_t{row_s10['t']}", "logs": [{"role": "ConsciousnessCore", "tier": "auditor", "provider": "free/local", "model": "charter", "text": row_s10["llm_reflection"]}]})

    omni_check = router.chat_tier(
        "auditor",
        "You are Immune-K Free/OmniRoute Auditor. Reply in <=20 words.",
        "Confirm Immune-K benchmark finished using zero-token local/free OmniRoute priority.",
        max_tokens=48,
        simulate_low_limit=True,
    )
    llm_traces.append({"scenario": "OmniRoute_Free_LowLimit_Check", "logs": [omni_check]})
    print(f"=== [4] Free/OmniRoute Check -> {omni_check['provider']}/{omni_check['model']} ({omni_check['latency_ms']} ms): {omni_check['text']}")

    # Save CSV + JSON
    csv_path = os.path.join(res_dir, "immune_k_results.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    llm_path = os.path.join(res_dir, "mas_llm_trace.json")
    with open(llm_path, "w", encoding="utf-8") as f:
        json.dump(llm_traces, f, indent=2)

    # ------------------------------------------------------------------
    # 4. Publication 2x2 Plots (Speed + S7 Non-Smooth + Evals + S10 Predictive)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 9.2), dpi=160)

    # Panel A: Runtime (ms) Comparison on IEEE 30-Bus
    ax = axes[0, 0]
    sel_30 = ["S1_Base_30MW", "S3_Outage_12_13", "S4_Peak_1.15x_MemHit", "S7_ValvePoint_POZ"]
    lbl_30 = ["S1\nBase", "S3\nN-1", "S4\nMemHit", "S7\nVP+POZ"]
    x_p = np.arange(len(sel_30))
    w_b = 0.20
    for idx_a, (alg_name, col) in enumerate([
        ("Immune-K", "#0f766e"), ("SLSQP-OPF", "#4b5563"), ("PSO-Valid", "#dc2626"), ("GA-Valid", "#9333ea")
    ]):
        tms = [next((r["time_ms"] for r in rows if r["scenario"] == s and r["algorithm"] == alg_name), 0) for s in sel_30]
        ax.bar(x_p + (idx_a - 1.5) * w_b, tms, width=w_b, label=alg_name, color=col, edgecolor="#111827", linewidth=0.6)
    ax.set_xticks(x_p)
    ax.set_xticklabels(lbl_30, fontsize=8.5)
    ax.set_title("(A) Execution Time (ms) — Lower = Faster", fontweight="bold")
    ax.set_ylabel("Wall-Clock Time (ms)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel B: S7 Non-Smooth Valve-Point + POZ Cost Comparison
    ax = axes[0, 1]
    vp_rows = [r for r in rows if r["scenario"] == "S7_ValvePoint_POZ"]
    algs_vp = [r["algorithm"] for r in vp_rows]
    costs_vp = [r["cost_hr"] for r in vp_rows]
    colors_vp = ["#0f766e", "#2563eb", "#4b5563", "#dc2626", "#9333ea"][:len(algs_vp)]
    bars = ax.bar(algs_vp, costs_vp, color=colors_vp, edgecolor="#111827", linewidth=0.7)
    ax.set_ylim(min(costs_vp) - 12, max(costs_vp) + 10)
    ax.set_title("(B) S7 Non-Smooth Valve-Point + POZ Cost", fontweight="bold")
    ax.set_ylabel("Dispatch Cost ($/hr)")
    ax.tick_params(axis="x", rotation=18, labelsize=8)
    for b, v in zip(bars, costs_vp):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"${v:.1f}", ha="center", va="bottom", fontsize=7.5)
    ax.grid(axis="y", alpha=0.25)

    # Panel C: Exact AC-NR Evaluations (Log Scale across 30-Bus & 57-Bus)
    ax = axes[1, 0]
    sel_all = ["S1_Base_30MW", "S3_Outage_12_13", "S4_Peak_1.15x_MemHit", "S7_ValvePoint_POZ", "S8_IEEE57_140MVA"]
    short = ["S1", "S3", "S4(Mem)", "S7(VP)", "S8(57B)"]
    x_pos = np.arange(len(sel_all))
    w_bar = 0.25
    for idx_a, (alg_name, col) in enumerate([("Immune-K", "#0f766e"), ("SLSQP-OPF", "#4b5563"), ("PSO-Valid", "#dc2626")]):
        evs = [next((r["nr_evals"] for r in rows if r["scenario"] == s and r["algorithm"] == alg_name), 0) for s in sel_all]
        b_objs = ax.bar(x_pos + (idx_a - 1) * w_bar, evs, width=w_bar, label=alg_name, color=col, edgecolor="#111827", linewidth=0.6)
        if alg_name == "Immune-K":
            for b, v in zip(b_objs, evs):
                ax.text(b.get_x() + b.get_width() / 2, v * 1.12, f"{v}", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#0f766e")
    ax.set_yscale("log")
    ax.set_ylim(2, 2000)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(short, fontsize=8.5)
    ax.set_title("(C) Exact AC-NR Evaluations (Log Scale)", fontweight="bold")
    ax.set_ylabel("AC-NR Calls")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel D: S10 Predictive Kalman+Markov Consciousness vs Reactive Forward Overload
    ax = axes[1, 1]
    t_steps = np.arange(len(s10_logs))
    t_lbls = [f"{r['scale_now']:.2f}→{r['scale_next']:.2f}x" for r in s10_logs]
    ik_o = [r["ik_fwd_over_mw"] for r in s10_logs]
    rc_o = [r["reac_fwd_over_mw"] for r in s10_logs]
    ax.bar(t_steps - 0.18, ik_o, width=0.36, label=f"Predictive Immune-K ({ik_fwd_over:.2f} MW tot)", color="#0f766e", edgecolor="#111827", linewidth=0.6)
    ax.bar(t_steps + 0.18, rc_o, width=0.36, label=f"Reactive SLSQP-OPF ({reac_fwd_over:.2f} MW tot)", color="#dc2626", edgecolor="#111827", linewidth=0.6)
    ax.set_xticks(t_steps)
    ax.set_xticklabels(t_lbls, rotation=18, fontsize=8)
    ax.set_title("(D) S10 Kalman+Markov Preemptive Overload Prevention", fontweight="bold")
    ax.set_ylabel("Next-Step Overload at t+1 (MW)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout()
    plot_path = os.path.join(res_dir, "immune_k_benchmark.png")
    fig.savefig(plot_path, dpi=160)
    plt.close(fig)

    # Write Markdown Report
    md_lines = [
        "# Immune-K Power Grid Congestion Management & SQLite Memory Benchmark",
        "",
        "## 1. Multi-Seed Statistical Comparison on IEEE 30-Bus S1 (`30 MW` limit, 5 seeds)",
        "",
        "| Algorithm | Feasible | Mean Cost +/- Std ($/hr) | Best Cost ($/hr) | Mean AC-NR Evals | Mean Time (ms) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, reps in s1_stats.items():
        costs = [r.cost for r in reps]
        evals = [r.nr_evals for r in reps]
        tms = [r.time_ms for r in reps]
        feas = f"{sum(1 for r in reps if r.feasible)}/{len(reps)}"
        md_lines.append(f"| {name} | {feas} | ${np.mean(costs):.2f} +/- {np.std(costs):.2f} | ${np.min(costs):.2f} | {np.mean(evals):.1f} | {np.mean(tms):.1f} |")

    md_lines.extend([
        "",
        "## 2. Full Cross-Scenario Suite (IEEE 30-Bus S1-S7 & IEEE 57-Bus S8)",
        "",
        "| Scenario | Algorithm | Feasible | Cost ($/hr) | Over (MW/MVA) | Shed (MW) | Vmin (pu) | NR Evals | Time (ms) | Mem Hit |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ])
    for r in rows:
        md_lines.append(
            f"| {r['scenario']} | {r['algorithm']} | {r['feasible']} | ${r['cost_hr']:.2f} | {r['over_mw_mva']:.4f} | "
            f"{r['shed_mw']:.2f} | {r['vmin_pu']:.4f} | {r['nr_evals']} | {r['time_ms']:.1f} | {r['memory_hit']} (cos={r['memory_cos']:.3f}) |"
        )

    md_lines.extend([
        "",
        "## 3. Persistent SQLite Memory DB Verification (`immune_memory.db`)",
        "",
        f"- **DB Path:** `{db_stats['db_path']}`",
        f"- **Stored Memories:** `{db_stats['memories']}` | **Runs Logged:** `{db_stats['runs_logged']}` | **Consciousness Decisions Logged:** `{db_stats['consciousness_events']}` | **Total DB Recalls:** `{db_stats['total_db_recalls']}`",
        f"- **Cross-Session Replay (`S9_SQLite_DB_Replay_1.08x`):** `mem_hit={r_replay.memory_hit}`, `cos={r_replay.memory_cos:.5f}`, `cost=${r_replay.cost:.2f}/hr`, **`evals={r_replay.nr_evals}`**, **`time={r_replay.time_ms:.1f} ms`**",
        "",
        "## 4. Predictive Kalman + Markov + Autonomous Consciousness Benchmark (`S10` Dynamic Load Ramp)",
        "",
        f"- **Autonomous Preemptive Interventions:** `{ik_preemptions}` | **Predictive `Immune-K` Cumulative Forward Overload:** **`{ik_fwd_over:.3f} MW`** vs **Reactive Baseline:** **`{reac_fwd_over:.3f} MW`**",
        "",
        "| Step | Load Transition | Conscious Intent | Predicted Regime | Esc. Risk | Kalman Pred (MW) | Immune-K Fwd Over (MW) | Reactive Fwd Over (MW) |",
        "|---:|---|---|---|---:|---:|---:|---:|",
    ] + [
        f"| {r['t']} | {r['scale_now']:.2f}x -> {r['scale_next']:.2f}x | {r['intent']} | {r['pred_regime']} | {r['esc_risk']:.2f} | {r['kalman_pred_mw']:.1f} | {r['ik_fwd_over_mw']:.3f} | {r['reac_fwd_over_mw']:.3f} |"
        for r in s10_logs
    ] + [
        "",
        "## 5. Free / Local / OmniRoute (`http://localhost:20128/api/v1`) Multi-LLM Audit Trace",
        "",
    ])
    for blk in llm_traces:
        md_lines.append(f"### {blk['scenario']}")
        for entry in blk["logs"]:
            if "error" in entry:
                md_lines.append(f"- `{entry.get('role')}` ({entry.get('tier')}): error `{entry['error']}`")
            else:
                role = entry.get("role", entry.get("tier", "auditor"))
                md_lines.append(f"- **{role}** -> `{entry['provider']}/{entry['model']}` ({entry.get('latency_ms', entry.get('ms', '-'))} ms): {entry['text']}")
        md_lines.append("")

    md_lines.extend([
        "",
        "## 6. Level-2/3 Online Learning Curve (`S11`: 12 Unseen Shifted Loads, `DispatchPolicyLearner` + LinUCB)",
        "",
        f"- **RLS Policy MAE Reduction:** Early Episodes (0–3) = `{early_mae:.3f} MW` -> Late Episodes (8–11) = **`{late_mae:.3f} MW`** (`{db_stats['rls_trained_samples']}` cumulative SQLite RLS samples)",
        "",
        "| Ep | Scale | Shift Bus | LinUCB Arm | Feasible | Cost ($/hr) | NR Evals | Time (ms) | Policy MAE (MW) | EMA MAE | Reward |",
        "|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|",
    ] + [
        f"| {r['ep']} | {r['scale']:.3f}x | Bus {r['bus']} | {r['arm']} | {r['feasible']} | ${r['cost']:.2f} | {r['nr_evals']} | {r['time_ms']:.2f} | {r['mae_mw']:.3f} | {r['ema_mae_mw']:.3f} | {r['reward']:.3f} |"
        for r in s11_logs
    ] + [
        "",
        "## 7. Direct Head-to-Head vs Literature Paper Algorithm (Varghese et al., *Franklin Open* 2025)",
        "",
        "| Scenario | Method | Feasible | True Cost ($/hr) | Over (MW) | NR Evals | Time (ms) | Note |",
        "|---|---|---|---:|---:|---:|---:|---|",
    ] + [
        f"| {pr['scenario']} | {pr['method']} | {pr['feasible']} | ${pr['cost']:.2f} | {pr['over']:.4f} | {pr['evals']} | {pr['time_ms']:.1f} | "
        + (f"Paper unbilled objective=${pr['reported_unbilled']:.2f}" if pr["reported_unbilled"] else "True Slack + Both-End Limits")
        + " |"
        for pr in paper_rows
    ])

    md_path = os.path.join(res_dir, "immune_k_report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))

    print(f"\nSaved:\n- {db_path}\n- {csv_path}\n- {md_path}\n- {plot_path}\n- {llm_path}")


if __name__ == "__main__":
    run_benchmark()
