import argparse
import copy
import json
import sys
import time
import numpy as np
import pandapower as pp
import pandapower.networks as pn

# Constants matching paper limits
LINE_LIMIT_MW = 30.0
LAMBDA_PENALTY = 20.0
CONV_THRESHOLD = 0.02

# Exact Line Limits (MW) for IEEE 30-bus from Image 1 table:
IEEE30_IMAGE_LINE_LIMITS = np.array([
    500.0, # Line 1
    200.0, # Line 2
    100.0, # Line 3
    150.0, # Line 4
    150.0, # Line 5
    150.0, # Line 6
    150.0, # Line 7
    40.0,  # Line 8
    50.0,  # Line 9
    50.0,  # Line 10
    100.0, # Line 11
    50.0,  # Line 12
    25.0,  # Line 13
    100.0, # Line 14
    150.0, # Line 15
    25.0,  # Line 16
    27.0,  # Line 17
    100.0, # Line 18
    20.0,  # Line 19
    20.0,  # Line 20
    20.0,  # Line 21
    40.0,  # Line 22
    50.0,  # Line 23
    50.0,  # Line 24
    50.0,  # Line 25
    50.0,  # Line 26
    25.0,  # Line 27
    25.0,  # Line 28
    25.0,  # Line 29
    40.0,  # Line 30
    40.0,  # Line 31
    40.0,  # Line 32
    40.0,  # Line 33
    40.0,  # Line 34
    40.0,  # Line 35
    50.0,  # Line 36
    40.0,  # Line 37
    25.0,  # Line 38
    25.0,  # Line 39
    25.0,  # Line 40
    50.0   # Line 41
])

def get_line_limits(net):
    limits = np.zeros(len(net.line))
    for i in net.line.index:
        fb = net.line.at[i, "from_bus"]
        vn = net.bus.at[fb, "vn_kv"]
        max_i = net.line.at[i, "max_i_ka"]
        limits[i] = float(max_i * np.sqrt(3) * vn)
        
    # Apply exact paper line limits table for case30
    if len(net.line) == 41:  # case30
        return IEEE30_IMAGE_LINE_LIMITS.copy()
    return limits


try:
    import numba
    USE_NUMBA = True
except ImportError:
    USE_NUMBA = False

# IEEE 30-Bus Cost Coefficients
C30_A = np.array([0.0175, 0.015, 0.025, 0.03, 0.02])
C30_B = np.array([1.75, 1.5, 3.0, 3.5, 3.0])
C30_C = np.array([60.0, 70.0, 40.0, 30.0, 20.0])
C30_A_SLACK = 0.02
C30_B_SLACK = 2.0
C30_C_SLACK = 50.0

# IEEE 57-Bus Cost Coefficients
C57_A = np.array([0.0775, 0.01, 0.25, 0.01, 0.0222, 0.01])
C57_B = np.array([20.0, 40.0, 20.0, 20.0, 20.0, 20.0])
C57_C = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
C57_A_SLACK = 0.0775
C57_B_SLACK = 20.0
C57_C_SLACK = 0.0

def get_cost(p, slk, a, b, c, a_s, b_s, c_s):
    return float(np.sum(a * p**2 + b * p + c) + a_s * slk**2 + b_s * slk + c_s)

def get_flows(net):
    if net.res_line is None or net.res_line.empty:
        return np.full(len(net.line), 9999.0)
    return net.res_line["p_from_mw"].values.copy()

def run_pf_generic(net, flow_type):
    if flow_type == "DC":
        pp.rundcpp(net)
    elif flow_type == "NR_CUSTOM":
        # Custom Newton-Raphson implementation based on the Jacobian method from the PDF
        # First run standard AC PF to populate Ybus and internal bus data
        pp.runpp(net, algorithm="nr", numba=USE_NUMBA, verbose=False)
        # Then re-solve from flat start using our custom NR
        solve_nr_custom(net)
    else:
        pp.runpp(net, algorithm="nr", numba=USE_NUMBA, verbose=False)

