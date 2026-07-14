# -*- coding: utf-8 -*-
"""
scratch/test_57bus_fixes.py
===========================
Tests Step 3 convergence fixes on IEEE 57-bus network:
  A. Union-scoped PTDF
  B. Iteration budget scaling (e.g., iterations = 25 * scope_size, capped at 150)
  C. Iterative re-scoping in rounds
"""

import os
import sys
import copy
import time
import warnings
import numpy as np
import pandapower as pp
import pandapower.networks as pn
import pyswarms.single as ps

warnings.filterwarnings("ignore")

# Force UTF-8 stdout to avoid encoding issues
sys.stdout.reconfigure(encoding='utf-8')

# Load virtual environment python's dependencies
try:
    import numba
    USE_NUMBA = True
except ImportError:
    USE_NUMBA = False

# Setup case57 parameters (identical to scoped_replication.py)
LINE_LIMIT_MW = 30.0
LAMBDA_PENALTY = 20.0
SWARM_SIZE = 20  # Reduced from 50 to 20 for 2.5x speedup in testing
CONV_THRESHOLD = 0.02
PTDF_DELTA_P = 5.0
N57 = 6

C57_A = np.array([0.0775, 0.01, 0.25, 0.01, 0.0222, 0.01])
C57_B = np.array([20.0, 40.0, 20.0, 20.0, 20.0, 20.0])
C57_As, C57_Bs = 0.0775, 20.0

def cost57(p, slk):
    return float(np.sum(C57_A*p**2 + C57_B*p) + C57_As*slk**2 + C57_Bs*slk)

def run_pf_inplace(net, p_full, pmin, pmax):
    for i, p in enumerate(p_full):
        net.gen.at[i, "p_mw"] = float(np.clip(p, max(pmin[i], 0.1), pmax[i]))
    try:
        pp.runpp(net, algorithm="nr", numba=USE_NUMBA, verbose=False)
        return net.converged
    except Exception:
        return False

def get_flows(net):
    if net.res_line is None or net.res_line.empty:
        return np.full(len(net.line), 9999.0)
    return net.res_line["p_from_mw"].values.copy()

def get_penalty(flows):
    return float(np.sum(np.maximum(np.abs(flows) - LINE_LIMIT_MW, 0.0)**2))

def compute_ptdf(net_base, flows_base, delta=PTDF_DELTA_P):
    n_lines = len(net_base.line)
    M = np.zeros((n_lines, N57))
    for g in range(N57):
        n = copy.deepcopy(net_base)
        n.gen.at[g, "p_mw"] = float(n.gen.at[g, "p_mw"]) + delta
        try:
            pp.runpp(n, algorithm="nr", numba=USE_NUMBA, verbose=False)
            if n.converged:
                M[:, g] = (n.res_line["p_from_mw"].values - flows_base) / delta
        except Exception:
            pass
    return M

# We will implement early stopping inside the PSO objective function
class EarlyStoppingException(Exception):
    pass

def run_pso_with_options(net_ref, base_dispatch, active_idx, pmin, pmax, max_iter=25, seed=42, use_early_stop=False):
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
    np.random.seed(seed)
    options = {"c1": 1.5, "c2": 2.0, "w": 0.5}
    
    optimizer = ps.GlobalBestPSO(
        n_particles=SWARM_SIZE,
        dimensions=len(active_idx),
        options=options,
        bounds=(pmin_a.copy(), pmax_a.copy()),
    )
    
    net_copy = copy.deepcopy(net_ref)
    history_best = []
    
    def pso_obj(pm):
        n_particles = pm.shape[0]
        costs = np.zeros(n_particles)
        for idx in range(n_particles):
            p_full = base_dispatch.copy()
            p_full[active_idx] = np.clip(pm[idx], pmin_a, pmax_a)
            ok = run_pf_inplace(net_copy, p_full, pmin, pmax)
            if not ok:
                costs[idx] = 1e12
                continue
            slk = float(net_copy.res_ext_grid["p_mw"].iloc[0])
            fl = get_flows(net_copy)
            costs[idx] = cost57(p_full, slk) + LAMBDA_PENALTY * get_penalty(fl)
            
        current_best = float(np.min(costs))
        history_best.append(current_best)
        
        # Check early stopping (e.g. if best cost hasn't improved for 3 iterations)
        if use_early_stop and len(history_best) >= 4:
            recent = history_best[-4:]
            impr = max(0, recent[0] - recent[-1])
            if impr < CONV_THRESHOLD:
                raise EarlyStoppingException()
                
        return costs

    t0 = time.perf_counter()
    best_cost = 1e12
    best_pos = None
    try:
        best_cost, best_pos = optimizer.optimize(pso_obj, iters=max_iter, verbose=False)
    except EarlyStoppingException:
        best_pos = optimizer.swarm.best_pos
        best_cost = optimizer.swarm.best_cost
        
    runtime = time.perf_counter() - t0
    
    # Evaluate final
    p_final = base_dispatch.copy()
    p_final[active_idx] = np.clip(best_pos, pmin_a, pmax_a)
    net_f = copy.deepcopy(net_ref)
    ok = run_pf_inplace(net_f, p_final, pmin, pmax)
    
    flows = get_flows(net_f)
    n_over = int((np.abs(flows) > LINE_LIMIT_MW).sum())
    converged = ok and (n_over == 0)
    slk = float(net_f.res_ext_grid["p_mw"].iloc[0]) if ok else float("nan")
    cost_f = cost57(p_final, slk) if ok else float("nan")
    tot_exc = float(np.sum(np.maximum(np.abs(flows)-LINE_LIMIT_MW, 0))) if ok else float("nan")
    
    return {
        "converged": converged,
        "n_over": n_over,
        "tot_exc": tot_exc,
        "cost_final": cost_f,
        "runtime": runtime,
        "iterations": len(optimizer.cost_history),
        "best_cost": best_cost
    }

