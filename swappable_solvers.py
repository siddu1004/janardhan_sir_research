import copy
import time
import numpy as np
import pandapower as pp
from resolve_grid_congestion import get_line_limits

# Constants matching PSO setup
LINE_LIMIT_MW = 30.0
LAMBDA_PENALTY = 20.0
CONV_THRESHOLD = 0.02

try:
    import numba
    USE_NUMBA = True
except ImportError:
    USE_NUMBA = False

def get_cost(p, slk, a, b, c, a_s, b_s, c_s):
    return float(np.sum(a * p**2 + b * p + c) + a_s * slk**2 + b_s * slk + c_s)

def get_flows(net):
    if net.res_line is None or net.res_line.empty:
        return np.full(len(net.line), 9999.0)
    return net.res_line["p_from_mw"].values.copy()

def make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args):
    net_copy = copy.deepcopy(net_ref)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    limits = get_line_limits(net_ref)
    
    def obj_fn(pm):
        # pm can be a single position (1D) or a batch of positions (2D)
        is_batch = len(pm.shape) == 2
        positions = pm if is_batch else pm.reshape(1, -1)
        n_particles = positions.shape[0]
        costs = np.zeros(n_particles)
        
        for p_idx in range(n_particles):
            p_full = base_dispatch.copy()
            p_full[active_idx] = np.clip(positions[p_idx], pmin_a, pmax_a)
            
            # Run power flow
            for i, p in enumerate(p_full):
                net_copy.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
            try:
                pp.runpp(net_copy, algorithm="nr", numba=USE_NUMBA, verbose=False)
                if not net_copy.converged:
                    costs[p_idx] = 1e12
                    continue
                slk = float(net_copy.res_ext_grid["p_mw"].iloc[0])
                flows = np.abs(get_flows(net_copy))
                overload = np.maximum(flows - limits, 0.0)
                costs[p_idx] = get_cost(p_full, slk, *cost_args) + LAMBDA_PENALTY * float(np.sum(overload**2))
            except Exception:
                costs[p_idx] = 1e12
                
        return costs if is_batch else costs[0]
    
    return obj_fn

def run_gwo_with_scope(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, max_iter=25, swarm_size=50):
    """
    Grey Wolf Optimizer (GWO) backend matching the PSO interface.
    """
    dim = len(active_idx)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
    # Initialize wolves
    np.random.seed(42)
    Positions = np.zeros((swarm_size, dim))
    for i in range(swarm_size):
        Positions[i] = np.random.uniform(pmin_a, pmax_a)
        
    Alpha_pos = np.zeros(dim)
    Alpha_score = 1e12
    
    Beta_pos = np.zeros(dim)
    Beta_score = 1e12
    
    Delta_pos = np.zeros(dim)
    Delta_score = 1e12
    
    obj_fn = make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args)
    
    cost_history = []
    t0 = time.perf_counter()
    
    # Evaluate initial population
    scores = obj_fn(Positions)
    for i in range(swarm_size):
        if scores[i] < Alpha_score:
            Delta_score = Beta_score
            Delta_pos = Beta_pos.copy()
            Beta_score = Alpha_score
            Beta_pos = Alpha_pos.copy()
            Alpha_score = scores[i]
            Alpha_pos = Positions[i].copy()
        elif scores[i] < Beta_score:
            Delta_score = Beta_score
            Delta_pos = Beta_pos.copy()
            Beta_score = scores[i]
            Beta_pos = Positions[i].copy()
        elif scores[i] < Delta_score:
            Delta_score = scores[i]
            Delta_pos = Positions[i].copy()
            
    cost_history.append(Alpha_score)
    
    for l in range(1, max_iter):
        a = 2.0 - l * (2.0 / max_iter) # a decreases linearly from 2 to 0
        
        # Update position of each wolf
        for i in range(swarm_size):
            for j in range(dim):
                # Alpha update
                r1, r2 = np.random.rand(), np.random.rand()
                A1 = 2 * a * r1 - a
                C1 = 2 * r2
                D_alpha = abs(C1 * Alpha_pos[j] - Positions[i, j])
                X1 = Alpha_pos[j] - A1 * D_alpha
                
                # Beta update
                r1, r2 = np.random.rand(), np.random.rand()
                A2 = 2 * a * r1 - a
                C2 = 2 * r2
                D_beta = abs(C2 * Beta_pos[j] - Positions[i, j])
                X2 = Beta_pos[j] - A2 * D_beta
                
                # Delta update
                r1, r2 = np.random.rand(), np.random.rand()
                A3 = 2 * a * r1 - a
                C3 = 2 * r2
                D_delta = abs(C3 * Delta_pos[j] - Positions[i, j])
                X3 = Delta_pos[j] - A3 * D_delta
                
                Positions[i, j] = (X1 + X2 + X3) / 3.0
                
            # Clamp to bounds
            Positions[i] = np.clip(Positions[i], pmin_a, pmax_a)
            
        # Re-evaluate
        scores = obj_fn(Positions)
        for i in range(swarm_size):
            if scores[i] < Alpha_score:
                Delta_score = Beta_score
                Delta_pos = Beta_pos.copy()
                Beta_score = Alpha_score
                Beta_pos = Alpha_pos.copy()
                Alpha_score = scores[i]
                Alpha_pos = Positions[i].copy()
            elif scores[i] < Beta_score:
                Delta_score = Beta_score
                Delta_pos = Beta_pos.copy()
                Beta_score = scores[i]
                Beta_pos = Positions[i].copy()
            elif scores[i] < Delta_score:
                Delta_score = scores[i]
                Delta_pos = Positions[i].copy()
                
        cost_history.append(Alpha_score)
        
        # Check early stopping (no improvement < CONV_THRESHOLD over last 3 steps)
        if len(cost_history) >= 4:
            recent = cost_history[-4:]
            if max(0, recent[0] - recent[-1]) < CONV_THRESHOLD:
                break
                
    runtime = time.perf_counter() - t0
    
    # Format results matching run_pso_with_scope
    p_final = base_dispatch.copy()
    p_final[active_idx] = np.clip(Alpha_pos, pmin_a, pmax_a)
    
    net_final = copy.deepcopy(net_ref)
    for i, p in enumerate(p_final):
        net_final.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
    pp.runpp(net_final, algorithm="nr", numba=USE_NUMBA, verbose=False)
    
    limits = get_line_limits(net_ref)
    flows = np.abs(get_flows(net_final))
    n_over = int((flows > limits).sum())
    converged = net_final.converged and (n_over == 0)
    slk_final = float(net_final.res_ext_grid["p_mw"].iloc[0])
    cost_final = get_cost(p_final, slk_final, *cost_args)
    
    # Calculate ATC on critical line
    crit_line = 15 if len(pmin) == 5 else 7
    flow_after = net_final.res_line["p_from_mw"].iloc[crit_line]
    limit_crit = limits[crit_line]
    atc_final = (limit_crit - abs(flow_after)) / limit_crit * 100.0
    
    ci = len(cost_history)
    for it in range(1, len(cost_history)):
        if cost_history[it-1] - cost_history[it] > CONV_THRESHOLD:
            ci = it
            
    return converged, ci, runtime, cost_final, atc_final, net_final, cost_history

