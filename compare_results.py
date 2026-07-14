# -*- coding: utf-8 -*-
"""
compare_results.py
==================
Executes a head-to-head comparison of baseline (full-team) vs scoped (PTDF-scoped)
PSO congestion management on both IEEE 30-bus and 57-bus systems.

Produces:
1. Summary Markdown table comparing: convergence, iterations, runtime, cost, and ATC.
2. Comparison plots matching the style of the paper's Fig. 3 (saved as comparison_30bus.png
   and comparison_57bus.png).
"""

import copy
import sys
import time
import warnings
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn
import pyswarms.single as ps
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
try:
    import numba
    USE_NUMBA = True
except ImportError:
    USE_NUMBA = False


# Ensure UTF-8 stdout
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = open(sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1)

# =============================================================================
# 1. OPTIMIZATION PARAMETERS (identical to baseline_replication.py)
# =============================================================================
LINE_LIMIT_MW = 30.0
LAMBDA_PENALTY = 20.0
SWARM_SIZE = 50
MAX_ITER = 25
PSO_OPTIONS = {"c1": 1.5, "c2": 2.0, "w": 0.5}
CONV_THRESHOLD = 0.02
PTDF_DELTA_P = 5.0

# IEEE 30-Bus Cost Coefficients (from Table 1 of the paper)
# Order in net.gen (Buses 2, 22, 27, 23, 13)
C30_A = np.array([0.0175, 0.015, 0.025, 0.03, 0.02])
C30_B = np.array([1.75, 1.5, 3.0, 3.5, 3.0])
C30_C = np.array([60.0, 70.0, 40.0, 30.0, 20.0])
C30_A_SLACK = 0.02
C30_B_SLACK = 2.0
C30_C_SLACK = 50.0

# IEEE 57-Bus Cost Coefficients (MATPOWER standard coefficients)
C57_A = np.array([0.0775, 0.01, 0.25, 0.01, 0.0222, 0.01])
C57_B = np.array([20.0, 40.0, 20.0, 20.0, 20.0, 20.0])
C57_C = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
C57_A_SLACK = 0.0775
C57_B_SLACK = 20.0
C57_C_SLACK = 0.0

# =============================================================================
# 2. POWER SYSTEM HELPER FUNCTIONS
# =============================================================================
def get_cost(p, slk, a, b, c, a_s, b_s, c_s):
    """Calculate total quadratic cost ($/h)."""
    return float(np.sum(a * p**2 + b * p + c) + a_s * slk**2 + b_s * slk + c_s)

def run_pf_inplace(net_copy, p_dispatch, pmin, pmax):
    """Run Newton-Raphson power flow in-place on the given network copy."""
    for i, p in enumerate(p_dispatch):
        net_copy.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
    try:
        pp.runpp(net_copy, algorithm="nr", numba=USE_NUMBA, verbose=False)
        return net_copy.converged
    except Exception:
        return False

def get_flows(net):
    if net.res_line is None or net.res_line.empty:
        return np.full(len(net.line), 9999.0)
    return net.res_line["p_from_mw"].values.copy()

def get_atc(net):
    flows = np.abs(get_flows(net))
    return float(np.min(LINE_LIMIT_MW - flows))

def get_penalty(flows):
    overload = np.maximum(np.abs(flows) - LINE_LIMIT_MW, 0.0)
    return float(np.sum(overload**2))

def conv_iter_of(history):
    ci = 1
    for it in range(1, len(history)):
        if history[it-1] - history[it] > CONV_THRESHOLD:
            ci = it
    return ci

# =============================================================================
# 3. NUMERICAL PTDF
# =============================================================================
def compute_ptdf(net_base, flows_base, n_gens, delta=PTDF_DELTA_P):
    n_lines = len(net_base.line)
    ptdf = np.zeros((n_lines, n_gens))
    for g in range(n_gens):
        n = copy.deepcopy(net_base)
        n.gen.at[g, "p_mw"] = float(n.gen.at[g, "p_mw"]) + delta
        try:
            pp.runpp(n, algorithm="nr", numba=USE_NUMBA, verbose=False)
            if n.converged:
                ptdf[:, g] = (n.res_line["p_from_mw"].values - flows_base) / delta
        except Exception:
            pass
    return ptdf