def solve_nr_custom(net, max_iter=25, tol=1e-6, use_damping=True):
    """
    Newton-Raphson AC Power Flow solver based on the Saadat formulation.
    Utilizes analytical Jacobian assembly and pure NumPy linear solver.
    """
    from powerflow import calc_PQ_vectorized, compute_jacobian_dense
    
    ppc = net._ppc
    Ybus = ppc["internal"]["Ybus"]
    ref = ppc["internal"]["ref"]   # Slack buses
    pv  = ppc["internal"]["pv"]    # PV buses
    pq  = ppc["internal"]["pq"]    # PQ buses
    Sbus = ppc["internal"]["Sbus"] # Scheduled complex power injections

    n = Ybus.shape[0]
    G = Ybus.real.toarray() if hasattr(Ybus.real, "toarray") else np.array(Ybus.real)
    B = Ybus.imag.toarray() if hasattr(Ybus.imag, "toarray") else np.array(Ybus.imag)
    P_spec = Sbus.real
    Q_spec = Sbus.imag

    # Flat-start initialization: Vmag=1 pu, Vang=0 rad
    Vmag = np.ones(n)
    Vang = np.zeros(n)

    # Keep voltage magnitudes at Slack and PV buses as specified
    V_target = np.abs(ppc["internal"]["V"])
    for bus in ref: Vmag[bus] = V_target[bus]
    for bus in pv:  Vmag[bus] = V_target[bus]

    pv_pq = np.concatenate([pv, pq])
    n_pv_pq = len(pv_pq)
    
    # Run the iterative Newton-Raphson loop
    for iteration in range(max_iter):
        P_calc, Q_calc = calc_PQ_vectorized(Vmag, Vang, G, B)
        
        dP = P_spec - P_calc
        dQ = Q_spec - Q_calc
        mismatch = np.concatenate([dP[pv_pq], dQ[pq]])
        max_err = np.max(np.abs(mismatch)) if len(mismatch) else 0.0
        
        if max_err < tol:
            break
            
        J = compute_jacobian_dense(Vmag, Vang, G, B, pv_pq, pq)
        dx = np.linalg.solve(J, mismatch)
        
        # damping factor
        step_scale = 1.0
        if use_damping:
            max_step = np.max(np.abs(dx))
            if max_step > 0.5:
                step_scale = 0.5 / max_step
                
        Vang_new = Vang.copy()
        Vmag_new = Vmag.copy()
        
        Vang_new[pv_pq] += step_scale * dx[:n_pv_pq]
        Vmag_new[pq]    += step_scale * dx[n_pv_pq:]
        Vmag_new = np.clip(Vmag_new, 0.5, 1.5)
        
        if use_damping:
            P_try, Q_try = calc_PQ_vectorized(Vmag_new, Vang_new, G, B)
            dP_try = P_spec - P_try
            dQ_try = Q_spec - Q_try
            trial_mis = np.concatenate([dP_try[pv_pq], dQ_try[pq]])
            trial_m = np.max(np.abs(trial_mis)) if len(trial_mis) else 0.0
            backoff = 0
            while trial_m > max_err * 1.5 and backoff < 4:
                step_scale *= 0.5
                Vang_new = Vang.copy()
                Vmag_new = Vmag.copy()
                Vang_new[pv_pq] += step_scale * dx[:n_pv_pq]
                Vmag_new[pq]    += step_scale * dx[n_pv_pq:]
                Vmag_new = np.clip(Vmag_new, 0.5, 1.5)
                P_try, Q_try = calc_PQ_vectorized(Vmag_new, Vang_new, G, B)
                dP_try = P_spec - P_try
                dQ_try = Q_spec - Q_try
                trial_mis = np.concatenate([dP_try[pv_pq], dQ_try[pq]])
                trial_m = np.max(np.abs(trial_mis)) if len(trial_mis) else 0.0
                backoff += 1
                
        Vang, Vmag = Vang_new, Vmag_new

    # Write custom solution back into pandapower results
    V_complex = Vmag * np.exp(1j * Vang)
    ppc["internal"]["V"] = V_complex

def make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type="AC"):
    net_copy = copy.deepcopy(net_ref)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    limits = get_line_limits(net_ref)
    
    def obj_fn(pm):
        is_batch = len(pm.shape) == 2
        positions = pm if is_batch else pm.reshape(1, -1)
        n_particles = positions.shape[0]
        costs = np.zeros(n_particles)
        
        for p_idx in range(n_particles):
            p_full = base_dispatch.copy()
            p_full[active_idx] = np.clip(positions[p_idx], pmin_a, pmax_a)
            for i, p in enumerate(p_full):
                net_copy.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
            try:
                run_pf_generic(net_copy, flow_type)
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

