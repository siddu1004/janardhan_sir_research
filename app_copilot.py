import os
import json
import time
import copy
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import numpy as np
import pandapower as pp
import pandapower.networks as pn

from validate_llm_decision import validate_llm_decision
from main_llm_orchestrated import run_pso_with_scope
from llm.client import (
    call_agent_llm,
    _client,
    GEMINI_API_KEY,
    LLM_MODE,
    _get_mock_response,
    ManagerDecision
)
from google.genai import types

from fastapi.responses import HTMLResponse

app = FastAPI(title="Grid Pulse MAS-PSO Congestion Copilot", version="2.0")

@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard():
    with open("gridpulse_dashboard.html", "r", encoding="utf-8") as f:
        return f.read()

# Request Models
class UserQuery(BaseModel):
    query: str
    grid_state: dict

class UnsafeTestRequest(BaseModel):
    proposed_scope: list
    congested_line_ids: list

@app.get("/")
def home():
    return {"status": "active", "service": "Grid Pulse Copilot API"}

@app.post("/chat")
def chat_copilot(req: UserQuery):
    """
    Grid Copilot chatbot endpoint.
    Reason over grid congestion state and recommend dispatch actions.
    """
    query = req.query.lower()
    state = req.grid_state
    
    congested_lines = state.get("congested_lines", [])
    if not congested_lines:
        return {
            "response": "The grid is currently operating within stable thermal and voltage limits. No congestion detected."
        }
        
    system_prompt = "You are the Grid Copilot Agent. Reason over the grid congestion state and recommend dispatch actions."
    payload = {
        "query": query,
        "grid_state": state
    }
    
    response_text = call_agent_llm(system_prompt, payload, "Grid Copilot Chatbot", response_schema="raw")
    return {
        "response": response_text,
        "suggested_actions": ["Run Scoped PSO", "Check Compliance cap"]
    }

@app.post("/unsafe_controller")
def run_unsafe_controller(req: UnsafeTestRequest):
    """
    Unsafe controller test. Runs LLM proposed scope directly in load flow
    WITHOUT the mathematical Newton-Raphson feasibility guardrail.
    Shows failure rate.
    """
    # We query the LLM to get the proposed scope directly
    system_prompt = "You are the LLM Manager. Propose the active generator scope to resolve congestion."
    user_payload = {
        "generator_states": {"0": {"P": 30.0}, "1": {"P": 30.0}, "2": {"P": 30.0}, "3": {"P": 30.0}, "4": {"P": 30.0}},
        "congested_lines": req.congested_line_ids
    }
    
    proposed_scope = []
    if not _client or GEMINI_API_KEY == "mock" or LLM_MODE == "mock":
        # Use mock Manager response
        mock_res = _get_mock_response("Manager Agent", user_payload, ManagerDecision)
        proposed_scope = mock_res.get("scoped_agents", [])
    else:
        # Call Gemini directly
        try:
            config_args = {
                "temperature": 0.1,
                "response_mime_type": "application/json",
                "response_schema": ManagerDecision
            }
            response = _client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_text(text=system_prompt),
                            types.Part.from_text(text=json.dumps(user_payload))
                        ]
                    )
                ],
                config=types.GenerateContentConfig(**config_args)
            )
            parsed = json.loads(response.text)
            proposed_scope = parsed.get("scoped_agents", [])
        except Exception as e:
            print(f"[Unsafe Controller LLM Error] {e}")
            proposed_scope = []
            
    net = pn.case30()
    pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
    pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
    p_base = net.gen["p_mw"].values.copy()
    cost_args = (
        np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
        np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
        np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
        0.02, 2.0, 50.0
    )
    
    try:
        active_idx = [int(g) for g in proposed_scope]
        converged, iters, rt, cost_final, atc_final, net_final, _ = run_pso_with_scope(
            net, active_idx, p_base, pmin, pmax, cost_args
        )
        
        if not converged:
            return {
                "verdict": "CRITICAL COLLAPSE",
                "converged": False,
                "reason": f"Direct LLM proposed scope {proposed_scope} failed to resolve congestion. No safety guardrail was present to veto.",
                "remedy": "Enable physical Newton-Raphson feasibility validator (Rule 5)"
            }
        else:
            return {
                "verdict": "PASSED (UNSAFE)",
                "converged": True,
                "cost": cost_final,
                "warning": "Optimization completed but running without safety gate exposes the system to high voltage/thermal risks."
            }
    except Exception as e:
        return {
            "verdict": "PHYSICAL COLLAPSE",
            "error": str(e),
            "reason": "Invalid scope triggered power flow divergence."
        }

