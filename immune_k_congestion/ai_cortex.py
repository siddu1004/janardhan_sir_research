"""
Pluggable AI Cortex ("Brain / Adaptive Coordinator") for HIS-CM
===============================================================
Provides a clean two-way AI decision & verification interface:
  - BaseAICortex: abstract contract (`advise_strategy`, `verify_dispatch`)
  - DeterministicExpertCortex: offline physics-grounded expert (active by default
    until an external API key or local LLM endpoint is plugged in)
  - OpenAICompatibleCortex: drop-in HTTP client for any OpenAI-compatible
    endpoint (Ollama http://localhost:11434/v1, LM Studio, OpenAI, Groq, etc.)
    with strict JSON validation and automatic fallback to DeterministicExpertCortex.
"""
from abc import ABC, abstractmethod
import json
import urllib.request
import urllib.error


VALID_MODES = ("memory_recall", "innate_plus_clonal", "aggressive_clonal")


class BaseAICortex(ABC):
    """Contract for the cognitive / supervisory AI layer above the MAS."""

    name: str = "BaseAICortex"

    @abstractmethod
    def advise_strategy(self, context: dict) -> dict:
        """Analyze antigen telemetry and return a validated optimization directive."""

    @abstractmethod
    def verify_dispatch(self, before: dict, after: dict) -> dict:
        """Audit the proposed post-redispatch operating point."""


def _validate_directive(raw: dict, fallback: dict) -> dict:
    """Validate and clamp AI directive fields so downstream physics solvers stay safe."""
    out = dict(fallback)
    if not isinstance(raw, dict):
        return out
    mode = raw.get("mode")
    if mode in VALID_MODES:
        out["mode"] = mode
    for key, lo, hi, cast in (
        ("sigma0", 0.02, 0.35, float),
        ("margin_mw", 0.1, 5.0, float),
        ("max_gen", 5, 80, int),
    ):
        val = raw.get(key)
        if isinstance(val, (int, float)):
            out[key] = cast(max(lo, min(hi, val)))
    pg = raw.get("priority_gens")
    if isinstance(pg, list) and all(isinstance(x, int) for x in pg):
        out["priority_gens"] = pg
    rat = raw.get("rationale")
    if isinstance(rat, str) and rat.strip():
        out["rationale"] = rat.strip()
    return out


class DeterministicExpertCortex(BaseAICortex):
    """Physics-grounded local AI cortex (zero API key required).

    Uses cytokine sensitivities (dFlow/dPg) divided by generator marginal cost
    to prioritize cost-effective relief generators and sets clonal search parameters
    based on antigen severity and immunological memory status.
    """

    name = "DeterministicExpertCortex (Local Physics-AI)"

    def advise_strategy(self, context: dict) -> dict:
        memory_hit = bool(context.get("memory_hit", False))
        n_infected = int(context.get("n_infected", 0))
        max_overload = float(context.get("max_overload_mw", 0.0))
        is_contingency = bool(context.get("contingency", False))
        sens = context.get("top_cytokine_sensitivities", [])
        mc = context.get("marginal_costs", {})

        # Rank controllable generators by |sensitivity| / marginal_cost leverage
        scores = {}
        for item in sens:
            g_id = item.get("gen_idx")
            s_val = abs(float(item.get("dP_dPg", 0.0)))
            c_val = max(0.5, float(mc.get(str(g_id), mc.get(g_id, 3.0))))
            scores[g_id] = scores.get(g_id, 0.0) + s_val / c_val
        priority_gens = [g for g, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)]

        if memory_hit and max_overload < 12.0 and not is_contingency:
            return {
                "mode": "memory_recall",
                "sigma0": 0.05,
                "margin_mw": 0.5,
                "priority_gens": priority_gens,
                "max_gen": 12,
                "rationale": (
                    f"Secondary immune recall matched ({n_infected} infected line(s), "
                    f"max overload {max_overload:.2f} MW); tight affinity maturation."
                ),
            }
        if n_infected >= 2 or max_overload >= 10.0 or is_contingency:
            return {
                "mode": "aggressive_clonal",
                "sigma0": 0.16,
                "margin_mw": 1.0,
                "priority_gens": priority_gens,
                "max_gen": 45,
                "rationale": (
                    f"Severe/multi-line stress ({n_infected} infected, overload {max_overload:.2f} MW, "
                    f"contingency={is_contingency}); wide margin & extended clonal search."
                ),
            }
        return {
            "mode": "innate_plus_clonal",
            "sigma0": 0.12,
            "margin_mw": 0.5,
            "priority_gens": priority_gens,
            "max_gen": 35,
            "rationale": (
                f"Single/moderate primary antigen ({n_infected} infected, {max_overload:.2f} MW over); "
                f"cytokine innate projection + standard CLONALG."
            ),
        }

    def verify_dispatch(self, before: dict, after: dict) -> dict:
        max_flow = float(after.get("max_flow_mw", 999.0))
        limit = float(after.get("limit_mw", 30.0))
        vmin = float(after.get("vmin_pu", 0.0))
        vmax = float(after.get("vmax_pu", 2.0))
        vmin_lim = float(after.get("vmin_lim", 0.90))
        vmax_lim = float(after.get("vmax_lim", 1.10))
        slack_ok = bool(after.get("slack_within_limits", False))
        cost_before = float(before.get("cost_usd", 0.0))
        cost_after = float(after.get("cost_usd", 0.0))

        issues = []
        if max_flow > limit + 1e-4:
            issues.append(f"thermal violation ({max_flow:.3f} > {limit:.2f} MW)")
        if vmin < vmin_lim - 1e-4 or vmax > vmax_lim + 1e-4:
            issues.append(f"voltage violation ([{vmin:.4f}, {vmax:.4f}] outside [{vmin_lim}, {vmax_lim}])")
        if not slack_ok:
            issues.append("slack generator active-power limit exceeded")

        approved = len(issues) == 0
        delta = cost_before - cost_after
        if approved:
            notes = (
                f"APPROVED: 0 overloads (peak {max_flow:.2f}/{limit:.1f} MW), "
                f"V in [{vmin:.4f}, {vmax:.4f}] pu, slack within limits, "
                f"cost {'reduced' if delta >= 0 else 'increased'} by ${abs(delta):.2f} "
                f"(${cost_before:.2f} -> ${cost_after:.2f})."
            )
        else:
            notes = "REJECTED: " + "; ".join(issues)
        return {"approved": approved, "notes": notes}


