import os
import json
import time
import urllib.request
import numpy as np
from typing import List, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai.errors import APIError
from config.env import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TIMEOUT_S, GEMINI_MAX_RETRIES

# Global state store for worker and manager tools to query
_current_grid_state = {
    "congested_lines": [],     # List of congested line IDs (1-based ints)
    "gen_states": {},          # gen_id (str) -> {P, Pmin, Pmax, a, b, c}
    "ptdf_matrix": {},         # gen_id (str) -> {line_id (str) -> sensitivity}
    "last_bid_outcomes": {},   # gen_id (str) -> outcome text
    "pending_bids": {},        # gen_id (int) -> proposed_delta_p_mw
    "bid_justifications": {}   # gen_id (int) -> justification text
}

# ---------------------------------------------------------------------------
# Worker Agent Tools
# ---------------------------------------------------------------------------
def get_own_generator_state(gen_id: int) -> str:
    """
    Returns this generator's current output, min/max limits, and cost coefficients.
    """
    g_key = str(gen_id)
    if g_key not in _current_grid_state["gen_states"]:
        return json.dumps({"error": f"Generator {gen_id} not found."})
    return json.dumps(_current_grid_state["gen_states"][g_key])

def get_ptdf_sensitivity(gen_id: int, congested_line_ids: List[int]) -> str:
    """
    Returns this generator's PTDF sensitivity to each currently congested line.
    """
    g_key = str(gen_id)
    if g_key not in _current_grid_state["ptdf_matrix"]:
        return json.dumps({"error": f"Generator {gen_id} has no PTDF data."})
    
    sens = _current_grid_state["ptdf_matrix"][g_key]
    out = {}
    for l_id in congested_line_ids:
        out[str(l_id)] = sens.get(str(l_id), 0.0)
    return json.dumps(out)

def propose_generation_adjustment(gen_id: int, proposed_delta_p_mw: float, justification: str) -> str:
    """
    Submit a proposed delta-P bid (MW change from current output) for this generator.
    This is a PROPOSAL ONLY -- it will be validated and may be modified or rejected by the optimizer.
    """
    # Simply record the raw proposal faithfully without clamping (clamping is validator's job)
    _current_grid_state["pending_bids"][gen_id] = float(proposed_delta_p_mw)
    _current_grid_state["bid_justifications"][gen_id] = justification
    print(f"[Worker Gen {gen_id}] Bid submitted: {proposed_delta_p_mw:+.2f} MW | Justification: {justification}")
    return json.dumps({"status": "Success", "message": f"Bid of {proposed_delta_p_mw:+.2f} MW recorded."})

def get_last_bid_outcome(gen_id: int) -> str:
    """
    Returns whether this generator's last bid was accepted, capped, or rejected, and why.
    """
    g_key = str(gen_id)
    outcome = _current_grid_state["last_bid_outcomes"].get(g_key, "No previous history.")
    return json.dumps({"outcome": outcome})

# ---------------------------------------------------------------------------
# Manager Agent Tools
# ---------------------------------------------------------------------------
def get_active_generator_bids() -> str:
    """
    Returns all pending bids submitted by active Generator Agents this round.
    """
    bids = {}
    for g_id, val in _current_grid_state["pending_bids"].items():
        bids[str(g_id)] = {
            "proposed_delta_p_mw": val,
            "justification": _current_grid_state["bid_justifications"].get(g_id, "")
        }
    return json.dumps(bids)

# ---------------------------------------------------------------------------
# Structured output schema models
# ---------------------------------------------------------------------------
class ManagerDecision(BaseModel):
    algorithm: str = Field(description="Algorithm to invoke: PSO, PSO_penalty_adjusted, or fallback_deterministic")
    scoped_agents: List[str] = Field(description="Active generator IDs (as strings) to include in the scope")
    penalty_weight_override: Optional[float] = Field(None, description="Optional override for the penalty weight lambda")
    reasoning: str = Field(description="Plain-text justification for the scoping and algorithm selection")
    confidence: float = Field(description="Confidence score between 0.0 and 1.0")

class WorkerDecision(BaseModel):
    proposed_delta_p_mw: float = Field(description="Proposed change in generation output (MW)")
    justification: str = Field(description="Brief explanation of the proposal")

# ---------------------------------------------------------------------------
# LLM client invocation wrapper
# ---------------------------------------------------------------------------
_client = None
if GEMINI_API_KEY and GEMINI_API_KEY != "mock":
    _client = genai.Client(api_key=GEMINI_API_KEY)

def _call_nemotron_fallback(system_prompt: str, user_payload: dict, response_schema=None) -> str:
    api_key = os.environ.get("NVIDIA_API_KEY")
    if not api_key:
        raise ValueError("NVIDIA_API_KEY is not set. Cannot run Nemotron fallback.")
    
    print("[Nemotron Fallback] Contacting integrate.api.nvidia.com...")
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_payload)}
    ]
    
    payload = {
        "model": "nvidia/llama-3.1-nemotron-70b-instruct",
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 300
    }
    
    if response_schema and response_schema != "raw":
        payload["response_format"] = {"type": "json_object"}
        
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )
    
    with urllib.request.urlopen(req, timeout=12) as res:
        resp_data = json.loads(res.read().decode("utf-8"))
        content = resp_data["choices"][0]["message"]["content"]
        usage = resp_data.get("usage")
        if usage:
            in_t = usage.get("prompt_tokens", 0)
            out_t = usage.get("completion_tokens", 0)
            print(f"[Nemotron Token Usage] Prompt: {in_t} | Completion: {out_t} | Total: {in_t + out_t}")
        return content

