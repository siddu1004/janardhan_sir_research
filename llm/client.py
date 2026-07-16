import os
import json
import time
import urllib.request
import numpy as np
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai.errors import APIError
from config.env import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TIMEOUT_S, GEMINI_MAX_RETRIES, NVIDIA_API_KEY, LLM_MODE
from openai import OpenAI
import openai
import pydantic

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
# Four dispatch roles assigned per generator per congestion event.
# Primary   — actively redispatched to resolve congestion (union-scoped set).
# Support   — within sensitivity threshold but secondary; first expansion pool for Rule 4b.
# Monitor-only — reports status; not dispatched (line/gen loaded but under threshold).
# Exempt    — explicitly excluded from dispatch regardless of sensitivity (Rule 2b gate).
AgentRole = Literal["Primary", "Support", "Monitor-only", "Exempt"]

class ManagerDecision(BaseModel):
    algorithm: str = Field(description="Algorithm to invoke: PSO, PSO_penalty_adjusted, or fallback_deterministic")
    scoped_agents: List[str] = Field(description="Active generator IDs (as strings) to include in the scope")
    penalty_weight_override: Optional[float] = Field(None, description="Optional override for the penalty weight lambda")
    reasoning: str = Field(description="Plain-text justification for the scoping and algorithm selection")
    confidence: float = Field(description="Confidence score between 0.0 and 1.0")
    agent_roles: Dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Per-generator role assignment. Keys are generator ID strings. "
            "Values are one of: Primary, Support, Monitor-only, Exempt."
        )
    )

class WorkerDecision(BaseModel):
    proposed_delta_p_mw: float = Field(description="Proposed change in generation output (MW)")
    justification: str = Field(description="Brief explanation of the proposal")

# ---------------------------------------------------------------------------
# LLM client initialization
# ---------------------------------------------------------------------------
_client = None
if GEMINI_API_KEY and GEMINI_API_KEY != "mock" and LLM_MODE != "mock":
    _client = genai.Client(http_options={"timeout": 8.0})

_openai_client = None
if NVIDIA_API_KEY and NVIDIA_API_KEY != "mock" and LLM_MODE != "mock":
    _openai_client = OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=NVIDIA_API_KEY,
        timeout=8.0
    )

def get_error_category(err: Exception) -> str:
    err_name = type(err).__name__.lower()
    err_str = str(err).lower()
    combined = f"{err_name} {err_str}"
    if "timeout" in combined or "timed out" in combined:
        return "Timeout"
    if "429" in combined or "rate limit" in combined or "quota" in combined:
        return "Rate Limit (429)"
    if "50" in combined or "503" in combined or "server error" in combined:
        return "Server Error (5xx)"
    if "validation" in combined or "json" in combined or "schema" in combined or "decode" in combined:
        return "Schema Validation Error"
    return f"API Error: {type(err).__name__}"

def log_llm_call(provider: str, model: str, prompt_tokens: int, completion_tokens: int, latency_s: float, success: bool, error_msg: str = None):
    os.makedirs("logs", exist_ok=True)
    log_entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "provider": provider,
        "model": model,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "latency_seconds": latency_s,
        "success": success,
        "error": error_msg
    }
    with open("logs/llm_calls.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")
    print(f"[{provider} Call] {model} | Success: {success} | Latency: {latency_s:.3f}s | Tokens: {prompt_tokens + completion_tokens} (P: {prompt_tokens}, C: {completion_tokens})")

def log_fallback_event(failed_provider: str, error_category: str, target_provider: str):
    os.makedirs("logs", exist_ok=True)
    log_entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "failed_provider": failed_provider,
        "error_category": error_category,
        "target_provider": target_provider
    }
    with open("logs/llm_fallbacks.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")
    print(f"[LLM Fallback Event] {failed_provider} failed due to {error_category} -> falling back to {target_provider}")

def get_deterministic_fallback(user_payload: dict) -> dict:
    print("[Fallback] Triggering offline deterministic fallback...")
    gen_states = user_payload.get("generator_states", {})
    if len(gen_states) == 5:
        active_scope = ["4"]
    else:
        active_scope = ["2", "3", "4"]
        
    return {
        "algorithm": "fallback_deterministic",
        "scoped_agents": active_scope,
        "penalty_weight_override": 20.0,
        "reasoning": "Fallback triggered due to LLM timeout or API failures.",
        "confidence": 0.5
    }