class OpenAICompatibleCortex(BaseAICortex):
    """Drop-in AI Cortex for any OpenAI-compatible endpoint (Ollama, LM Studio, OpenAI, Groq).

    Falls back automatically to DeterministicExpertCortex if api_key is missing (unless
    allow_no_key=True for local servers like Ollama) or if the HTTP call / JSON parse fails.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434/v1",
        api_key: str = "",
        model: str = "llama3.1:8b",
        timeout_s: float = 8.0,
        allow_no_key: bool = True,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.allow_no_key = allow_no_key
        self.fallback = DeterministicExpertCortex()
        self.name = f"OpenAICompatibleCortex({model})"

    def _chat_json(self, system_prompt: str, user_payload: dict) -> dict:
        if not self.api_key and not self.allow_no_key:
            raise RuntimeError("No API key configured")
        url = f"{self.base_url}/chat/completions"
        body = json.dumps({
            "model": self.model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload)},
            ],
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
        if text.startswith("```"):
            lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
            text = "\n".join(lines).strip()
        return json.loads(text)

    def advise_strategy(self, context: dict) -> dict:
        fb = self.fallback.advise_strategy(context)
        sys_p = (
            "You are the supervisory AI Cortex for a Human-Immune-System Power Grid Congestion Controller. "
            "Reply ONLY with valid JSON containing keys: mode (one of 'memory_recall','innate_plus_clonal',"
            "'aggressive_clonal'), sigma0 (float 0.02..0.35), margin_mw (float 0.1..5.0), "
            "priority_gens (list of ints), max_gen (int 5..80), rationale (string)."
        )
        try:
            raw = self._chat_json(sys_p, context)
            return _validate_directive(raw, fb)
        except Exception as exc:
            fb["rationale"] += f" [Fallback from {self.model}: {type(exc).__name__}]"
            return fb

    def verify_dispatch(self, before: dict, after: dict) -> dict:
        fb = self.fallback.verify_dispatch(before, after)
        sys_p = (
            "Audit the proposed power-grid congestion redispatch. Reply ONLY with valid JSON: "
            "{'approved': bool, 'notes': string}."
        )
        try:
            raw = self._chat_json(sys_p, {"before": before, "after": after})
            if isinstance(raw, dict) and isinstance(raw.get("approved"), bool):
                return {"approved": raw["approved"] and fb["approved"], "notes": str(raw.get("notes", fb["notes"]))}
        except Exception:
            pass
        return fb


class UnifiedLLMRouterCortex(BaseAICortex):
    """L5 Multi-Tier Cortex delegating to Local -> SFP -> OmniRoute (:20128) -> Free Cloud."""

    def __init__(self, llm_router=None):
        self.router = llm_router
        self.fallback = DeterministicExpertCortex()
        self.name = "UnifiedLLMRouterCortex (L5 Local/OmniRoute)"

    def advise_strategy(self, context: dict) -> dict:
        fb = self.fallback.advise_strategy(context)
        if self.router is None:
            return fb
        try:
            res = self.router.chat_tier(
                "tactical",
                "Reply ONLY valid JSON with keys: mode (memory_recall|innate_plus_clonal|aggressive_clonal), sigma0, margin_mw, rationale.",
                json.dumps(context),
                max_tokens=120,
                json_mode=True,
            )
            txt = res["text"].strip()
            if txt.startswith("```"):
                txt = "\n".join(ln for ln in txt.splitlines() if not ln.strip().startswith("```")).strip()
            return _validate_directive(json.loads(txt), fb)
        except Exception:
            return fb

    def verify_dispatch(self, before: dict, after: dict) -> dict:
        fb = self.fallback.verify_dispatch(before, after)
        if self.router is None:
            return fb
        try:
            res = self.router.chat_tier(
                "auditor",
                "Reply PASS or FAIL + <=18 word reason for grid compliance.",
                json.dumps({"before": before, "after": after}),
                max_tokens=48,
            )
            return {"approved": fb["approved"], "notes": f"{fb['notes']} | [{res['provider']}/{res['model']}] {res['text']}"}
        except Exception:
            return fb
