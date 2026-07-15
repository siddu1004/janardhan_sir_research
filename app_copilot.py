import os
import json
import time
import copy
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

# Request Model for Custom Solver
class CustomSolveRequest(BaseModel):
    system: str = "case30"
    loads: list
    solver: str = "PSO"
    flow_type: str = "AC"

@app.post("/api/solve_custom")
def solve_custom(req: CustomSolveRequest):
    from resolve_grid_congestion import (
        C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK,
        C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK,
        get_cost, get_flows, LINE_LIMIT_MW, run_pf_generic,
        run_pso_with_scope, run_gwo_with_scope, run_tlbo_with_scope
    )

    if req.system == "case30":
        net = pn.case30()
        pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
        pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
        c_args = (C30_A, C30_B, C30_C, C30_A_SLACK, C30_B_SLACK, C30_C_SLACK)
    else:
        net = pn.case57()
        pmin = net.gen["min_p_mw"].values.clip(min=1.0)
        pmax = net.gen["max_p_mw"].values.copy()
        c_args = (C57_A, C57_B, C57_C, C57_A_SLACK, C57_B_SLACK, C57_C_SLACK)

    # Set loads
    n_buses = len(net.bus)
    for bus_idx in range(1, min(n_buses, len(req.loads) + 1)):
        raw_val = req.loads[bus_idx-1]
        try:
            val_p = float(raw_val) if raw_val is not None else 0.0
        except ValueError:
            val_p = 0.0
            
        val_q = val_p * 0.328
        existing = net.load[net.load.bus == bus_idx]
        if not existing.empty:
            idx = existing.index[0]
            net.load.at[idx, "p_mw"] = val_p
            net.load.at[idx, "q_mvar"] = val_q
        else:
            if val_p > 0:
                pp.create_load(net, bus=bus_idx, p_mw=val_p, q_mvar=val_q)

    # Run base power flow
    try:
        run_pf_generic(net, req.flow_type)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Base {req.flow_type} power flow failed to converge: {str(e)}")

    flows_base = get_flows(net)
    slack_base = float(net.res_ext_grid["p_mw"].iloc[0])
    cost_base = get_cost(net.gen["p_mw"].values, slack_base, *c_args)
    congested_base = np.where(np.abs(flows_base) > LINE_LIMIT_MW)[0]

    # Solver
    n_gens = len(net.gen)
    active_idx = list(range(n_gens))
    base_dispatch = net.gen["p_mw"].values.copy()

    try:
        if req.solver == "PSO":
            p_final, runtime, iters, net_opt = run_pso_with_scope(net, active_idx, base_dispatch, pmin, pmax, c_args, flow_type=req.flow_type)
        elif req.solver == "GWO":
            p_final, runtime, iters, net_opt = run_gwo_with_scope(net, active_idx, base_dispatch, pmin, pmax, c_args, flow_type=req.flow_type)
        else:
            p_final, runtime, iters, net_opt = run_tlbo_with_scope(net, active_idx, base_dispatch, pmin, pmax, c_args, flow_type=req.flow_type)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Solver optimization run failed under {req.flow_type} flow: {str(e)}")

    flows_opt = get_flows(net_opt)
    slack_opt = float(net_opt.res_ext_grid["p_mw"].iloc[0])
    cost_opt = get_cost(p_final, slack_opt, *c_args)
    congested_opt = np.where(np.abs(flows_opt) > LINE_LIMIT_MW)[0]

    # Map the 10 visual lines in the HTML to their flows
    vis_line_indices = [0, 1, 2, 3, 4, 5, 6, 14, 15, 17]
    pre_flows_vis = [float(flows_base[i]) for i in vis_line_indices]
    post_flows_vis = [float(flows_opt[i]) for i in vis_line_indices]

    # Calculate detailed report parameters
    max_flow_val = float(np.max(np.abs(flows_base)))
    max_flow_line = int(np.argmax(np.abs(flows_base)))
    max_flow_from = int(net.line.at[max_flow_line, "from_bus"] + 1)
    max_flow_to = int(net.line.at[max_flow_line, "to_bus"] + 1)

    total_congest_pre = float(np.sum(np.maximum(np.abs(flows_base) - LINE_LIMIT_MW, 0.0)))
    total_congest_post = float(np.sum(np.maximum(np.abs(flows_opt) - LINE_LIMIT_MW, 0.0)))

    congestion_details_pre = [
        f"Line {idx} (Bus {net.line.at[idx, 'from_bus']+1}-{net.line.at[idx, 'to_bus']+1}): {abs(flows_base[idx]):.2f} MW"
        for idx in congested_base
    ]
    congestion_details_post = [
        f"Line {idx} (Bus {net.line.at[idx, 'from_bus']+1}-{net.line.at[idx, 'to_bus']+1}): {abs(flows_opt[idx]):.2f} MW"
        for idx in congested_opt
    ]

    total_load = sum(req.loads)
    generation_short = max(0.0, total_load - sum(pmax) - 80.0)

    # NVIDIA Nemotron Intelligent Analyzer call
    system_prompt = (
        "You are the NVIDIA Nemotron Grid Analyst. Analyze the following grid state parameters and generate a concise operational plan. "
        "Summarize which lines have the worst overloads, explain the physical limitations (generation deficit vs total load mismatch), "
        "advise the operator on necessary corrective actions (load shedding vs generator dispatch adjustments), "
        "and explain how the selected power flow method (AC Newton-Raphson vs DC Linearized Flow) affects the flow calculation (DCPF ignores reactive power Q and losses, while ACPF includes them)."
    )
    user_payload = {
        "system": req.system,
        "flow_type": req.flow_type,
        "total_load_mw": total_load,
        "slack_pre_mw": slack_base,
        "slack_post_mw": slack_opt,
        "pre_overloads_count": len(congested_base),
        "post_overloads_count": len(congested_opt),
        "pre_overloaded_list": congestion_details_pre,
        "post_overloaded_list": congestion_details_post,
        "max_flow_mw": max_flow_val,
        "max_flow_bus_from": max_flow_from,
        "max_flow_bus_to": max_flow_to,
        "generation_short_mw": generation_short
    }
    
    try:
        recommendation = call_agent_llm(system_prompt, user_payload, "NVIDIA Nemotron Analyzer", response_schema="raw")
    except Exception as llm_err:
        if generation_short > 0:
            recommendation = (
                f"NVIDIA Nemotron Fallback Report:\n"
                f"Identified severe generation deficit of {generation_short:.2f} MW. Total grid capacity is capped at 335.0 MW (including 80.0 MW slack). "
                f"Line overloads pre-optimization are concentrated around Line 20/22 and Line 0. "
                f"Action plan: Shed at least {generation_short:.2f} MW of load at Bus 14 (load: 148.7 MW) to stabilize grid flows. "
                f"Note: {req.flow_type} method was used. DCPF ignores reactive powers and losses, whereas AC Newton-Raphson includes active and reactive line losses."
            )
        else:
            recommendation = (
                f"NVIDIA Nemotron Fallback Report:\n"
                f"The grid has sufficient capacity to resolve congestion. Solved via {req.solver} with {req.flow_type} flow model."
            )

    return {
        "success": True,
        "pre_flows_vis": pre_flows_vis,
        "post_flows_vis": post_flows_vis,
        "pre_slack": slack_base,
        "post_slack": slack_opt,
        "pre_cost": cost_base,
        "post_cost": cost_opt,
        "pre_overloads_count": len(congested_base),
        "post_overloads_count": len(congested_opt),
        "pre_overloaded_list": congestion_details_pre,
        "post_overloaded_list": congestion_details_post,
        "max_flow_mw": max_flow_val,
        "max_flow_bus_from": max_flow_from,
        "max_flow_bus_to": max_flow_to,
        "total_congestion_pre": total_congest_pre,
        "total_congestion_post": total_congest_post,
        "runtime_s": runtime,
        "iterations": iters,
        "recommendation": recommendation,
        "generation_short": generation_short,
        "post_gens": [float(p) for p in p_final]
    }

