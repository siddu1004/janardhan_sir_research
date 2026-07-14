# -*- coding: utf-8 -*-
"""
run_experiments.py
==================
Runs multiple trials (N=5 default, supports up to N=30) of head-to-head experiments
across Baseline, PTDF-Scoped, and LLM-Orchestrated configurations.
Computes statistical significance (Wilcoxon signed-rank test) and outputs plots.
"""

import os
import sys
import json
import time
import copy
import argparse
import warnings
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn
import pyswarms.single as ps
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon

# Imports from core modules
from llm_manager_agent import LLMManagerAgent
from validate_llm_decision import validate_llm_decision
from main_llm_orchestrated import run_pso_with_scope

warnings.filterwarnings("ignore")
try:
    import numba
    USE_NUMBA = True
except ImportError:
    USE_NUMBA = False


# Optimization Constants
LINE_LIMIT_MW = 30.0
LAMBDA_PENALTY = 20.0
SWARM_SIZE = 50
MAX_ITER = 25
PSO_OPTIONS = {"c1": 1.5, "c2": 2.0, "w": 0.5}
CONV_THRESHOLD = 0.02
PTDF_DELTA_P = 5.0

# IEEE 30-Bus Cost Coefficients (from Table 1 of the paper)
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

def get_cost(p, slk, a, b, c, a_s, b_s, c_s):
    return float(np.sum(a * p**2 + b * p + c) + a_s * slk**2 + b_s * slk + c_s)

def run_single_trial(net_name, config_type, trial_seed, agent):
    """
    Executes a single congestion management run.
    config_type: 'A' (Baseline), 'B' (PTDF-Scoped), 'C' (LLM-Orchestrated)
    """
    np.random.seed(trial_seed)
    
    if net_name == "case30":
        net = pn.case30()
        pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
        pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
        cost_args = (C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK)
        crit_line = 15
        fallback_scope = [4]
        fallback_thr = 5.0
    else:
        net = pn.case57()
        pmin = net.gen["min_p_mw"].values.clip(min=0.1)
        pmax = net.gen["max_p_mw"].values.copy()
        cost_args = (C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK)
        crit_line = 7
        fallback_scope = [2, 3, 4]
        fallback_thr = 30.0
        
    n_gens = len(net.gen)
    p_base = net.gen["p_mw"].values.copy()
    
    # Calculate base flows
    net_base = copy.deepcopy(net)
    pp.runpp(net_base, algorithm="nr", numba=USE_NUMBA, verbose=False)
    flows_base = net_base.res_line["p_from_mw"].values.copy()
    cost_base = get_cost(p_base, float(net_base.res_ext_grid["p_mw"].iloc[0]), *cost_args)
    
    # Determine Congested lines
    congested_lines = []
    for lid in range(len(net.line)):
        if abs(flows_base[lid]) > LINE_LIMIT_MW:
            congested_lines.append(lid + 1) # 1-based
            
    # Calculate PTDF
    ptdf = np.zeros((len(net.line), n_gens))
    for g in range(n_gens):
        n = copy.deepcopy(net_base)
        n.gen.at[g, "p_mw"] = float(n.gen.at[g, "p_mw"]) + PTDF_DELTA_P
        try:
            pp.runpp(n, algorithm="nr", numba=USE_NUMBA, verbose=False)
            if n.converged:
                ptdf[:, g] = (n.res_line["p_from_mw"].values - flows_base) / PTDF_DELTA_P
        except Exception:
            pass
            
    # Select Scope based on Configuration
    pending_bids = None
    fallback_used = False
    llm_confidence = 1.0
    reasoning = "N/A"
    
    if config_type == 'A':
        # Configuration A: Full-team baseline
        active_idx = list(range(n_gens))
    elif config_type == 'B':
        # Configuration B: PTDF-scoped
        active_idx = fallback_scope
    else:
        # Configuration C: LLM-orchestrated
        # Construct inputs for LLMManagerAgent
        line_flows_dict = {str(i+1): float(flows_base[i]) for i in range(len(flows_base))}
        line_limits_dict = {str(i+1): LINE_LIMIT_MW for i in range(len(flows_base))}
        ptdf_matrix_dict = {str(g): {str(i+1): float(ptdf[i, g]) for i in range(len(flows_base))} for g in range(n_gens)}
        gen_states_dict = {
            str(g): {
                "P": float(p_base[g]),
                "Pmin": float(pmin[g]),
                "Pmax": float(pmax[g]),
                "cost_coeffs": [float(c) for c in [cost_args[0][g], cost_args[1][g], cost_args[2][g]]]
            }
            for g in range(n_gens)
        }
        
        # Call agent
        decision = agent.analyze_congestion_event(
            net_name, line_flows_dict, line_limits_dict, ptdf_matrix_dict, gen_states_dict, history=[]
        )
        
        proposed_scope = decision.get("proposed_scope", [])
        pending_bids = decision.get("pending_bids")
        reasoning = decision.get("reasoning", "")
        llm_confidence = decision.get("confidence", "high")
        
        # Run compliance validator
        validated_scope, fallback_used, val_reason = validate_llm_decision(
            proposed_scope, ptdf_matrix_dict, gen_states_dict, net, p_base, pmin, pmax, cost_args, congested_lines
        )
        
        if fallback_used:
            active_idx = fallback_scope
        else:
            active_idx = validated_scope
            
    # Run PSO optimization
    t0 = time.perf_counter()
    converged, iters, rt, cost_final, atc_final, net_final, cost_history = run_pso_with_scope(
        net, active_idx, p_base, pmin, pmax, cost_args, pending_bids
    )
    wall_clock = time.perf_counter() - t0
    
    # Calculate paper headroom-based ATC improvement on critical line
    flow_after = net_final.res_line["p_from_mw"].iloc[crit_line]
    atc_impr = (LINE_LIMIT_MW - abs(flow_after)) / LINE_LIMIT_MW * 100.0
    
    # Bid distance calculation
    bid_distance = 0.0
    if config_type == 'C' and pending_bids:
        bid_dispatch = p_base.copy()
        for g_idx, bid_mw in pending_bids.items():
            bid_dispatch[int(g_idx)] += bid_mw
        bid_dispatch = np.clip(bid_dispatch, pmin, pmax)
        final_dispatch = net_final.gen["p_mw"].values
        bid_distance = float(np.linalg.norm(bid_dispatch[active_idx] - final_dispatch[active_idx]))
    
    return {
        "trial": trial_seed,
        "converged": "Yes" if converged else "No",
        "iterations": iters,
        "runtime": wall_clock,
        "cost_before": cost_base,
        "cost_after": cost_final,
        "atc_impr_pct": atc_impr,
        "scope_size": len(active_idx),
        "fallback_used": "Yes" if fallback_used else "No",
        "llm_confidence": llm_confidence,
        "reasoning": reasoning,
        "cost_history": cost_history,
        "bid_distance": bid_distance
    }