@app.get("/notification")
def get_notification(lang: str = "hindi"):
    """
    Multilingual consumer notification generator.
    """
    lang = lang.lower()
    if lang not in ["hindi", "telugu"]:
        raise HTTPException(status_code=400, detail="Unsupported language. Supported: hindi, telugu")
    
    system_prompt = f"Write a grid congestion load-reduction alert notification for consumers in {lang}."
    payload = {"prompt": f"Write consumer grid alert notification in {lang}"}
    
    notification_text = call_agent_llm(system_prompt, payload, "Consumer Notification Generator", response_schema="raw")
    return {
        "language": lang,
        "notification": notification_text
    }

@app.post("/incident")
def log_incident(incident_data: dict):
    """
    Logs overload incidents and overrides to logs/incidents/
    """
    system_prompt = "Summarize this grid congestion incident data into a clean operational report."
    report_summary = call_agent_llm(system_prompt, {"incident_data": incident_data}, "Incident Report Generator", response_schema="raw")
    
    incident_data["summary"] = report_summary
    
    os.makedirs("logs/incidents", exist_ok=True)
    filename = f"logs/incidents/incident_{int(time.time())}.json"
    with open(filename, "w") as f:
        json.dump(incident_data, f, indent=4)
    return {"status": "success", "file_logged": filename, "summary": report_summary}

# Request Models for Custom Solver
class CustomSolveRequest(BaseModel):
    system: str = "case30"
    loads: list
    gen_bus1: Optional[float] = None  # Fixed generation at Bus 1 (index 0). If provided, Bus 2 becomes slack.
    gen_bus2: Optional[float] = None  # Fixed generation at Bus 2 (index 1). Default is case30's gen[0]=40 MW.
    slack_bus: int = 1      # 1 or 2
    solver: str = "PSO"
    flow_type: str = "AC"   # "AC" | "DC" | "NR_CUSTOM"

