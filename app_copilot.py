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

app = FastAPI(title="Grid Pulse MAS-PSO Congestion Copilot", version="2.0")

# Request Models
class UserQuery(BaseModel):
    query: str
    grid_state: dict

class UnsafeTestRequest(BaseModel):
    proposed_scope: list
    congested_line_ids: list

# Notifications In Hindi/Telugu
NOTIFICATIONS = {
    "hindi": "प्रिय ग्राहक, आपके क्षेत्र (ज़ोन) में बिजली की माँग अधिक होने के कारण टैरिफ दर को बढ़ा दिया गया है। कृपया बिजली की खपत कम करें।",
    "telugu": "ప్రియమైన వినియోగదారులారా, మీ జోన్‌లో విద్యుత్ డిమాండ్ ఎక్కువగా ఉన్నందున విద్యుత్ ఛార్జీలు పెంచబడ్డాయి. దయచేసి విద్యుత్ వినియోగాన్ని తగ్గించండి."
}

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
        
    # Standard reasoning
    response = (
        f"Detected congestion on lines: {congested_lines}. "
        f"Recommending dynamic sensitivity-scoping to isolate controllable generators. "
        f"Running active PTDF-based union-scoping will collapse the search space and speed up resolution."
    )
    
    if "how to resolve" in query or "clear" in query:
        response += (
            " Executing scoped PSO optimization is recommended. The math filter will automatically "
            "verify generator limits and check physical feasibility using Newton-Raphson approximations."
        )
        
    return {
        "response": response,
        "suggested_actions": ["Run Scoped PSO", "Check Compliance cap"]
    }

@app.post("/unsafe_controller")
def run_unsafe_controller(req: UnsafeTestRequest):
    """
    Unsafe controller test. Runs LLM proposed scope directly in load flow
    WITHOUT the mathematical Newton-Raphson feasibility guardrail.
    Shows failure rate.
    """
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
    
    # We bypass validate_llm_decision and run PSO directly
    # Since we bypass the math filter, we might run with an invalid or empty scope
    try:
        active_idx = req.proposed_scope
        converged, iters, rt, cost_final, atc_final, net_final, _ = run_pso_with_scope(
            net, active_idx, p_base, pmin, pmax, cost_args
        )
        
        # If converged is False or it failed, it simulates grid collapse
        if not converged:
            return {
                "verdict": "CRITICAL COLLAPSE",
                "converged": False,
                "reason": "Direct LLM proposed scope failed to resolve congestion. No safety guardrail was present to veto.",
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
    if lang not in NOTIFICATIONS:
        raise HTTPException(status_code=400, detail="Unsupported language. Supported: hindi, telugu")
    return {
        "language": lang,
        "notification": NOTIFICATIONS[lang]
    }

@app.post("/incident")
def log_incident(incident_data: dict):
    """
    Logs overload incidents and overrides to logs/incidents/
    """
    os.makedirs("logs/incidents", exist_ok=True)
    filename = f"logs/incidents/incident_{int(time.time())}.json"
    with open(filename, "w") as f:
        json.dump(incident_data, f, indent=4)
    return {"status": "success", "file_logged": filename}