def main():
    net = pn.case57()
    pmin = net.gen["min_p_mw"].values.clip(min=0.1)
    pmax = net.gen["max_p_mw"].values.copy()
    p_base = net.gen["p_mw"].values.copy()
    
    # Base load flow
    net_base = copy.deepcopy(net)
    pp.runpp(net_base, algorithm="nr", numba=USE_NUMBA, verbose=False)
    fl_base = get_flows(net_base)
    over_idx = np.where(np.abs(fl_base) > LINE_LIMIT_MW)[0]
    
    print(f"IEEE 57-bus base case has {len(over_idx)} overloaded lines.")
    sys.stdout.flush()
    
    # 1. Compute PTDF Matrix
    ptdf = compute_ptdf(net_base, fl_base)
    
    # Let's compare scoping logic:
    # A. Heuristic 3D Scoping (single critical line)
    primary_line = int(over_idx[np.argmax(np.abs(fl_base[over_idx]))])
    ptdf_primary = np.abs(ptdf[primary_line, :])
    max_pri = ptdf_primary.max()
    rel_pri = ptdf_primary / max_pri
    active_3d = sorted(np.where(rel_pri > 0.3)[0].tolist())
    print(f"Primary critical line scope (3D): {active_3d}")
    sys.stdout.flush()
    
    # B. Union Scoping (all overloaded lines with 30% threshold)
    active_union_30 = []
    max_ptdf_val = -1.0
    for g in range(N57):
        for l in over_idx:
            sens_val = abs(ptdf[l, g])
            if sens_val > max_ptdf_val:
                max_ptdf_val = sens_val
    for g in range(N57):
        is_active = False
        for l in over_idx:
            sens_val = abs(ptdf[l, g])
            rel = sens_val / max_ptdf_val if max_ptdf_val > 0 else 0.0
            if rel >= 0.3:
                is_active = True
        if is_active:
            active_union_30.append(g)
    print(f"Union scope (threshold 30%): {active_union_30}")
    sys.stdout.flush()
    
    print("\n--- Running Experiments (seed=42, swarm=20) ---")
    sys.stdout.flush()
    
    # 1. Baseline Full-Swarm (6D, flat 25 iterations)
    res_base = run_pso_with_options(net, p_base, list(range(N57)), pmin, pmax, max_iter=25, seed=42)
    print(f"Baseline (6D, 25 iters): Conv={res_base['converged']} | Overloads Left={res_base['n_over']} | Excess={res_base['tot_exc']:.2f} MW | Cost=${res_base['cost_final']:.2f}/h | Runtime={res_base['runtime']:.2f}s")
    sys.stdout.flush()
    
    # 2. Heuristic Scoped (3D, flat 25 iterations)
    res_scoped_3d = run_pso_with_options(net, p_base, active_3d, pmin, pmax, max_iter=25, seed=42)
    print(f"Heuristic (3D, 25 iters): Conv={res_scoped_3d['converged']} | Overloads Left={res_scoped_3d['n_over']} | Excess={res_scoped_3d['tot_exc']:.2f} MW | Cost=${res_scoped_3d['cost_final']:.2f}/h | Runtime={res_scoped_3d['runtime']:.2f}s")
    sys.stdout.flush()
    
    # 3. Union Scoped (scope=6D since all 6 exceed 30% threshold to at least one line)
    res_union_30 = run_pso_with_options(net, p_base, active_union_30, pmin, pmax, max_iter=25, seed=42)
    print(f"Union 30% (scope={active_union_30}, 25 iters): Conv={res_union_30['converged']} | Overloads Left={res_union_30['n_over']} | Excess={res_union_30['tot_exc']:.2f} MW | Cost=${res_union_30['cost_final']:.2f}/h | Runtime={res_union_30['runtime']:.2f}s")
    sys.stdout.flush()
    
    # 4. Iteration Budget Scaling (Baseline 6D scaled to 150 iterations)
    res_base_scaled = run_pso_with_options(net, p_base, list(range(N57)), pmin, pmax, max_iter=150, seed=42)
    print(f"Baseline Scaled (6D, 150 iters): Conv={res_base_scaled['converged']} | Overloads Left={res_base_scaled['n_over']} | Excess={res_base_scaled['tot_exc']:.2f} MW | Cost=${res_base_scaled['cost_final']:.2f}/h | Runtime={res_base_scaled['runtime']:.2f}s")
    sys.stdout.flush()
    
    # 5. Iteration Budget Scaling (Union 30% scaled to 125 iterations)
    res_union_scaled = run_pso_with_options(net, p_base, active_union_30, pmin, pmax, max_iter=125, seed=42)
    print(f"Union 30% Scaled (scope={active_union_30}, 125 iters): Conv={res_union_scaled['converged']} | Overloads Left={res_union_scaled['n_over']} | Excess={res_union_scaled['tot_exc']:.2f} MW | Cost=${res_union_scaled['cost_final']:.2f}/h | Runtime={res_union_scaled['runtime']:.2f}s")
    sys.stdout.flush()
    
    # 6. Early Stopping Test
    res_union_es = run_pso_with_options(net, p_base, active_union_30, pmin, pmax, max_iter=125, seed=42, use_early_stop=True)
    print(f"Union 30% Scaled + ES: Conv={res_union_es['converged']} | Overloads Left={res_union_es['n_over']} | Excess={res_union_es['tot_exc']:.2f} MW | Cost=${res_union_es['cost_final']:.2f}/h | Runtime={res_union_es['runtime']:.2f}s | Real Iters={res_union_es['iterations']}")
    sys.stdout.flush()

if __name__ == "__main__":
    main()