def _build_net_with_custom_loads(system, loads_list, gen_bus1, gen_bus2, slack_bus=1):
    """
    Constructs a pandapower network with custom loads applied.
    Slack Bus configuration:
    - If slack_bus == 1 (default): Bus 1 is slack (ext_grid). gen_bus2 sets Gen 1 (Bus 2) p_mw.
    - If slack_bus == 2: Bus 2 becomes the slack bus (ext_grid at Bus 2). Bus 1 becomes PV generator with dispatch gen_bus1.
    """
    from resolve_grid_congestion import (
        C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK,
        C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK,
    )
    if system == "case30":
        net = pn.case30()
        if slack_bus == 2:
            # Swap Slack bus to Bus 2 (index 1)
            bus1_idx = net.bus.index[0]
            bus2_idx = net.bus.index[1]
            g2_idx = net.gen[net.gen.bus == bus2_idx].index
            
            p_bus1 = float(gen_bus1) if gen_bus1 is not None else 80.0
            
            # Delete Slack at Bus 1 using standard pandas drop
            net.ext_grid = net.ext_grid.drop(0)
            # Create Slack at Bus 2
            pp.create_ext_grid(net, bus=bus2_idx, vm_pu=1.0, name="Slack Bus 2")
            # Create PV Generator at Bus 1 (old Slack)
            pp.create_gen(net, bus=bus1_idx, p_mw=p_bus1, min_p_mw=0.0, max_p_mw=100.0, vm_pu=1.0, name="Gen at Bus 1")
            # Drop G2 at Bus 2 (now the Slack bus) using standard pandas drop
            if not g2_idx.empty:
                net.gen = net.gen.drop(g2_idx[0])
                
            new_a = np.array([C30_A_SLACK, C30_A[1], C30_A[2], C30_A[3], C30_A[4]])
            new_b = np.array([C30_B_SLACK, C30_B[1], C30_B[2], C30_B[3], C30_B[4]])
            new_c = np.array([C30_C_SLACK, C30_C[1], C30_C[2], C30_C[3], C30_C[4]])
            c_args = (new_a, new_b, new_c, C30_A[0], C30_B[0], C30_C[0])
        else:
            c_args = (C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK)
    else:
        net = pn.case57()
        c_args = (C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK)

    # Set loads (Bus 2 to Bus n, 0-indexed)
    n_buses = len(net.bus)
    total_load = 0.0
    for bus_idx in range(1, min(n_buses, len(loads_list) + 1)):
        raw_val = loads_list[bus_idx - 1]
        try:
            val_p = float(raw_val) if raw_val is not None else 0.0
        except (ValueError, TypeError):
            val_p = 0.0
        total_load += val_p
        val_q = val_p * 0.328
        existing = net.load[net.load.bus == bus_idx]
        if not existing.empty:
            net.load.at[existing.index[0], "p_mw"] = val_p
            net.load.at[existing.index[0], "q_mvar"] = val_q
        elif val_p > 0:
            pp.create_load(net, bus=bus_idx, p_mw=val_p, q_mvar=val_q)

    # If slack_bus == 1, set gen_bus2 to Gen 1 (Bus 2), and other PV generators to 0 MW (synchronous condensers)
    if slack_bus == 1 and gen_bus2 is not None and len(net.gen) > 0:
        net.gen.at[net.gen.index[0], "p_mw"] = float(gen_bus2)
        for gi in list(net.gen.index)[1:]:
            net.gen.at[gi, "p_mw"] = 0.0

    # Rebuild pmin/pmax from current net.gen
    if system == "case30":
        if slack_bus == 2:
            raw_pmin = np.array([0.0, 0.0, 0.0, 0.0, 0.0])
            raw_pmax = np.array([100.0, 50.0, 55.0, 30.0, 40.0])
        else:
            raw_pmin = np.array([0.0, 0.0, 0.0, 0.0, 0.0])
            raw_pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
    else:
        raw_pmin = net.gen["min_p_mw"].values.clip(min=1.0)
        raw_pmax = net.gen["max_p_mw"].values.copy()

    n_gens_now = len(net.gen)
    if len(raw_pmin) > n_gens_now:
        pmin = raw_pmin[:n_gens_now]
        pmax = raw_pmax[:n_gens_now]
    elif len(raw_pmin) < n_gens_now:
        pmin = np.concatenate([raw_pmin, np.full(n_gens_now - len(raw_pmin), 10.0)])
        pmax = np.concatenate([raw_pmax, np.full(n_gens_now - len(raw_pmax), 50.0)])
    else:
        pmin = raw_pmin.copy()
        pmax = raw_pmax.copy()

    # Clamp current gen dispatch to valid range
    for i in net.gen.index:
        gi = list(net.gen.index).index(i)
        if gi < len(pmin):
            net.gen.at[i, "p_mw"] = float(np.clip(net.gen.at[i, "p_mw"], pmin[gi], pmax[gi]))

    # Max generation capacity: sum of all gen pmax + slack
    if slack_bus == 1:
        slack_cap = float(gen_bus1) if gen_bus1 is not None else 500.0
    else:
        slack_cap = float(gen_bus2) if gen_bus2 is not None else 200.0
    total_max_gen = float(np.sum(pmax)) + slack_cap
    infeasible_msg = None
    generation_short = max(0.0, total_load - (total_max_gen * 0.95))
    
    if generation_short > 0:
        shed_ratio = (total_load - generation_short) / total_load
        infeasible_msg = (
            f"⚠️ LOAD SHEDDING APPLIED: Requested load ({total_load:.1f} MW) exceeds maximum safe generation capacity "
            f"({total_max_gen*0.95:.1f} MW) by {generation_short:.1f} MW. "
            f"Automatically curtailed loads by {(1 - shed_ratio)*100:.1f}% to restore grid physical feasibility."
        )
        net.load["p_mw"] *= shed_ratio
        net.load["q_mvar"] *= shed_ratio
        total_load = net.load["p_mw"].sum()
        
    return net, pmin, pmax, c_args, total_load, generation_short, infeasible_msg