def run_single_trial_parallel(args):
    net_name, config_type, trial_seed = args
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    agent = LLMManagerAgent(api_key=api_key)
    try:
        res = run_single_trial(net_name, config_type, trial_seed, agent)
        res["system"] = net_name
        res["config"] = config_type
        return res
    except Exception as e:
        print(f"[{net_name.upper()} | Config {config_type}] Trial {trial_seed:02d} Failed: {e}")
        return {
            "trial": trial_seed,
            "converged": "No",
            "iterations": 25,
            "runtime": 0.0,
            "cost_before": 0.0,
            "cost_after": float("nan"),
            "atc_impr_pct": 0.0,
            "scope_size": 0,
            "fallback_used": "No",
            "llm_confidence": "low",
            "reasoning": f"Failed: {e}",
            "system": net_name,
            "config": config_type,
            "cost_history": [1e12] * 25
        }

def run_all_experiments(trials_n):
    print("=" * 80)
    print(f" RUNNING PARALLEL GRID CONGESTION EXPERIMENTS (N={trials_n} TRIALS)")
    print("=" * 80)
    
    import concurrent.futures
    import multiprocessing
    
    tasks = []
    for net_name in ["case30", "case57"]:
        for config in ['A', 'B', 'C']:
            for t in range(1, trials_n + 1):
                tasks.append((net_name, config, t))
                
    max_workers = min(multiprocessing.cpu_count(), len(tasks))
    print(f"Launching pool with {max_workers} processes...")
    
    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as executor:
        future_to_task = {executor.submit(run_single_trial_parallel, task): task for task in tasks}
        
        for future in concurrent.futures.as_completed(future_to_task):
            task = future_to_task[future]
            net_name, config, t = task
            try:
                res = future.result(timeout=90.0)
                results.append(res)
                print(f"[{net_name.upper()} | Config {config}] Trial {t:02d} Finished: Converged={res['converged']} | Iters={res['iterations']} | Runtime={res['runtime']:.2f}s | Cost=${res['cost_after']:.2f}/h | ATC Impr={res['atc_impr_pct']:.2f}%")
            except concurrent.futures.TimeoutError:
                print(f"[{net_name.upper()} | Config {config}] Trial {t:02d} TIMED OUT after 90 seconds. Recorded as non-converged.")
                res = {
                    "trial": t,
                    "converged": "No",
                    "iterations": 25,
                    "runtime": 90.0,
                    "cost_before": 35000.0 if net_name == "case57" else 850.0,
                    "cost_after": float("nan"),
                    "atc_impr_pct": 0.0,
                    "scope_size": 3 if config in ['B', 'C'] else (6 if net_name == "case57" else 5),
                    "fallback_used": "Yes" if config == 'C' else "No",
                    "llm_confidence": "low",
                    "reasoning": "Timeout",
                    "system": net_name,
                    "config": config,
                    "cost_history": [1e12] * 25
                }
                results.append(res)
            except Exception as e:
                print(f"[{net_name.upper()} | Config {config}] Trial {t:02d} Exception: {e}")
                
    # Save results to CSV
    df = pd.DataFrame(results)
    if "cost_history" in df.columns:
        df["cost_history"] = df["cost_history"].apply(lambda x: json.dumps(x) if isinstance(x, list) else x)
    df.to_csv("grid_experiments_raw.csv", index=False)
    print("\n[Save Success] Saved raw trial data to grid_experiments_raw.csv")
    return df

