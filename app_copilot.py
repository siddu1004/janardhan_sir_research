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