def _build_line_detail_table(net, flows_base, flows_opt, limits):
    """Returns a list of per-line loading detail dicts with pre/post comparison."""
    rows = []
    for idx in range(len(net.line)):
        pre_flow = float(flows_base[idx])
        post_flow = float(flows_opt[idx])
        limit_val = float(limits[idx])
        limit_pct_pre = round(abs(pre_flow) / limit_val * 100, 1)
        limit_pct_post = round(abs(post_flow) / limit_val * 100, 1)
        rows.append({
            "line_id": idx,
            "from_bus": int(net.line.at[idx, "from_bus"] + 1),
            "to_bus": int(net.line.at[idx, "to_bus"] + 1),
            "pre_flow_mw": round(pre_flow, 2),
            "post_flow_mw": round(post_flow, 2),
            "limit_pct_pre": limit_pct_pre,
            "limit_pct_post": limit_pct_post,
            "overloaded_pre": abs(pre_flow) > limit_val,
            "overloaded_post": abs(post_flow) > limit_val,
        })
    return rows

def get_pf_diagnostics(net):
    """
    Computes iteration count, maximum active/reactive power mismatch at PV/PQ buses,
    tolerance used, and convergence status for a solved pandapower network.
    """
    converged = bool(getattr(net, "converged", False))
    if not hasattr(net, "_ppc") or "internal" not in net._ppc:
        return {
            "converged": converged,
            "iterations": 0,
            "max_mismatch": 0.0,
            "tolerance_mva": 1e-6
        }
    
    ppc = net._ppc
    iterations = int(ppc.get("iterations", 0))
    tolerance_mva = 1e-6
    
    try:
        Ybus = ppc["internal"]["Ybus"]
        V = ppc["internal"]["V"]
        Sbus = ppc["internal"]["Sbus"]
        pq = ppc["internal"]["pq"]
        pv = ppc["internal"]["pv"]
        
        I = Ybus * V
        S_calc = V * np.conj(I)
        mismatch = Sbus - S_calc
        
        pv_pq = np.concatenate([pv, pq])
        dP = mismatch.real[pv_pq]
        dQ = mismatch.imag[pq]
        
        mismatches = []
        if len(dP) > 0:
            mismatches.append(np.abs(dP))
        if len(dQ) > 0:
            mismatches.append(np.abs(dQ))
            
        if len(mismatches) > 0:
            max_mismatch = float(np.max(np.concatenate(mismatches)))
        else:
            max_mismatch = 0.0
    except Exception:
        max_mismatch = 0.0
        
    return {
        "converged": converged,
        "iterations": iterations,
        "max_mismatch": max_mismatch,
        "tolerance_mva": tolerance_mva
    }