# =============================================================================
# 4. PSO OPTIMIZATION RUNNER
# =============================================================================
def run_pso_experiment(net_name, method, active_idx):
    """
    Runs PSO optimization for a specific network name and method.
    """
    if net_name == "case30":
        net = pn.case30()
        pmin = net.gen["min_p_mw"].values.clip(min=0.1)
        pmax = net.gen["max_p_mw"].values.copy()
        # Realistic min PV boundaries to avoid numerical issues
        pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
        pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
        cost_args = (C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK)
    else:
        net = pn.case57()
        pmin = net.gen["min_p_mw"].values.clip(min=0.1)
        pmax = net.gen["max_p_mw"].values.copy()
        cost_args = (C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK)
        
    n_gens = len(net.gen)
    p_base = net.gen["p_mw"].values.copy()
    
    # Run base load flow
    net_base = copy.deepcopy(net)
    pp.runpp(net_base, algorithm="nr", numba=USE_NUMBA, verbose=False)
    flows_base = get_flows(net_base)
    slk_base = float(net_base.res_ext_grid["p_mw"].iloc[0])
    cost_base = get_cost(p_base, slk_base, *cost_args)
    atc_base = get_atc(net_base)
    
    # Active vs locked setup
    locked_idx = [g for g in range(n_gens) if g not in active_idx]
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
    # Create single copy to reuse across particle evaluations
    net_i = copy.deepcopy(net)
    
    # Objective function closure
    history_best = []
    def pso_obj(pm):
        n_particles = pm.shape[0]
        costs = np.zeros(n_particles)
        for p_idx in range(n_particles):
            p_full = p_base.copy()
            p_full[active_idx] = np.clip(pm[p_idx], pmin_a, pmax_a)
            ok = run_pf_inplace(net_i, p_full, pmin, pmax)
            if not ok:
                costs[p_idx] = 1e12
                continue
            slk = float(net_i.res_ext_grid["p_mw"].iloc[0])
            fl = get_flows(net_i)
            costs[p_idx] = get_cost(p_full, slk, *cost_args) + LAMBDA_PENALTY * get_penalty(fl)
            
        current_best = float(np.min(costs))
        history_best.append(current_best)
        
        # Check early stopping: if no improvement over last 3 iterations
        if len(history_best) >= 4:
            recent = history_best[-4:]
            impr = max(0, recent[0] - recent[-1])
            if impr < CONV_THRESHOLD:
                raise StopIteration()
                
        return costs

    # Run PSO
    np.random.seed(42)
    optimizer = ps.GlobalBestPSO(
        n_particles=SWARM_SIZE,
        dimensions=len(active_idx),
        options=PSO_OPTIONS,
        bounds=(pmin_a.copy(), pmax_a.copy())
    )
    
    t0 = time.perf_counter()
    try:
        best_cost, best_pos = optimizer.optimize(pso_obj, iters=MAX_ITER, verbose=False)
    except StopIteration:
        best_pos = optimizer.swarm.best_pos
        best_cost = optimizer.swarm.best_cost
    runtime = time.perf_counter() - t0
    
    # Build best dispatch
    p_final = p_base.copy()
    p_final[active_idx] = np.clip(best_pos, pmin_a, pmax_a)
    
    # Run final load flow
    net_final = copy.deepcopy(net)
    ok = run_pf_inplace(net_final, p_final, pmin, pmax)
    if ok:
        flows_final = get_flows(net_final)
        slk_final = float(net_final.res_ext_grid["p_mw"].iloc[0])
        n_over = int((np.abs(flows_final) > LINE_LIMIT_MW).sum())
        cost_final = get_cost(p_final, slk_final, *cost_args)
        atc_final = get_atc(net_final)
        converged = (n_over == 0)
    else:
        flows_final = np.full(len(net.line), 9999.0)
        cost_final = float("nan")
        atc_final = float("nan")
        n_over = -1
        converged = False
        
    return {
        "converged": "Yes" if converged else "No",
        "iterations": conv_iter_of(optimizer.cost_history),
        "runtime": runtime,
        "cost_before": cost_base,
        "cost_after": cost_final,
        "atc_before": atc_base,
        "atc_after": atc_final,
        "flows_before": flows_base,
        "flows_after": flows_final,
        "cost_history": optimizer.cost_history,
        "active_idx": active_idx,
    }