def call_agent_llm(system_prompt: str, user_payload: dict, agent_name: str, response_schema=None) -> dict:
    """
    Standard entrypoint for all agent calls.
    Supports tool calling for workers and structured output for manager.
    Includes Gemini invocation, token usage logging, and auto fallback to Nemotron.
    """
    # 1. Handle Mock/Offline Mode
    if not _client or GEMINI_API_KEY == "mock" or LLM_MODE == "mock":
        return _get_mock_response(agent_name, user_payload, response_schema)

    # 2. Configure Tools & Schema
    tools = []
    if "Generator" in agent_name:
        tools = [get_own_generator_state, get_ptdf_sensitivity, propose_generation_adjustment, get_last_bid_outcome]
    elif "Manager" in agent_name:
        tools = [get_active_generator_bids]

    config_args = {
        "temperature": 0.1,
    }
    if tools:
        config_args["tools"] = tools
    if response_schema:
        config_args["response_mime_type"] = "application/json"
        config_args["response_schema"] = response_schema

    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=system_prompt),
                types.Part.from_text(text=json.dumps(user_payload))
            ]
        )
    ]
    
    # --- GEMINI CALL (Attempt 1 + Schema-repair Retry) ---
    start_time = time.time()
    try:
        response = _client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(**config_args)
        )
        latency = time.time() - start_time
        
        prompt_tokens = 0
        completion_tokens = 0
        if hasattr(response, 'usage_metadata') and response.usage_metadata:
            prompt_tokens = response.usage_metadata.prompt_token_count or 0
            completion_tokens = response.usage_metadata.candidates_token_count or 0
            
        text_output = response.text
        
        # Check tool calls
        if response.function_calls:
            for call in response.function_calls:
                func_name = call.name
                func_args = call.args
                if func_name == "get_own_generator_state":
                    get_own_generator_state(**func_args)
                elif func_name == "get_ptdf_sensitivity":
                    get_ptdf_sensitivity(**func_args)
                elif func_name == "propose_generation_adjustment":
                    propose_generation_adjustment(**func_args)
                elif func_name == "get_last_bid_outcome":
                    get_last_bid_outcome(**func_args)
                elif func_name == "get_active_generator_bids":
                    get_active_generator_bids()

        if response_schema == "raw":
            parsed = text_output
        elif response_schema:
            parsed = json.loads(text_output)
            if response_schema == ManagerDecision:
                ManagerDecision(**parsed)
        else:
            gen_id_str = agent_name.split()[-1]
            try:
                gen_id = int(gen_id_str)
            except ValueError:
                gen_id = 0
            bid = _current_grid_state["pending_bids"].get(gen_id, 0.0)
            just = _current_grid_state["bid_justifications"].get(gen_id, "Standard redispatch bid.")
            parsed = {"proposed_delta_p_mw": bid, "justification": just}

        log_llm_call("Gemini", GEMINI_MODEL, prompt_tokens, completion_tokens, latency, True)
        return parsed

    except Exception as gemini_err:
        err_cat = get_error_category(gemini_err)
        # Try ONE repair retry if it's a schema validation error
        if err_cat == "Schema Validation Error" and 'text_output' in locals():
            print(f"[Gemini Schema Error] Proposed output failed validation: {gemini_err}. Retrying once...")
            retry_contents = contents + [
                types.Content(role="model", parts=[types.Part.from_text(text=text_output)]),
                types.Content(role="user", parts=[types.Part.from_text(text=f"The previous output failed validation: {str(gemini_err)}. Please correct it and output valid JSON matching the schema.")])
            ]
            retry_start = time.time()
            try:
                retry_response = _client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=retry_contents,
                    config=types.GenerateContentConfig(**config_args)
                )
                retry_latency = time.time() - retry_start
                retry_prompt_tokens = 0
                retry_completion_tokens = 0
                if hasattr(retry_response, 'usage_metadata') and retry_response.usage_metadata:
                    retry_prompt_tokens = retry_response.usage_metadata.prompt_token_count or 0
                    retry_completion_tokens = retry_response.usage_metadata.candidates_token_count or 0
                
                retry_text = retry_response.text
                if response_schema == "raw":
                    parsed = retry_text
                elif response_schema:
                    parsed = json.loads(retry_text)
                    if response_schema == ManagerDecision:
                        ManagerDecision(**parsed)
                else:
                    parsed = json.loads(retry_text)

                log_llm_call("Gemini", GEMINI_MODEL, retry_prompt_tokens, retry_completion_tokens, retry_latency, True)
                return parsed
            except Exception as retry_err:
                retry_err_cat = get_error_category(retry_err)
                log_llm_call("Gemini", GEMINI_MODEL, 0, 0, time.time() - retry_start, False, str(retry_err))
                log_fallback_event("Gemini", f"Schema Validation Error -> Retry failed: {retry_err_cat}", "NVIDIA Nemotron")
        else:
            log_llm_call("Gemini", GEMINI_MODEL, 0, 0, time.time() - start_time, False, str(gemini_err))
            log_fallback_event("Gemini", err_cat, "NVIDIA Nemotron")

    # --- NVIDIA NEMOTRON FALLBACK (Attempt 1 + Schema-repair Retry) ---
    if not _openai_client:
        log_fallback_event("NVIDIA Nemotron", "Nemotron client not configured", "Deterministic Fallback")
        return get_deterministic_fallback(user_payload)

    nem_start = time.time()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_payload)}
    ]
    if response_schema == ManagerDecision:
        schema_desc = ManagerDecision.model_json_schema()
        messages[0]["content"] += f"\n\nYou MUST return ONLY valid JSON matching this schema: {json.dumps(schema_desc)}. Do not include any markdown formatting or surrounding text."

    try:
        completion = _openai_client.chat.completions.create(
            model="nvidia/llama-3.1-nemotron-70b-instruct",
            messages=messages,
            temperature=0.6,
            top_p=0.85,
            max_tokens=1024
        )
        latency = time.time() - nem_start
        content = completion.choices[0].message.content
        
        prompt_tokens = 0
        completion_tokens = 0
        if hasattr(completion, 'usage') and completion.usage:
            prompt_tokens = completion.usage.prompt_tokens or 0
            completion_tokens = completion.usage.completion_tokens or 0

        if response_schema == "raw":
            parsed = content
        elif response_schema:
            parsed = json.loads(content)
            if response_schema == ManagerDecision:
                ManagerDecision(**parsed)
        else:
            parsed = json.loads(content)

        log_llm_call("Nemotron", "nvidia/llama-3.1-nemotron-70b-instruct", prompt_tokens, completion_tokens, latency, True)
        return parsed

    except Exception as nem_err:
        err_cat = get_error_category(nem_err)
        if err_cat == "Schema Validation Error" and 'content' in locals():
            print(f"[Nemotron Schema Error] Output failed validation: {nem_err}. Retrying once...")
            retry_messages = messages + [
                {"role": "assistant", "content": content},
                {"role": "user", "content": f"The output failed validation with error: {str(nem_err)}. Please output valid JSON strictly matching the schema."}
            ]
            retry_start = time.time()
            try:
                completion_retry = _openai_client.chat.completions.create(
                    model="nvidia/llama-3.1-nemotron-70b-instruct",
                    messages=retry_messages,
                    temperature=0.6,
                    top_p=0.85,
                    max_tokens=1024
                )
                retry_latency = time.time() - retry_start
                retry_content = completion_retry.choices[0].message.content
                
                retry_prompt_tokens = 0
                retry_completion_tokens = 0
                if hasattr(completion_retry, 'usage') and completion_retry.usage:
                    retry_prompt_tokens = completion_retry.usage.prompt_tokens or 0
                    retry_completion_tokens = completion_retry.usage.completion_tokens or 0

                if response_schema == "raw":
                    parsed = retry_content
                elif response_schema:
                    parsed = json.loads(retry_content)
                    if response_schema == ManagerDecision:
                        ManagerDecision(**parsed)
                else:
                    parsed = json.loads(retry_content)

                log_llm_call("Nemotron", "nvidia/llama-3.1-nemotron-70b-instruct", retry_prompt_tokens, retry_completion_tokens, retry_latency, True)
                return parsed
            except Exception as retry_err:
                retry_err_cat = get_error_category(retry_err)
                log_llm_call("Nemotron", "nvidia/llama-3.1-nemotron-70b-instruct", 0, 0, time.time() - retry_start, False, str(retry_err))
                log_fallback_event("NVIDIA Nemotron", f"Schema Validation Error -> Retry failed: {retry_err_cat}", "Deterministic Fallback")
        else:
            log_llm_call("Nemotron", "nvidia/llama-3.1-nemotron-70b-instruct", 0, 0, time.time() - nem_start, False, str(nem_err))
            log_fallback_event("NVIDIA Nemotron", err_cat, "Deterministic Fallback")

    return get_deterministic_fallback(user_payload)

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
            # case30 mock — 5 generators (IDs 0-4)
            return {
                "algorithm": "PSO",
                "scoped_agents": ["4"],
                "penalty_weight_override": 20.0,
                "reasoning": "Line 16 has a severe overload at 37 MW. PTDF shows Gen 5 has a direct -1.0 sensitivity, so we isolate the active scope to Gen 5.",
                "confidence": 0.95,
                "agent_roles": {
                    "-1": "Exempt",       # G1 Slack (Bus 1)
                    "0": "Primary",       # G2 Gen 1 (Bus 2)
                    "1": "Monitor-only",  # G3 Gen 2 (Bus 22)
                    "2": "Monitor-only",  # G4 Gen 3 (Bus 27)
                    "3": "Support",       # G5 Gen 4 (Bus 23)
                    "4": "Primary"        # G6 Gen 5 (Bus 13)
                }
            }
        else:
            # case57 mock — 7 generators (IDs 0-6)
            return {
                "algorithm": "PSO",
                "scoped_agents": ["2", "3", "4"],
                "penalty_weight_override": 20.0,
                "reasoning": "Primary overload on Line 8 at 175 MW. PTDF shows highest sensitivities on Gens 2, 3, 4, so we scope to [2, 3, 4].",
                "confidence": 0.88,
                "agent_roles": {
                    "-1": "Exempt",       # G1 Slack (Bus 1)
                    "0": "Monitor-only",  # G2 Gen 1 (Bus 2)
                    "1": "Support",       # Moderate sensitivity to Line 8
                    "2": "Primary",       # High PTDF to Line 8
                    "3": "Primary",       # High PTDF to Line 8
                    "4": "Primary",       # High PTDF to Line 8
                    "5": "Monitor-only",  # Low sensitivity
                    "6": "Monitor-only"   # Low sensitivity
                }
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