@app.post("/api/solve_custom")
@app.post("/api/custom-load-flow")
def solve_custom(req: CustomSolveRequest):
    from resolve_grid_congestion import (
        get_cost, get_flows, LINE_LIMIT_MW, run_pf_generic,
        run_pso_with_scope, run_gwo_with_scope, run_tlbo_with_scope,
        get_line_limits
    )
    import math

    net, pmin, pmax, c_args, total_load, generation_short, infeasible_msg = _build_net_with_custom_loads(
        req.system, req.loads, req.gen_bus1, req.gen_bus2, slack_bus=req.slack_bus
    )

    # Run base power flow
    try:
        run_pf_generic(net, req.flow_type)
        if not net.converged:
            raise RuntimeError("Power flow did not converge.")
    except Exception as e:
        if infeasible_msg:
            # Return a graceful infeasibility report instead of a 400
            return {
                "success": False,
                "infeasible": True,
                "infeasible_message": infeasible_msg,
                "total_load_mw": total_load,
                "recommendation": infeasible_msg,
                "pre_overloads_count": 0,
                "post_overloads_count": 0,
                "pre_overloaded_list": [],
                "post_overloaded_list": [],
                "line_detail_table": [],
                "pre_flows_vis": [],
                "post_flows_vis": [],
                "runtime_s": 0.0,
                "iterations": 0,
                "generation_short": generation_short,
            }
        raise HTTPException(status_code=400, detail=f"Base {req.flow_type} power flow failed: {str(e)}")

    flows_base = get_flows(net)
    slack_base = float(net.res_ext_grid["p_mw"].iloc[0])
    cost_base = get_cost(net.gen["p_mw"].values, slack_base, *c_args)
    limits = get_line_limits(net)
    congested_base = np.where(np.abs(flows_base) > limits)[0]

    # Run optimization solver
    n_gens = len(net.gen)
    active_idx = list(range(n_gens))
    base_dispatch = net.gen["p_mw"].values.copy()
    solver_name = req.solver.upper()

    try:
        if solver_name in ("PSO",):
            p_final, runtime, iters, net_opt = run_pso_with_scope(
                net, active_idx, base_dispatch, pmin, pmax, c_args, flow_type=req.flow_type, max_iter=12, swarm_size=20)
        elif solver_name == "GWO":
            p_final, runtime, iters, net_opt = run_gwo_with_scope(
                net, active_idx, base_dispatch, pmin, pmax, c_args, flow_type=req.flow_type, max_iter=12, swarm_size=20)
        elif solver_name == "TLBO":
            p_final, runtime, iters, net_opt = run_tlbo_with_scope(
                net, active_idx, base_dispatch, pmin, pmax, c_args, flow_type=req.flow_type, max_iter=12, swarm_size=20)
        else:
            # newton-raphson means just the AC power flow result, no meta-heuristic
            p_final = base_dispatch.copy()
            runtime = 0.001
            iters = 1
            net_opt = copy.deepcopy(net)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Solver {solver_name} failed: {str(e)}")

    flows_opt = get_flows(net_opt)
    slack_opt = float(net_opt.res_ext_grid["p_mw"].iloc[0])
    cost_opt = get_cost(p_final, slack_opt, *c_args)
    congested_opt = np.where(np.abs(flows_opt) > limits)[0]

    # Per-line detail table
    line_detail_table = _build_line_detail_table(net, flows_base, flows_opt, limits)

    # Visual line mapping
    vis_line_indices = [0, 1, 2, 3, 4, 5, 6, 14, 15, 17]
    safe_vis = [i for i in vis_line_indices if i < len(flows_base)]
    pre_flows_vis = [float(flows_base[i]) for i in safe_vis]
    post_flows_vis = [float(flows_opt[i]) for i in safe_vis]

    max_flow_val = float(np.max(np.abs(flows_base)))
    max_flow_line = int(np.argmax(np.abs(flows_base)))
    max_flow_from = int(net.line.at[max_flow_line, "from_bus"] + 1)
    max_flow_to = int(net.line.at[max_flow_line, "to_bus"] + 1)

    total_congest_pre = float(np.sum(np.maximum(np.abs(flows_base) - limits, 0.0)))
    total_congest_post = float(np.sum(np.maximum(np.abs(flows_opt) - limits, 0.0)))

    congestion_details_pre = [
        {"line": int(i), "from_bus": int(net.line.at[i, "from_bus"]+1),
         "to_bus": int(net.line.at[i, "to_bus"]+1), "flow_mw": round(float(abs(flows_base[i])), 2),
         "loading_pct": round(float(abs(flows_base[i]))/limits[i]*100, 1)}
        for i in congested_base
    ]
    congestion_details_post = [
        {"line": int(i), "from_bus": int(net_opt.line.at[i, "from_bus"]+1),
         "to_bus": int(net_opt.line.at[i, "to_bus"]+1), "flow_mw": round(float(abs(flows_opt[i])), 2),
         "loading_pct": round(float(abs(flows_opt[i]))/limits[i]*100, 1)}
        for i in congested_opt
    ]
    # Legacy string format for backward compat
    pre_list_str = [
        f"Line {d['line']} (Bus {d['from_bus']}-{d['to_bus']}): {d['flow_mw']:.2f} MW ({d['loading_pct']}%)"
        for d in congestion_details_pre
    ]
    post_list_str = [
        f"Line {d['line']} (Bus {d['from_bus']}-{d['to_bus']}): {d['flow_mw']:.2f} MW ({d['loading_pct']}%)"
        for d in congestion_details_post
    ]

    # AI Recommendation (Nemotron/Gemini via existing LLM client)
    system_prompt = (
        "You are the NVIDIA Nemotron Grid Analyst for the IEEE 30-bus system. "
        "Analyze the power flow results below and give a concise 4-5 sentence operational plan. "
        "Identify the worst congested lines, explain the physical cause, and recommend concrete corrective actions. "
        "If there is a generation deficit, specify exactly how much load shedding is needed and at which buses. "
        "Mention whether AC Newton-Raphson or DC linear flow was used and why that matters for accuracy."
    )
    ai_payload = {
        "system": req.system, "flow_type": req.flow_type, "total_load_mw": total_load,
        "gen_bus1_mw": req.gen_bus1, "gen_bus2_mw": req.gen_bus2,
        "slack_pre_mw": slack_base, "slack_post_mw": slack_opt,
        "pre_overloads": len(congested_base), "post_overloads": len(congested_opt),
        "worst_lines_pre": pre_list_str[:5], "worst_lines_post": post_list_str[:5],
        "max_flow_mw": max_flow_val, "max_flow_bus": f"{max_flow_from}-{max_flow_to}",
        "generation_short_mw": generation_short, "solver": solver_name, "iterations": iters,
    }
    try:
        recommendation = call_agent_llm(system_prompt, ai_payload, "Nemotron Grid Analyst", response_schema="raw")
        if not isinstance(recommendation, str):
            recommendation = str(recommendation)
    except Exception:
        if infeasible_msg:
            recommendation = infeasible_msg
        elif generation_short > 0:
            recommendation = (
                f"⚠️ Generation deficit of {generation_short:.1f} MW. "
                f"Total grid capacity is ~{sum(pmax)+80:.0f} MW but load is {total_load:.1f} MW. "
                f"Shed at least {generation_short:.1f} MW at high-load buses (e.g., Bus 14 with 148.7 MW). "
                f"Method used: {req.flow_type} ({'includes reactive power' if 'AC' in req.flow_type else 'linearized, no reactive power'})."
            )
        else:
            recommendation = (
                f"✅ Grid dispatch optimised via {solver_name} ({req.flow_type}). "
                f"Congested lines reduced from {len(congested_base)} to {len(congested_opt)}. "
                f"Final dispatch: {[round(float(p),1) for p in p_final]} MW."
            )

    base_diag = get_pf_diagnostics(net)
    opt_diag = get_pf_diagnostics(net_opt)

    return {
        "success": True,
        "infeasible": bool(infeasible_msg),
        "infeasible_message": infeasible_msg or "",
        # Summary KPIs
        "total_load_mw": round(total_load, 2),
        "solve_time_s": round(runtime, 4),
        "pre_slack": round(slack_base, 3),
        "post_slack": round(slack_opt, 3),
        "pre_cost": round(cost_base, 2),
        "post_cost": round(cost_opt, 2),
        "pre_overloads_count": int(len(congested_base)),
        "post_overloads_count": int(len(congested_opt)),
        "total_congestion_pre": round(total_congest_pre, 3),
        "total_congestion_post": round(total_congest_post, 3),
        "max_flow_mw": round(max_flow_val, 3),
        "max_line_id": max_flow_line,
        "max_flow_bus_from": max_flow_from,
        "max_flow_bus_to": max_flow_to,
        "runtime_s": round(runtime, 4),
        "iterations": int(iters),
        "generation_short": round(generation_short, 2),
        # Detailed lists
        "overloaded_lines": congestion_details_pre,   # new structured format
        "pre_overloaded_list": pre_list_str,          # legacy string format
        "post_overloaded_list": post_list_str,
        "line_detail_table": line_detail_table,       # full per-line table
        # Visual animation flows
        "pre_flows_vis": pre_flows_vis,
        "post_flows_vis": post_flows_vis,
        "post_gens": [float(p) for p in p_final],
        "recommendation": recommendation,
        "base_diagnostics": base_diag,
        "opt_diagnostics": opt_diag,
    }