def call_agent_llm(system_prompt: str, user_payload: dict, agent_name: str, response_schema=None) -> dict:
    """
    Standard entrypoint for all agent calls.
    Supports tool calling for workers and structured output for manager.
    Includes Gemini invocation, token usage logging, and auto fallback to Nemotron.
    """
    # 1. Handle Mock/Offline Mode
    if not _client:
        return _get_mock_response(agent_name, user_payload, response_schema)

    # 2. Configure Tools & Schema
    tools = []
    if "Generator" in agent_name:
        tools = [get_own_generator_state, get_ptdf_sensitivity, propose_generation_adjustment, get_last_bid_outcome]
    elif "Manager" in agent_name:
        tools = [get_active_generator_bids]

    # Prepare generate_content config
    config_args = {
        "temperature": 0.1,
    }
    if tools:
        config_args["tools"] = tools
    if response_schema:
        config_args["response_mime_type"] = "application/json"
        config_args["response_schema"] = response_schema

    # Retry loop with backoff and hard timeout
    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=system_prompt),
                types.Part.from_text(text=json.dumps(user_payload))
            ]
        )
    ]
    
    last_err = None
    for attempt in range(GEMINI_MAX_RETRIES + 1):
        try:
            response = _client.models.generate_content(
                model=GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(**config_args)
            )
            
            # Log token usage
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                in_t = response.usage_metadata.prompt_token_count
                out_t = response.usage_metadata.candidates_token_count
                print(f"[Gemini Token Usage] Prompt: {in_t} | Candidates: {out_t} | Total: {in_t + out_t}")
            
            # Check if model requested function/tool calls
            if response.function_calls:
                for call in response.function_calls:
                    # Execute local tool function
                    func_name = call.name
                    func_args = call.args
                    
                    # Resolve function reference
                    if func_name == "get_own_generator_state":
                        res = get_own_generator_state(**func_args)
                    elif func_name == "get_ptdf_sensitivity":
                        res = get_ptdf_sensitivity(**func_args)
                    elif func_name == "propose_generation_adjustment":
                        res = propose_generation_adjustment(**func_args)
                    elif func_name == "get_last_bid_outcome":
                        res = get_last_bid_outcome(**func_args)
                    elif func_name == "get_active_generator_bids":
                        res = get_active_generator_bids()
                    else:
                        res = json.dumps({"error": f"Unknown tool: {func_name}"})
                        
                    # Feed tool response back to next turn
                    pass
            
            # Parse response text to JSON or raw string
            if response_schema == "raw":
                return response.text
            elif response_schema:
                return json.loads(response.text)
            else:
                # For worker agents, if they called propose_generation_adjustment tool, we extract that bid
                gen_id_str = agent_name.split()[-1]
                try:
                    gen_id = int(gen_id_str)
                except ValueError:
                    gen_id = 0
                
                bid = _current_grid_state["pending_bids"].get(gen_id, 0.0)
                just = _current_grid_state["bid_justifications"].get(gen_id, "Standard redispatch bid.")
                return {"proposed_delta_p_mw": bid, "justification": just}
                
        except APIError as e:
            last_err = e
            print(f"[LLM Agent API Error] Attempt {attempt+1}/{GEMINI_MAX_RETRIES+1} failed: {e}")
            time.sleep(2.0 ** attempt)
        except Exception as e:
            last_err = e
            print(f"[LLM Agent Exception] Attempt {attempt+1}/{GEMINI_MAX_RETRIES+1} failed: {e}")
            time.sleep(1.5 ** attempt)
            
    # If Gemini failed, attempt NVIDIA Nemotron NIM Fallback
    print(f"[Gemini Failed] Triggering Nemotron Fallback client...")
    try:
        content = _call_nemotron_fallback(system_prompt, user_payload, response_schema)
        if response_schema == "raw":
            return content
        elif response_schema:
            return json.loads(content)
        else:
            try:
                parsed = json.loads(content)
                return parsed
            except Exception:
                return {"proposed_delta_p_mw": 0.0, "justification": content}
    except Exception as fallback_err:
        print(f"[Fallback Failed] NVIDIA Nemotron NIM failed: {fallback_err}")
        # Re-raise Gemini's original error to trigger downstream deterministic fallback
        raise RuntimeError(f"Both LLM providers failed. Gemini: {last_err} | Nemotron: {fallback_err}")