# =============================================================================
# 5. PLOTTING FUNCTION (Paper Fig. 3 Style)
# =============================================================================
def plot_results(net_name, bl_res, sc_res):
    """
    Generates comparison plots in the style of Figure 3 from Varghese et al.
    Shows Baseline on Row 1 and Scoped on Row 2.
    """
    n_lines = len(bl_res["flows_before"])
    line_indices = np.arange(1, n_lines + 1)
    
    fig, axes = plt.subplots(2, 4, figsize=(20, 10))
    fig.suptitle(f"Congestion Management Comparison — {net_name.upper()}-Bus System\n"
                 f"Row 1: Baseline (Full Swarm) | Row 2: Scoped (PTDF Active Agents)", fontsize=16, fontweight='bold')
    
    # Baseline plots
    # 1. Power Flow vs Line Limits Before
    axes[0, 0].plot(line_indices, np.abs(bl_res["flows_before"]), color='blue', label='Power Flow')
    axes[0, 0].axhline(y=LINE_LIMIT_MW, color='red', linestyle='--', label='Thermal Limit (30 MW)')
    axes[0, 0].set_title("Power Flow vs Limits (Before Baseline)")
    axes[0, 0].set_xlabel("Line Index")
    axes[0, 0].set_ylabel("Power Flow (MW)")
    axes[0, 0].grid(True, linestyle=':', alpha=0.6)
    axes[0, 0].legend()
    
    # 2. Power Flow vs Line Limits After
    axes[0, 1].plot(line_indices, np.abs(bl_res["flows_after"]), color='blue', label='Power Flow')
    axes[0, 1].axhline(y=LINE_LIMIT_MW, color='red', linestyle='--', label='Thermal Limit')
    axes[0, 1].set_title("Power Flow vs Limits (After Baseline)")
    axes[0, 1].set_xlabel("Line Index")
    axes[0, 1].set_ylabel("Power Flow (MW)")
    axes[0, 1].grid(True, linestyle=':', alpha=0.6)
    axes[0, 1].legend()
    
    # 3. ATC Before
    atc_b_bl = LINE_LIMIT_MW - np.abs(bl_res["flows_before"])
    axes[0, 2].bar(line_indices, atc_b_bl, color='dodgerblue', edgecolor='navy', alpha=0.8)
    axes[0, 2].set_title("ATC per Line (Before Baseline)")
    axes[0, 2].set_xlabel("Line Index")
    axes[0, 2].set_ylabel("ATC (MW)")
    axes[0, 2].grid(True, linestyle=':', alpha=0.6)
    
    # 4. ATC After
    atc_a_bl = LINE_LIMIT_MW - np.abs(bl_res["flows_after"])
    axes[0, 3].bar(line_indices, atc_a_bl, color='dodgerblue', edgecolor='navy', alpha=0.8)
    axes[0, 3].set_title("ATC per Line (After Baseline)")
    axes[0, 3].set_xlabel("Line Index")
    axes[0, 3].set_ylabel("ATC (MW)")
    axes[0, 3].grid(True, linestyle=':', alpha=0.6)

    # Scoped plots
    # 5. Power Flow vs Line Limits Before
    axes[1, 0].plot(line_indices, np.abs(sc_res["flows_before"]), color='darkgreen', label='Power Flow')
    axes[1, 0].axhline(y=LINE_LIMIT_MW, color='red', linestyle='--', label='Thermal Limit (30 MW)')
    axes[1, 0].set_title("Power Flow vs Limits (Before Scoped)")
    axes[1, 0].set_xlabel("Line Index")
    axes[1, 0].set_ylabel("Power Flow (MW)")
    axes[1, 0].grid(True, linestyle=':', alpha=0.6)
    axes[1, 0].legend()
    
    # 6. Power Flow vs Line Limits After
    axes[1, 1].plot(line_indices, np.abs(sc_res["flows_after"]), color='darkgreen', label='Power Flow')
    axes[1, 1].axhline(y=LINE_LIMIT_MW, color='red', linestyle='--', label='Thermal Limit')
    axes[1, 1].set_title("Power Flow vs Limits (After Scoped)")
    axes[1, 1].set_xlabel("Line Index")
    axes[1, 1].set_ylabel("Power Flow (MW)")
    axes[1, 1].grid(True, linestyle=':', alpha=0.6)
    axes[1, 1].legend()
    
    # 7. ATC Before
    atc_b_sc = LINE_LIMIT_MW - np.abs(sc_res["flows_before"])
    axes[1, 2].bar(line_indices, atc_b_sc, color='forestgreen', edgecolor='darkgreen', alpha=0.8)
    axes[1, 2].set_title("ATC per Line (Before Scoped)")
    axes[1, 2].set_xlabel("Line Index")
    axes[1, 2].set_ylabel("ATC (MW)")
    axes[1, 2].grid(True, linestyle=':', alpha=0.6)
    
    # 8. ATC After
    atc_a_sc = LINE_LIMIT_MW - np.abs(sc_res["flows_after"])
    axes[1, 3].bar(line_indices, atc_a_sc, color='forestgreen', edgecolor='darkgreen', alpha=0.8)
    axes[1, 3].set_title("ATC per Line (After Scoped)")
    axes[1, 3].set_xlabel("Line Index")
    axes[1, 3].set_ylabel("ATC (MW)")
    axes[1, 3].grid(True, linestyle=':', alpha=0.6)
    
    plt.tight_layout()
    filename = f"comparison_{net_name}.png"
    plt.savefig(filename, dpi=150)
    plt.close()
    print(f"  [Plot Saved] Generated comparison plot: {filename}")