def run_tlbo_with_scope(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, max_iter=25, swarm_size=50):
    """
    Teaching-Learning-Based Optimization (TLBO) backend matching the PSO interface.
    """
    dim = len(active_idx)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
    # Initialize learners
    np.random.seed(42)
    Positions = np.zeros((swarm_size, dim))
    for i in range(swarm_size):
        Positions[i] = np.random.uniform(pmin_a, pmax_a)
        
    obj_fn = make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args)
    scores = obj_fn(Positions)
    
    cost_history = []
    t0 = time.perf_counter()
    
    best_idx = np.argmin(scores)
    best_score = scores[best_idx]
    best_pos = Positions[best_idx].copy()
    cost_history.append(best_score)
    
    for l in range(1, max_iter):
        # 1. Teacher Phase
        teacher_pos = best_pos.copy()
        mean_pos = np.mean(Positions, axis=0)
        
        for i in range(swarm_size):
            r = np.random.rand()
            TF = np.random.choice([1, 2]) # Teaching Factor
            new_pos = Positions[i] + r * (teacher_pos - TF * mean_pos)
            new_pos = np.clip(new_pos, pmin_a, pmax_a)
            
            new_score = obj_fn(new_pos)
            if new_score < scores[i]:
                Positions[i] = new_pos
                scores[i] = new_score
                
        # 2. Learner Phase
        for i in range(swarm_size):
            # Select random partner j != i
            partners = [idx for idx in range(swarm_size) if idx != i]
            j = np.random.choice(partners)
            
            r = np.random.rand()
            if scores[i] < scores[j]:
                new_pos = Positions[i] + r * (Positions[i] - Positions[j])
            else:
                new_pos = Positions[i] + r * (Positions[j] - Positions[i])
            new_pos = np.clip(new_pos, pmin_a, pmax_a)
            
            new_score = obj_fn(new_pos)
            if new_score < scores[i]:
                Positions[i] = new_pos
                scores[i] = new_score
                
        # Update best
        best_idx = np.argmin(scores)
        if scores[best_idx] < best_score:
            best_score = scores[best_idx]
            best_pos = Positions[best_idx].copy()
            
        cost_history.append(best_score)
        
        # Check early stopping (no improvement < CONV_THRESHOLD over last 3 steps)
        if len(cost_history) >= 4:
            recent = cost_history[-4:]
            if max(0, recent[0] - recent[-1]) < CONV_THRESHOLD:
                break
                
    runtime = time.perf_counter() - t0
    
    p_final = base_dispatch.copy()
    p_final[active_idx] = np.clip(best_pos, pmin_a, pmax_a)
    
    net_final = copy.deepcopy(net_ref)
    for i, p in enumerate(p_final):
        net_final.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
    pp.runpp(net_final, algorithm="nr", numba=USE_NUMBA, verbose=False)
    
    limits = get_line_limits(net_ref)
    flows = np.abs(get_flows(net_final))
    n_over = int((flows > limits).sum())
    converged = net_final.converged and (n_over == 0)
    slk_final = float(net_final.res_ext_grid["p_mw"].iloc[0])
    cost_final = get_cost(p_final, slk_final, *cost_args)
    
    # Calculate ATC on critical line
    crit_line = 15 if len(pmin) == 5 else 7
    flow_after = net_final.res_line["p_from_mw"].iloc[crit_line]
    limit_crit = limits[crit_line]
    atc_final = (limit_crit - abs(flow_after)) / limit_crit * 100.0
    
    ci = len(cost_history)
    for it in range(1, len(cost_history)):
        if cost_history[it-1] - cost_history[it] > CONV_THRESHOLD:
            ci = it
            
    return converged, ci, runtime, cost_final, atc_final, net_final, cost_history