def _get_mock_response(agent_name: str, user_payload: dict, response_schema) -> dict:
    """
    Canned mock responses for offline execution mode.
    """
    if response_schema == "raw":
        prompt = user_payload.get("prompt", "").lower()
        if "compliance_history" in prompt:
            return json.dumps({
                "adjustments": {"zone_1": 1.05, "zone_2": 0.95, "zone_3": 1.10, "zone_4": 0.90, "zone_5": 1.00, "zone_6": 1.05, "zone_7": 0.95, "zone_8": 1.00},
                "reason": "Adjusted deterministic reduction targets by +/-10% to prioritize hospitals (Zone 1) and shift loads towards higher elasticity EV hubs (Zone 8)."
            })
        elif "excess_flow_mw" in prompt or "allocate targets" in prompt:
            return json.dumps({
                "allocations": {"zone_1": 0.05, "zone_2": 0.15, "zone_3": 0.20, "zone_4": 0.35, "zone_5": 0.25, "zone_6": 0.30, "zone_7": 0.25, "zone_8": 0.30},
                "reason": "Curtailed commercial offices (Zone 4) and EV charging hubs (Zone 8) to their limit while protecting hospital critical demand."
            })
        elif "report" in prompt or "incident" in prompt:
            return "Incident Report: Line 12 loading peaked at 98.4% due to localized commercial demand surge in Zone 4. Action: Manager dispatched PTDF-weighted tariff adjustments, raising Zone 4 and 6 multipliers to 2.4x. Outcome: Load response cleared flow to 92.1% in 2 steps, avoiding OPF curtailment. Lesson: High-elasticity residential sectors respond faster to early pricing signals than commercial hubs."
        elif "notify" in prompt or "notification" in prompt or "consumer" in prompt:
            if "telugu" in prompt:
                return "గ్రిడ్‌పై అధిక విద్యుత్ డిమాండ్ ఉన్నందున, దయచేసి రాబోయే 2 గంటల పాటు వాషింగ్ మెషీన్లు, గీజర్లు వంటి ఎక్కువ విద్యుత్ వాడే పరికరాలను ఉపయోగించకండి. సహకరించినందుకు ధన్యవాదాలు."
            elif "hindi" in prompt:
                return "ग्रिड पर भारी लोड के कारण, कृपया अगले 2 घंटों के लिए वाशिंग मशीन और गीजर जैसे भारी बिजली के उपकरणों का उपयोग न करें। सहयोग के लिए धन्यवाद।"
            else:
                return "Grid Alert: We are experiencing peak demand in your zone. Please postpone running heavy appliances like washing machines and EV chargers until 8:00 PM to help stabilize the network."
        else:
            return "Grid Copilot Status: The IEEE 33-bus grid is currently operating within stable parameters. Voltages range from 0.962 p.u. to 1.012 p.u."

    if "Manager" in agent_name:
        # Check system type (IEEE 30 vs 57)
        if len(user_payload.get("generator_states", {})) == 5:
            # case30 mock
            return {
                "algorithm": "PSO",
                "scoped_agents": ["4"],
                "penalty_weight_override": 20.0,
                "reasoning": "Line 16 has a severe overload at 37 MW. PTDF shows Gen 5 has a direct -1.0 sensitivity, so we isolate the active scope to Gen 5.",
                "confidence": 0.95
            }
        else:
            # case57 mock
            return {
                "algorithm": "PSO",
                "scoped_agents": ["2", "3", "4"],
                "penalty_weight_override": 20.0,
                "reasoning": "Primary overload on Line 8 at 175 MW. PTDF shows highest sensitivities on Gens 2, 3, 4, so we scope to [2, 3, 4].",
                "confidence": 0.88
            }
    else:
        # Worker agent mock
        gen_id_str = agent_name.split()[-1]
        try:
            gen_id = int(gen_id_str)
        except ValueError:
            gen_id = 0
            
        # Simulate intelligent bid based on overload and sensitivity
        # Look up congested line in payload
        congested_lines = user_payload.get("congested_lines", [16])
        g_key = str(gen_id)
        
        # Default behavior: bid a negative change if sensitivity is positive, or vice versa
        # Let's check sensitivity to first congested line
        sens_map = _current_grid_state["ptdf_matrix"].get(g_key, {})
        primary_line_id = str(congested_lines[0])
        sens = sens_map.get(primary_line_id, 0.0)
        
        # Propose simple redispatch adjustment
        if abs(sens) > 0.05:
            # Overload is flow - limit (e.g. 7 MW for case30 line 16)
            # Delta P = -overload / sensitivity
            delta_p = -7.0 / sens
            # Clip delta_p to bounds
            g_state = _current_grid_state["gen_states"].get(g_key, {"P": 30.0, "Pmin": 10.0, "Pmax": 40.0})
            cur_p = g_state["P"]
            pmin = g_state["Pmin"]
            pmax = g_state["Pmax"]
            max_delta = pmax - cur_p
            min_delta = pmin - cur_p
            delta_p = float(np.clip(delta_p, min_delta, max_delta))
        else:
            delta_p = 0.0
            
        # Record mock bid directly to pending store
        _current_grid_state["pending_bids"][gen_id] = delta_p
        justification = f"Mock bidding {delta_p:+.2f} MW based on sensitivity of {sens:.2f}."
        _current_grid_state["bid_justifications"][gen_id] = justification
        
        return {
            "proposed_delta_p_mw": delta_p,
            "justification": justification
        }