# SWAPPABLE OPTIMIZATION BACKENDS
def run_pso_with_scope(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type="AC", max_iter=25, swarm_size=50):
    dim = len(active_idx)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
    np.random.seed(42)
    Positions = np.zeros((swarm_size, dim))
    Velocities = np.zeros((swarm_size, dim))
    for i in range(swarm_size):
        Positions[i] = np.random.uniform(pmin_a, pmax_a)
        
    pbest_pos = Positions.copy()
    pbest_score = np.full(swarm_size, 1e12)
    gbest_pos = np.zeros(dim)
    gbest_score = 1e12
    
    obj_fn = make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type)
    scores = obj_fn(Positions)
    for i in range(swarm_size):
        pbest_score[i] = scores[i]
        if scores[i] < gbest_score:
            gbest_score = scores[i]
            gbest_pos = Positions[i].copy()
            
    cost_history = [gbest_score]
    t0 = time.perf_counter()
    
    w, c1, c2 = 0.5, 1.5, 1.5
    for l in range(1, max_iter):
        for i in range(swarm_size):
            r1, r2 = np.random.rand(dim), np.random.rand(dim)
            Velocities[i] = w * Velocities[i] + c1 * r1 * (pbest_pos[i] - Positions[i]) + c2 * r2 * (gbest_pos - Positions[i])
            Positions[i] = Positions[i] + Velocities[i]
            Positions[i] = np.clip(Positions[i], pmin_a, pmax_a)
            
        scores = obj_fn(Positions)
        for i in range(swarm_size):
            if scores[i] < pbest_score[i]:
                pbest_score[i] = scores[i]
                pbest_pos[i] = Positions[i].copy()
            if scores[i] < gbest_score:
                gbest_score = scores[i]
                gbest_pos = Positions[i].copy()
                
        cost_history.append(gbest_score)
        if len(cost_history) >= 4:
            recent = cost_history[-4:]
            if max(0, recent[0] - recent[-1]) < CONV_THRESHOLD:
                break
                
    runtime = time.perf_counter() - t0
    p_final = base_dispatch.copy()
    p_final[active_idx] = np.clip(gbest_pos, pmin_a, pmax_a)
    
    net_final = copy.deepcopy(net_ref)
    for i, p in enumerate(p_final):
        net_final.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
    run_pf_generic(net_final, flow_type)
    return p_final, runtime, len(cost_history), net_final

def run_gwo_with_scope(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type="AC", max_iter=25, swarm_size=50):
    dim = len(active_idx)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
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
    
    obj_fn = make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type)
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
            
    cost_history = [Alpha_score]
    t0 = time.perf_counter()
    
    for l in range(1, max_iter):
        a = 2.0 - l * (2.0 / max_iter)
        for i in range(swarm_size):
            for j in range(dim):
                r1, r2 = np.random.rand(), np.random.rand()
                A1 = 2 * a * r1 - a
                C1 = 2 * r2
                D_alpha = abs(C1 * Alpha_pos[j] - Positions[i, j])
                X1 = Alpha_pos[j] - A1 * D_alpha
                
                r1, r2 = np.random.rand(), np.random.rand()
                A2 = 2 * a * r1 - a
                C2 = 2 * r2
                D_beta = abs(C2 * Beta_pos[j] - Positions[i, j])
                X2 = Beta_pos[j] - A2 * D_beta
                
                r1, r2 = np.random.rand(), np.random.rand()
                A3 = 2 * a * r1 - a
                C3 = 2 * r2
                D_delta = abs(C3 * Delta_pos[j] - Positions[i, j])
                X3 = Delta_pos[j] - A3 * D_delta
                
                Positions[i, j] = (X1 + X2 + X3) / 3.0
            Positions[i] = np.clip(Positions[i], pmin_a, pmax_a)
            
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
        if len(cost_history) >= 4:
            recent = cost_history[-4:]
            if max(0, recent[0] - recent[-1]) < CONV_THRESHOLD:
                break
                
    runtime = time.perf_counter() - t0
    p_final = base_dispatch.copy()
    p_final[active_idx] = np.clip(Alpha_pos, pmin_a, pmax_a)
    
    net_final = copy.deepcopy(net_ref)
    for i, p in enumerate(p_final):
        net_final.gen.at[i, "p_mw"] = float(np.clip(p, pmin[i], pmax[i]))
    run_pf_generic(net_final, flow_type)
    return p_final, runtime, len(cost_history), net_final