# ----------- IMAGE-TO-DATA OCR ENDPOINT -----------
from fastapi import UploadFile, File
import base64

@app.post("/api/image-to-data")
async def image_to_data(file: UploadFile = File(...)):
    """
    OCR an uploaded image containing grid load/generation data.
    Uses Nemotron OCR via NVIDIA API (or Gemini Vision as fallback).
    Returns structured {gen_bus1, gen_bus2, loads: [29 floats]} for user review.
    NEVER auto-runs the solver — returns data for user to confirm first.
    """
    from config.env import NVIDIA_API_KEY, GEMINI_API_KEY
    from llm.client import _openai_client as nv_client

    contents = await file.read()
    b64_img = base64.b64encode(contents).decode("utf-8")
    mime = file.content_type or "image/png"
    data_url = f"data:{mime};base64,{b64_img}"

    raw_text = ""

    # 1. Try Nemotron OCR via NVIDIA API
    if nv_client and NVIDIA_API_KEY and NVIDIA_API_KEY != "mock":
        try:
            resp = nv_client.chat.completions.create(
                model="nvidia/nemotron-ocr-v2",
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract ALL text from this image verbatim. Return only the raw extracted text, no explanations."},
                        {"type": "image_url", "image_url": {"url": data_url}}
                    ]
                }],
                max_tokens=2000
            )
            raw_text = resp.choices[0].message.content or ""
        except Exception as e:
            raw_text = ""
            print(f"[Nemotron OCR] Failed: {e}")

    # 2. Fallback: Gemini Vision
    if not raw_text and _client and GEMINI_API_KEY and GEMINI_API_KEY != "mock":
        try:
            from google.genai import types as gtypes
            vision_resp = _client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    gtypes.Content(role="user", parts=[
                        gtypes.Part.from_bytes(data=contents, mime_type=mime),
                        gtypes.Part.from_text(text="Extract ALL text from this image verbatim."),
                    ])
                ]
            )
            raw_text = vision_resp.text or ""
        except Exception as e:
            print(f"[Gemini Vision OCR] Failed: {e}")

    if not raw_text:
        raise HTTPException(status_code=422, detail="OCR failed: no text could be extracted from the image.")

    # 3. Structured extraction via LLM
    extract_prompt = (
        "You are a precise data extraction assistant. "
        "Given the raw OCR text below from an IEEE 30-bus power system problem, "
        "extract EXACTLY these fields and return ONLY valid JSON:\n"
        '{"gen_bus1": <float or null>, "gen_bus2": <float or null>, "loads": [<exactly 29 floats for buses 2-30>]}\n\n'
        "Rules:\n"
        "- loads MUST have exactly 29 values (buses 2-30). If you cannot find 29 values, return an error.\n"
        "- All MW values must be non-negative floats.\n"
        "- If gen_bus1 or gen_bus2 is not mentioned, set to null.\n"
        "- Return ONLY the JSON, no explanation.\n\n"
        f"RAW OCR TEXT:\n{raw_text}"
    )
    try:
        structured = call_agent_llm(extract_prompt, {"raw_text": raw_text}, "OCR Data Extractor", response_schema="raw")
        if not isinstance(structured, str):
            structured = json.dumps(structured)
        import re
        json_match = re.search(r'\{.*\}', structured, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON found in LLM response")
        parsed = json.loads(json_match.group(0))
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"LLM extraction failed: {str(e)}. Raw OCR: {raw_text[:300]}")

    # 4. Validate schema
    loads = parsed.get("loads", [])
    if not isinstance(loads, list) or len(loads) != 29:
        raise HTTPException(
            status_code=422,
            detail=f"Extraction error: expected exactly 29 load values, got {len(loads)}. "
                   f"Please paste values manually. Raw OCR: {raw_text[:200]}"
        )
    try:
        loads = [float(v) for v in loads]
    except Exception:
        raise HTTPException(status_code=422, detail="Load values contain non-numeric data.")
    for i, v in enumerate(loads):
        if v < 0 or v > 500:
            raise HTTPException(status_code=422, detail=f"Load at bus {i+2} = {v} MW fails sanity check (0-500 MW).")

    gen_bus1 = parsed.get("gen_bus1")
    gen_bus2 = parsed.get("gen_bus2")
    if gen_bus1 is not None:
        try: gen_bus1 = float(gen_bus1)
        except: gen_bus1 = None
    if gen_bus2 is not None:
        try: gen_bus2 = float(gen_bus2)
        except: gen_bus2 = None

    return {
        "success": True,
        "gen_bus1": gen_bus1,
        "gen_bus2": gen_bus2,
        "loads": loads,
        "raw_ocr_text": raw_text[:500],
        "warning": "⚠️ Review extracted values carefully before running the solver. OCR may misread digits."
    }