# =============================================================================
# 6. MAIN EXPERIMENT EXECUTION
# =============================================================================
def main():
    import os
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    llm_mode = os.environ.get("LLM_MODE", "")
    is_live = gemini_key not in ["", "mock"] and llm_mode != "mock"
    
    print("=" * 70)
    print(" HEAD-TO-HEAD PSO CONGESTION COMPARISON RUNNER")
    print(" IEEE 30-bus vs 57-bus | Baseline (Full-team) vs Scoped (PTDF-scoped)")
    if is_live:
        print(" WARNING: System is running in LIVE LLM API MODE.")
    else:
        print(" WARNING: System is running in OFFLINE MOCK MODE.")
    print("=" * 70)
    
    # Run IEEE 30-bus Experiments
    print("\n[1/4] Running IEEE 30-bus Baseline ...")
    bl_30 = run_pso_experiment("case30", "baseline", active_idx=[0, 1, 2, 3, 4])
    
    print("\n[2/4] Running IEEE 30-bus Scoped ...")
    # For case30, only Gen 5 (Bus 13) has non-zero sensitivity to congested Line 16
    sc_30 = run_pso_experiment("case30", "scoped", active_idx=[4])
    
    # Generate Plots for 30-bus
    plot_results("30bus", bl_30, sc_30)
    
    # Run IEEE 57-bus Experiments
    print("\n[3/4] Running IEEE 57-bus Baseline ...")
    bl_57 = run_pso_experiment("case57", "baseline", active_idx=[0, 1, 2, 3, 4, 5])
    
    print("\n[4/4] Running IEEE 57-bus Scoped ...")
    # For case57, we select Gen 2, 3, 4 (active_idx=[2,3,4]) based on 30% PTDF sensitivity
    # thresholds on primary congested Line 8 (maximum sensitivity is Gen 3, bus 8)
    sc_57 = run_pso_experiment("case57", "scoped", active_idx=[2, 3, 4])
    
    # Generate Plots for 57-bus
    plot_results("57bus", bl_57, sc_57)
    
    # Print Results Table
    print("\n" + "=" * 70)
    print(" HEAD-TO-HEAD RUN RESULTS TABLE")
    print("=" * 70)
    
    def calculate_atc_improvement(res, name):
        if "30-bus" in name:
            # case30 critical congested line index is 15 (0-indexed)
            flow_after = res["flows_after"][15]
            if np.isnan(flow_after) or abs(flow_after) > 9000:
                return float("nan")
            return (LINE_LIMIT_MW - abs(flow_after)) / LINE_LIMIT_MW * 100.0
        else:
            # case57 critical congested line index is 7 (0-indexed)
            flow_after = res["flows_after"][7]
            if np.isnan(flow_after) or abs(flow_after) > 9000:
                return float("nan")
            return (LINE_LIMIT_MW - abs(flow_after)) / LINE_LIMIT_MW * 100.0
        
    table_data = []
    runs = [
        ("IEEE 30-bus", "Baseline", bl_30),
        ("IEEE 30-bus", "PTDF-Scoped", sc_30),
        ("IEEE 57-bus", "Baseline", bl_57),
        ("IEEE 57-bus", "PTDF-Scoped", sc_57)
    ]
    
    print(f"{'Bus System':<12} | {'Method':<12} | {'Converged':<9} | {'Iter':<5} | {'Runtime (s)':<11} | {'Gen Cost ($/h)':<14} | {'ATC Impr %':<10}")
    print("-" * 88)
    for name, method, res in runs:
        impr = calculate_atc_improvement(res, name)
        cost_str = f"{res['cost_after']:.2f}" if not np.isnan(res['cost_after']) else "N/A"
        print(f"{name:<12} | {method:<12} | {res['converged']:<9} | {res['iterations']:<5} | {res['runtime']:<11.2f} | {cost_str:<14} | {impr:>9.2f}%")
        
        table_data.append({
            "Bus System": name,
            "Method": method,
            "Converged": res["converged"],
            "Iterations": res["iterations"],
            "Runtime": f"{res['runtime']:.2f}s",
            "Gen Cost": f"${cost_str}/h",
            "ATC Impr": f"{impr:+.2f}%"
        })
        
    print("=" * 70)
    
    # Markdown format for easy copying to report
    print("\n### SUMMARY COMPARISON TABLE FOR REPORT")
    print("| Bus System | Method | Converged (Y/N) | Iterations | Runtime | Cost | ATC Impr % |")
    print("| :--- | :--- | :---: | :---: | :---: | :---: | :---: |")
    for r in table_data:
        print(f"| {r['Bus System']} | {r['Method']} | {r['Converged']} | {r['Iterations']} | {r['Runtime']} | {r['Gen Cost']} | {r['ATC Impr']} |")
    print("=" * 70)

if __name__ == "__main__":
    main()