def run_tlbo_with_scope(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type="AC", max_iter=25, swarm_size=50):
    dim = len(active_idx)
    pmin_a = pmin[active_idx]
    pmax_a = pmax[active_idx]
    
    np.random.seed(42)
    Positions = np.zeros((swarm_size, dim))
    for i in range(swarm_size):
        Positions[i] = np.random.uniform(pmin_a, pmax_a)
        
    obj_fn = make_objective(net_ref, active_idx, base_dispatch, pmin, pmax, cost_args, flow_type)
    scores = obj_fn(Positions)
    
    cost_history = []
    t0 = time.perf_counter()
    best_idx = np.argmin(scores)
    best_score = scores[best_idx]
    best_pos = Positions[best_idx].copy()
    cost_history.append(best_score)
    
    for l in range(1, max_iter):
        # Teacher Phase
        teacher_pos = best_pos.copy()
        mean_pos = np.mean(Positions, axis=0)
        for i in range(swarm_size):
            r = np.random.rand()
            TF = np.random.choice([1, 2])
            new_pos = Positions[i] + r * (teacher_pos - TF * mean_pos)
            new_pos = np.clip(new_pos, pmin_a, pmax_a)
            new_score = obj_fn(new_pos)
            if new_score < scores[i]:
                Positions[i] = new_pos
                scores[i] = new_score
                
        # Learner Phase
        for i in range(swarm_size):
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
                
        best_idx = np.argmin(scores)
        if scores[best_idx] < best_score:
            best_score = scores[best_idx]
            best_pos = Positions[best_idx].copy()
        cost_history.append(best_score)
        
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
    run_pf_generic(net_final, flow_type)
    return p_final, runtime, len(cost_history), net_final