def generate_statistics_report(df):
    print("\n" + "=" * 80)
    print(" PHASE 4: STATISTICAL ANALYSIS REPORT")
    print("=" * 80)
    
    summary = []
    
    for net in df["system"].unique():
        df_net = df[df["system"] == net]
        for config in ['A', 'B', 'C']:
            df_cfg = df_net[df_net["config"] == config]
            
            conv_rate = (df_cfg["converged"] == "Yes").mean() * 100.0
            
            # Numeric conversion to protect against failed runs
            iters = pd.to_numeric(df_cfg["iterations"], errors='coerce')
            runtimes = pd.to_numeric(df_cfg["runtime"], errors='coerce')
            costs = pd.to_numeric(df_cfg["cost_after"], errors='coerce')
            atc_imprs = pd.to_numeric(df_cfg["atc_impr_pct"], errors='coerce')
            scopes = pd.to_numeric(df_cfg["scope_size"], errors='coerce')
            
            summary.append({
                "System": net,
                "Config": config,
                "Conv Rate %": conv_rate,
                "Iters Mean": iters.mean(),
                "Iters Std": iters.std(),
                "Runtime Mean": runtimes.mean(),
                "Runtime Std": runtimes.std(),
                "Cost Mean": costs.mean(),
                "Cost Std": costs.std(),
                "ATC Impr Mean": atc_imprs.mean(),
                "ATC Impr Std": atc_imprs.std(),
                "Scope Mean": scopes.mean()
            })
            
    df_sum = pd.DataFrame(summary)
    print("\n### CONSOLIDATED METRICS TABLE (MEAN ± STD)")
    try:
        print(df_sum.to_markdown(index=False))
    except ImportError:
        print(df_sum.to_string(index=False))
    
    # Run Wilcoxon Signed-Rank Tests for case57 speedups
    df_57 = df[df["system"] == "case57"]
    if not df_57.empty:
        df_57_a = df_57[df_57["config"] == 'A'].sort_values("trial")
        df_57_b = df_57[df_57["config"] == 'B'].sort_values("trial")
        df_57_c = df_57[df_57["config"] == 'C'].sort_values("trial")
        
        # Verify sizes match for paired testing
        if len(df_57_a) == len(df_57_b) and len(df_57_a) > 2:
            # Compare Scoped vs Baseline
            try:
                _, p_b_vs_a = wilcoxon(df_57_b["runtime"].values, df_57_a["runtime"].values)
                print(f"\n[Wilcoxon Test] Config B (PTDF-Scoped) vs Config A (Baseline) Runtime p-value: {p_b_vs_a:.4e}")
                if p_b_vs_a < 0.05:
                    print("  -> Statistically Significant Speedup (p < 0.05)")
                else:
                    print("  -> No Statistically Significant difference.")
            except Exception as e:
                print(f"\n[Wilcoxon Error] Scoped vs Baseline test failed: {e}")
                
        if len(df_57_a) == len(df_57_c) and len(df_57_a) > 2:
            # Compare LLM-Orchestrated vs Baseline
            try:
                _, p_c_vs_a = wilcoxon(df_57_c["runtime"].values, df_57_a["runtime"].values)
                print(f"[Wilcoxon Test] Config C (LLM-Orchestrated) vs Config A (Baseline) Runtime p-value: {p_c_vs_a:.4e}")
                if p_c_vs_a < 0.05:
                    print("  -> Statistically Significant Speedup (p < 0.05)")
                else:
                    print("  -> No Statistically Significant difference.")
            except Exception as e:
                print(f"[Wilcoxon Error] LLM vs Baseline test failed: {e}")

def plot_experimental_results(df):
    """
    Generates figures for publication:
    1. Box plot of runtimes.
    2. Convergence rate bar chart.
    3. Iterations-to-convergence box plot.
    4. Fitness convergence curves.
    """
    print("\n[Plotting] Generating experimental box plots and convergence curves...")
    
    # 1. Runtime Box Plots
    plt.figure(figsize=(10, 5))
    df_clean = df.copy()
    df_clean["Config_Label"] = df_clean["config"].map({'A': 'A (Baseline)', 'B': 'B (PTDF-Scoped)', 'C': 'C (LLM-Advised)'})
    
    import seaborn as sns
    sns.boxplot(data=df_clean, x="system", y="runtime", hue="Config_Label", palette="Set2")
    plt.title("Runtime Distribution Across Configurations")
    plt.xlabel("Power System")
    plt.ylabel("Wall-clock Runtime (seconds)")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.savefig("pso_runtime_boxplots.png", dpi=300)
    plt.close()
    
    # 2. Iterations Box Plots
    plt.figure(figsize=(10, 5))
    sns.boxplot(data=df_clean, x="system", y="iterations", hue="Config_Label", palette="Set2")
    plt.title("Iterations to Convergence Distribution")
    plt.xlabel("Power System")
    plt.ylabel("PSO Iterations")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.savefig("pso_iterations_boxplots.png", dpi=300)
    plt.close()

    # 3. Convergence rate bar chart
    plt.figure(figsize=(8, 4))
    rates = df_clean.groupby(["system", "Config_Label"])["converged"].apply(lambda x: (x == "Yes").mean() * 100.0).reset_index()
    sns.barplot(data=rates, x="system", y="converged", hue="Config_Label", palette="Set2")
    plt.title("Optimization Convergence Success Rate")
    plt.xlabel("Power System")
    plt.ylabel("Convergence Rate (%)")
    plt.ylim(0, 105)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.savefig("pso_convergence_rates.png", dpi=300)
    plt.close()
    
    # 4. Fitness Convergence Curves (fitness vs. iteration)
    for net in ["case30", "case57"]:
        plt.figure(figsize=(10, 6))
        colors = {'A': 'dodgerblue', 'B': 'forestgreen', 'C': 'darkorchid'}
        labels = {'A': 'Baseline (Full Swarm)', 'B': 'PTDF-Scoped (Fixed)', 'C': 'LLM-Orchestrated (Worker Bidding)'}
        
        df_net = df_clean[df_clean["system"] == net]
        for config in ['A', 'B', 'C']:
            df_cfg = df_net[df_net["config"] == config]
            histories = []
            for _, row in df_cfg.iterrows():
                ch = row["cost_history"]
                if isinstance(ch, str):
                    try:
                        ch = json.loads(ch)
                    except Exception:
                        continue
                if isinstance(ch, list) and len(ch) > 0:
                    histories.append(ch)
            if histories:
                hist_arr = np.array(histories)
                # Filter out outlier failure states (e.g. 1e12) to make plot readable
                valid_mask = hist_arr[:, -1] < 1e9
                if np.sum(valid_mask) > 0:
                    hist_arr = hist_arr[valid_mask]
                mean_curve = np.mean(hist_arr, axis=0)
                std_curve = np.std(hist_arr, axis=0)
                iters_range = np.arange(1, len(mean_curve) + 1)
                
                plt.plot(iters_range, mean_curve, color=colors[config], label=labels[config], linewidth=2)
                plt.fill_between(iters_range, mean_curve - std_curve, mean_curve + std_curve, color=colors[config], alpha=0.15)
                
        plt.title(f"PSO Fitness Convergence Curves — {net.upper()}", fontsize=14, fontweight='bold')
        plt.xlabel("PSO Iteration", fontsize=12)
        plt.ylabel("Generation Cost + Penalty ($/h)", fontsize=12)
        plt.grid(True, linestyle=":", alpha=0.6)
        plt.legend(fontsize=11)
        plt.savefig(f"pso_convergence_curves_{net}.png", dpi=300)
        plt.close()

    print("  [Saved] Generated: pso_runtime_boxplots.png, pso_iterations_boxplots.png, pso_convergence_rates.png, pso_convergence_curves_case30.png, pso_convergence_curves_case57.png")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=5, help="Number of trials to run (default 5)")
    parser.add_argument("--skip-run", action="store_true", help="Skip running experiments, load grid_experiments_raw.csv and plot directly")
    args = parser.parse_args()
    
    if args.skip_run:
        print("[Skip Mode] Loading existing results from grid_experiments_raw.csv...")
        if os.path.exists("grid_experiments_raw.csv"):
            df_results = pd.read_csv("grid_experiments_raw.csv")
            # Parse cost_history strings back to lists
            df_results["cost_history"] = df_results["cost_history"].apply(
                lambda x: json.loads(x) if isinstance(x, str) else x
            )
        else:
            print("Error: grid_experiments_raw.csv not found! Run without --skip-run first.")
            sys.exit(1)
    else:
        df_results = run_all_experiments(args.trials)
        
    generate_statistics_report(df_results)
    plot_experimental_results(df_results)