def main():
    parser = argparse.ArgumentParser(description="Custom Grid Congestion Resolver (IEEE 30 & 57 bus)")
    parser.add_argument("--system", type=str, default="case30", choices=["case30", "case57"], help="Grid system topology")
    parser.add_argument("--loads", type=str, required=True, help="Comma-separated MW loads list from Bus 2 to end bus")
    parser.add_argument("--gens", type=str, required=True, help="Comma-separated initial generator active power outputs (MW) excluding Slack")
    parser.add_argument("--solver", type=str, default="PSO", choices=["PSO", "GWO", "TLBO"], help="Swappable solver backend")
    parser.add_argument("--flow_type", type=str, default="AC", choices=["AC", "DC"], help="AC (Newton-Raphson) vs DC (Linearized) power flow mode")
    parser.add_argument("--max_iter", type=int, default=25, help="Max iterations")
    parser.add_argument("--swarm_size", type=int, default=50, help="Swarm size")
    parser.add_argument("--scope", type=str, default="full", choices=["full", "scoped"], help="Optimization active scope mode")
    args = parser.parse_args()

    # Load system
    if args.system == "case30":
        net = pn.case30()
        pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
        pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
        cost_args = (C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK)
    else:
        net = pn.case57()
        pmin = net.gen["min_p_mw"].values.clip(min=1.0)
        pmax = net.gen["max_p_mw"].values.copy()
        cost_args = (C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK)

    # Parse loads
    loads = [float(x.strip()) for x in args.loads.split(",")]
    n_buses = len(net.bus)
    
    for bus_idx in range(1, min(n_buses, len(loads) + 1)):
        val_p = loads[bus_idx-1]
        val_q = val_p * 0.328
        
        existing = net.load[net.load.bus == bus_idx]
        if not existing.empty:
            idx = existing.index[0]
            net.load.at[idx, "p_mw"] = val_p
            net.load.at[idx, "q_mvar"] = val_q
        else:
            if val_p > 0:
                pp.create_load(net, bus=bus_idx, p_mw=val_p, q_mvar=val_q)

    # Parse PV generations
    pv_gens = [float(x.strip()) for x in args.gens.split(",")]
    n_gens = len(net.gen)
    for g_idx in range(min(n_gens, len(pv_gens))):
        net.gen.at[g_idx, "p_mw"] = pv_gens[g_idx]

    print(f"=== Resolving Congestion for {args.system.upper()} Grid topology ({args.flow_type} flow method) ===")
    print(f"Loads parsed: {len(loads)} buses configured.")
    print(f"Initial PV Gens configured: {net.gen['p_mw'].values} MW")
    
    # Run base load flow
    try:
        run_pf_generic(net, args.flow_type)
        print("Base Power Flow: CONVERGED")
    except Exception as e:
        print("Base Power Flow failed to converge. Mismatches may be too large:", e)
        sys.exit(1)

    flows_base = get_flows(net)
    slack_base = float(net.res_ext_grid["p_mw"].iloc[0])
    cost_base = get_cost(net.gen["p_mw"].values, slack_base, *cost_args)
    congested_base = np.where(np.abs(flows_base) > LINE_LIMIT_MW)[0]
    
    print(f"Pre-optimization slack power: {slack_base:.2f} MW")
    print(f"Pre-optimization cost: ${cost_base:.2f}/h")
    print(f"Pre-optimization overloaded lines: {len(congested_base)} lines overloaded.")
    for line in congested_base:
        print(f"  Line {line} (connected Bus {net.line.at[line, 'from_bus']+1} -> Bus {net.line.at[line, 'to_bus']+1}): {abs(flows_base[line]):.2f} MW (limit {LINE_LIMIT_MW} MW)")

    if len(congested_base) == 0:
        print("No overloads detected in base case. Optimization not required.")
        sys.exit(0)

    # Active optimization scope setting
    if args.scope == "scoped":
        print("\nComputing numerical PTDF sensitivities to prune active scope...")
        ptdf = np.zeros((len(net.line), n_gens))
        delta = 5.0
        for g in range(n_gens):
            n_ptdf = copy.deepcopy(net)
            n_ptdf.gen.at[g, "p_mw"] = float(net.gen.at[g, "p_mw"]) + delta
            try:
                run_pf_generic(n_ptdf, args.flow_type)
                if n_ptdf.converged:
                    ptdf[:, g] = (get_flows(n_ptdf) - flows_base) / delta
            except Exception:
                pass
        
        active_set = set()
        for line in congested_base:
            sensitivities = ptdf[line]
            best_gen = int(np.argmax(np.abs(sensitivities)))
            active_set.add(best_gen)
            sorted_gens = np.argsort(np.abs(sensitivities))[::-1]
            active_set.add(int(sorted_gens[0]))
            if len(sorted_gens) > 1:
                active_set.add(int(sorted_gens[1]))
                
        active_idx = sorted(list(active_set))
        print(f"PTDF Scoped Active generators: {[g+2 for g in active_idx]} (out of PV generators {[g+2 for g in range(n_gens)]})")
    else:
        active_idx = list(range(n_gens))
        print(f"Full-swarm Active generators: {[g+2 for g in active_idx]}")

    # Solve Optimization
    base_dispatch = net.gen["p_mw"].values.copy()
    
    print(f"\nExecuting {args.solver} solver...")
    if args.solver == "PSO":
        p_final, runtime, iters, net_opt = run_pso_with_scope(
            net, active_idx, base_dispatch, pmin, pmax, cost_args, 
            flow_type=args.flow_type, max_iter=args.max_iter, swarm_size=args.swarm_size
        )
    elif args.solver == "GWO":
        p_final, runtime, iters, net_opt = run_gwo_with_scope(
            net, active_idx, base_dispatch, pmin, pmax, cost_args, 
            flow_type=args.flow_type, max_iter=args.max_iter, swarm_size=args.swarm_size
        )
    else:
        p_final, runtime, iters, net_opt = run_tlbo_with_scope(
            net, active_idx, base_dispatch, pmin, pmax, cost_args, 
            flow_type=args.flow_type, max_iter=args.max_iter, swarm_size=args.swarm_size
        )

    # Post-optimization check
    flows_opt = get_flows(net_opt)
    slack_opt = float(net_opt.res_ext_grid["p_mw"].iloc[0])
    cost_opt = get_cost(p_final, slack_opt, *cost_args)
    congested_opt = np.where(np.abs(flows_opt) > LINE_LIMIT_MW)[0]
    
    print("\n=== OPTIMIZATION RESULT ===")
    print(f"Solver status: {'SUCCESS' if len(congested_opt) == 0 else 'PARTIAL CLEARED'}")
    print(f"Solve runtime: {runtime:.4f} seconds")
    print(f"Convergence iterations: {iters}")
    print(f"Post-optimization slack generation: {slack_opt:.2f} MW")
    print(f"Post-optimization PV generation: {p_final} MW")
    print(f"Post-optimization cost: ${cost_opt:.2f}/h")
    print(f"Post-optimization congested lines: {len(congested_opt)} lines remaining overloaded.")
    for line in congested_opt:
        print(f"  Line {line} (connected Bus {net_opt.line.at[line, 'from_bus']+1} -> Bus {net_opt.line.at[line, 'to_bus']+1}): {abs(flows_opt[line]):.2f} MW (limit {LINE_LIMIT_MW} MW)")

    print("\n--- Detailed Power Flow Table (first 15 lines shown) ---")
    print(f"{'Line':<6}{'From Bus':<10}{'To Bus':<10}{'Pre Flow (MW)':<18}{'Post Flow (MW)':<18}{'Loading % (Post)':<10}")
    for idx in range(min(len(net.line), 15)):
        from_b = net.line.at[idx, 'from_bus'] + 1
        to_b = net.line.at[idx, 'to_bus'] + 1
        loading = net_opt.res_line.at[idx, 'loading_percent']
        print(f"{idx:<6}{from_b:<10}{to_b:<10}{flows_base[idx]:<18.3f}{flows_opt[idx]:<18.3f}{loading:<10.2f}")

if __name__ == "__main__":
    main()
