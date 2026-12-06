"""
Multi-Provider LLM Router & Vault for HIS-ACO-GA Immune MAS
===========================================================
Loads API keys from gitignored .env and routes across 4 biological AI tiers
plus Local LLMs (LM Studio / Ollama / SFP :8787) and OmniRoute (:20128/api/v1)
for low-limit / free-model automatic failover.
Never prints or serializes raw API keys.
"""
from dataclasses import dataclass, field
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, List, Optional


DIR = os.path.dirname(os.path.abspath(__file__))
_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def load_env(path: str = None) -> Dict[str, str]:
    env_path = path or os.path.join(DIR, ".env")
    loaded = {}
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                os.environ.setdefault(k, v)
                loaded[k] = v
    return loaded


@dataclass
class ProviderSpec:
    name: str
    base_url: str
    env_key: str
    models: List[str]
    kind: str = "openai"          # "openai" | "anthropic"
    tier_hint: str = "edge"
    allow_no_key: bool = False
    free_models_only: bool = False
    is_free_tier: bool = False
    verified_model: Optional[str] = field(default=None)


REGISTRY: Dict[str, ProviderSpec] = {
    # --- Local & SFP Hybrid Routers (zero API cost, private) ---
    "local_llm": ProviderSpec(
        name="local_llm",
        base_url=os.environ.get("LOCAL_LLM_URL", "http://127.0.0.1:1234/v1"),
        env_key="",
        models=["qwen2.5-coder-14b-instruct", "lfm2-24b-a2b", "lfm2:24b", "auto"],
        allow_no_key=True,
        is_free_tier=True,
        tier_hint="local offline edge",
    ),
    "sfp_router": ProviderSpec(
        name="sfp_router",
        base_url=os.environ.get("SFP_ROUTER_URL", "http://127.0.0.1:8787/v1"),
        env_key="",
        models=["auto", "sfp/normal", "sfp/heavy"],
        allow_no_key=True,
        is_free_tier=True,
        tier_hint="local/free sfp proxy",
    ),
    # --- OmniRoute Gateway on localhost:20128/api/v1 (low-limit & free/combo routing) ---
    "omni_fast": ProviderSpec(
        name="omni_fast",
        base_url=os.environ.get("OMNIROUTE_URL", "http://localhost:20128/api/v1"),
        env_key="OMNIROUTE_TOKEN",
        models=["antigravity/gemini-3.1-flash-lite", "agy/gemini-3-flash", "auto/best-fast"],
        allow_no_key=True,
        is_free_tier=True,
        tier_hint="edge/omniroute",
    ),
    "omni_free_web": ProviderSpec(
        name="omni_free_web",
        base_url=os.environ.get("OMNIROUTE_URL", "http://localhost:20128/api/v1"),
        env_key="OMNIROUTE_TOKEN",
        models=["ddgw/gpt-5.4-mini", "ddgw/tinfoil/gemma4-31b", "ddgw/mistral-small-2603", "ntw/notrack-c"],
        allow_no_key=True,
        is_free_tier=True,
        tier_hint="tactical/free-web",
    ),
    "omni_coding": ProviderSpec(
        name="omni_coding",
        base_url=os.environ.get("OMNIROUTE_URL", "http://localhost:20128/api/v1"),
        env_key="OMNIROUTE_TOKEN",
        models=["auto/best-coding", "agy/gemini-3-flash", "cohere/command-a-03-2025"],
        allow_no_key=True,
        is_free_tier=True,
        tier_hint="virus/omniroute",
    ),
    "omni_reasoning": ProviderSpec(
        name="omni_reasoning",
        base_url=os.environ.get("OMNIROUTE_URL", "http://localhost:20128/api/v1"),
        env_key="OMNIROUTE_TOKEN",
        models=["cohere/command-a-03-2025", "ddgw/tinfoil/gemma4-31b", "auto/best-reasoning"],
        allow_no_key=True,
        is_free_tier=True,
        tier_hint="auditor/omniroute",
    ),
    # --- Verified Free-Tier Direct Cloud Providers ---
    "groq": ProviderSpec(
        name="groq",
        base_url="https://api.groq.com/openai/v1",
        env_key="GROQ_API_KEY",
        models=["qwen/qwen3.8-27b", "qwen/qwen3.6-27b", "groq/compound", "openai/gpt-oss-20b"],
        is_free_tier=True,
        tier_hint="edge/tactical",
    ),
    "gemini": ProviderSpec(
        name="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        env_key="GEMINI_API_KEY",
        models=["gemini-flash-lite-latest", "gemini-flash-latest", "gemma-4-31b-it"],
        is_free_tier=True,
        tier_hint="tactical/virus",
    ),
    "cohere": ProviderSpec(
        name="cohere",
        base_url="https://api.cohere.ai/compatibility/v1",
        env_key="COHERE_API_KEY",
        models=["command-a-03-2025", "command-r-plus-08-2024", "command-r-08-2024"],
        is_free_tier=True,
        tier_hint="auditor/free",
    ),
    # --- Additional Direct Cloud Registry (auto-cooled cleanly if out of credits/402/429) ---
    "ollama_cloud": ProviderSpec(
        name="ollama_cloud",
        base_url="https://ollama.com/v1",
        env_key="OLLAMA_API_KEY",
        models=["deepseek-v4.1-flash", "qwen2.5:7b", "llama3.1:8b"],
        tier_hint="edge/tactical",
    ),
    "openai": ProviderSpec(
        name="openai",
        base_url="https://api.openai.com/v1",
        env_key="OPENAI_API_KEY",
        models=["gpt-4o-mini", "gpt-4o", "o4-mini"],
        tier_hint="virus/auditor",
    ),
    "xai_grok": ProviderSpec(
        name="xai_grok",
        base_url="https://api.x.ai/v1",
        env_key="CURSOR_GROK_API_KEY",
        models=["grok-3-mini", "grok-2-latest"],
        tier_hint="tactical/virus/auditor",
    ),
    "mistral": ProviderSpec(
        name="mistral",
        base_url="https://api.mistral.ai/v1",
        env_key="MISTRAL_API_KEY",
        models=["mistral-small-latest", "open-mistral-nemo", "mistral-large-latest"],
        tier_hint="tactical/auditor",
    ),
    "huggingface": ProviderSpec(
        name="huggingface",
        base_url="https://router.huggingface.co/v1",
        env_key="HF_TOKEN",
        models=["Qwen/Qwen2.5-7B-Instruct", "meta-llama/Llama-3.1-8B-Instruct"],
        tier_hint="edge/tactical",
    ),
    "deepinfra": ProviderSpec(
        name="deepinfra",
        base_url="https://api.deepinfra.com/v1/openai",
        env_key="DEEPINFRA_API_KEY",
        models=["meta-llama/Meta-Llama-3.1-8B-Instruct", "Qwen/Qwen2.5-7B-Instruct"],
        tier_hint="edge/tactical",
    ),
    "friendli": ProviderSpec(
        name="friendli",
        base_url="https://api.friendli.ai/serverless/v1",
        env_key="FRIENDLI_API_KEY",
        models=["meta-llama-3.1-8b-instruct", "meta-llama-3.3-70b-instruct"],
        tier_hint="edge",
    ),
    "hyperbolic": ProviderSpec(
        name="hyperbolic",
        base_url="https://api.hyperbolic.xyz/v1",
        env_key="HYPERBOLIC_API_KEY",
        models=["meta-llama/Meta-Llama-3.1-8B-Instruct", "Qwen/Qwen2.5-72B-Instruct"],
        tier_hint="edge/auditor",
    ),
    "featherless": ProviderSpec(
        name="featherless",
        base_url="https://api.featherless.ai/v1",
        env_key="FEATHERLESS_API_KEY",
        models=["Qwen/Qwen2.5-7B-Instruct", "meta-llama/Meta-Llama-3.1-8B-Instruct"],
        tier_hint="edge",
    ),
    "arcee": ProviderSpec(
        name="arcee",
        base_url="https://conductor.arcee.ai/v1",
        env_key="ARCEE_API_KEY",
        models=["auto", "virtuoso-large", "caller"],
        tier_hint="tactical",
    ),
    "morphllm": ProviderSpec(
        name="morphllm",
        base_url="https://api.morphllm.com/v1",
        env_key="MORPHLLM_API_KEY",
        models=["morph-v3-fast", "morph-v3-large"],
        tier_hint="code/utility",
    ),
    "anthropic": ProviderSpec(
        name="anthropic",
        base_url="https://api.anthropic.com/v1",
        env_key="ANTHROPIC_API_KEY",
        models=["claude-3-5-haiku-20241022", "claude-3-5-sonnet-20241022"],
        kind="anthropic",
        tier_hint="virus/auditor",
    ),
    "deepseek": ProviderSpec(
        name="deepseek",
        base_url="https://api.deepseek.com/v1",
        env_key="DEEPSEEK_API_KEY",
        models=["deepseek-chat"],
        free_models_only=True,
        tier_hint="reserved (free-only guard)",
    ),
}


# Biological AI Tier Routing:
#   Priority 1: Local runtimes (LM Studio / Ollama / SFP :8787)
#   Priority 2: Zero-Token OmniRoute (:20128/api/v1) free & combo models
#   Priority 3: Free-tier direct cloud (groq, gemini, cohere)
#   Priority 4: Full 16-provider multi-cloud automatic failover across configured .env keys
TIER_CHAINS = {
    "edge": [
        "local_llm", "sfp_router", "omni_fast", "omni_free_web",
        "groq", "gemini", "ollama_cloud", "huggingface", "friendli",
        "featherless", "deepinfra", "hyperbolic", "mistral", "openai",
    ],
    "tactical": [
        "local_llm", "sfp_router", "omni_free_web", "omni_fast",
        "gemini", "groq", "mistral", "arcee", "deepinfra",
        "huggingface", "ollama_cloud", "xai_grok", "openai", "anthropic",
    ],
    "virus": [
        "local_llm", "sfp_router", "omni_coding", "omni_free_web",
        "gemini", "cohere", "openai", "anthropic", "xai_grok",
        "mistral", "morphllm", "hyperbolic", "deepinfra",
    ],
    "auditor": [
        "local_llm", "sfp_router", "omni_free_web", "omni_reasoning",
        "cohere", "gemini", "anthropic", "openai", "mistral",
        "xai_grok", "arcee", "hyperbolic",
    ],
}


def _http_json(url: str, headers: dict, payload: Optional[dict] = None, timeout_s: float = 12.0) -> tuple:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    method = "POST" if payload is not None else "GET"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "::1"):
        with _DIRECT_OPENER.open(req, timeout=timeout_s) as resp:
            return resp.status, dict(resp.headers), json.loads(resp.read().decode("utf-8"))
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return resp.status, dict(resp.headers), json.loads(resp.read().decode("utf-8"))


def detect_local_endpoints() -> List[tuple]:
    """Quick loopback check for LM Studio (1234), Ollama (11434), and SFP Router (8787)."""
    found = []
    for name, url in [
        ("lmstudio", os.environ.get("LOCAL_LLM_URL", "http://127.0.0.1:1234/v1").rstrip("/")),
        ("ollama", "http://127.0.0.1:11434/v1"),
        ("sfp_router", os.environ.get("SFP_ROUTER_URL", "http://127.0.0.1:8787/v1").rstrip("/")),
    ]:
        try:
            probe_url = url.replace("/v1", "/api/tags") if name == "ollama" else f"{url}/models"
            _, _, data = _http_json(probe_url, {"Accept": "application/json"}, None, timeout_s=1.0)
            items = data.get("models") if name == "ollama" else data.get("data", [])
            mids = [str(m.get("name") or m.get("id") or "") for m in (items or []) if isinstance(m, dict)]
            mids = [m for m in mids if m and "embed" not in m.lower()]
            if mids:
                found.append((name, url, mids))
        except Exception:
            pass
    return found


class LLMRouter:
    """Multi-tier LLM router with quota awareness, OmniRoute (:20128) failover, and local-first routing."""

    def __init__(self, env_path: str = None, timeout_s: float = 12.0, low_limit_threshold: int = 3):
        load_env(env_path)
        self.timeout_s = timeout_s
        self.low_limit_threshold = low_limit_threshold
        self.verified_models: Dict[str, str] = {}
        self.cooldown_until: Dict[str, float] = {}
        self.stats = {"calls": 0, "failures": 0, "omniroute_failovers": 0, "by_provider": {}}

    def _get_key(self, spec: ProviderSpec) -> str:
        return os.environ.get(spec.env_key, "") if spec.env_key else ""

    def _discover_model(self, spec: ProviderSpec, key: str) -> Optional[str]:
        if spec.kind not in ("openai", "anthropic"):
            return None
        headers = {"User-Agent": "HIS-ACO-GA/1.0"}
        if spec.kind == "anthropic":
            headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
        elif key:
            headers["Authorization"] = f"Bearer {key}"
        try:
            _, _, data = _http_json(f"{spec.base_url.rstrip('/')}/models", headers, None, timeout_s=3.0)
            items = data.get("data") or data.get("models") or []
            ids = [str(it.get("id") or it.get("name", "")) for it in items if isinstance(it, dict)]
            ids = [i for i in ids if i]
            for preferred in spec.models:
                if preferred in ids or f"models/{preferred}" in ids:
                    return preferred
            skip = ("tts", "embed", "whisper", "guard", "image", "audio", "realtime", "moderation", "fable")
            for cand in ids:
                low = cand.lower()
                if any(s in low for s in skip):
                    continue
                if any(tok in low for tok in ("llama", "qwen", "deepseek", "mistral", "gemini", "command", "gpt", "gemma", "auto")):
                    return cand.replace("models/", "")
        except Exception:
            pass
        return None

    def call_provider(
        self,
        provider_name: str,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 256,
        json_mode: bool = False,
    ) -> dict:
        spec = REGISTRY[provider_name]
        key = self._get_key(spec)
        if not spec.allow_no_key and not key:
            raise RuntimeError(f"{provider_name}: missing {spec.env_key}")
        if spec.free_models_only and os.environ.get("DEEPSEEK_FREE_ONLY", "1") == "1":
            raise RuntimeError(f"{provider_name}: skipped under DEEPSEEK_FREE_ONLY=1 (use OmniRoute/Ollama/Groq)")

        base_url = spec.base_url.rstrip("/")
        chosen = model or self.verified_models.get(provider_name) or spec.models[0]

        # Dynamically resolve live local runtime URL/model if local_llm is called
        if provider_name == "local_llm":
            local_eps = detect_local_endpoints()
            local_chat = [e for e in local_eps if e[0] in ("lmstudio", "ollama")]
            if not local_chat:
                raise RuntimeError("local_llm: no live LM Studio (1234) or Ollama (11434) server")
            _, base_url, live_models = local_chat[0]
            base_url = base_url.rstrip("/")
            if not model or model not in live_models:
                chosen = live_models[0]

        t0 = time.perf_counter()
        if spec.kind == "anthropic":
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
                "User-Agent": "HIS-ACO-GA/1.0",
            }
            body = {
                "model": chosen,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            _, resp_hdrs, data = _http_json(f"{base_url}/messages", headers, body, self.timeout_s)
            text = data["content"][0]["text"].strip()
        else:
            headers = {"Content-Type": "application/json", "User-Agent": "HIS-ACO-GA/1.0"}
            if key:
                headers["Authorization"] = f"Bearer {key}"
            body = {
                "model": chosen,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            if json_mode and provider_name in ("openai", "groq", "mistral", "omni_fast", "omni_coding", "omni_reasoning"):
                body["response_format"] = {"type": "json_object"}
            _, resp_hdrs, data = _http_json(f"{base_url}/chat/completions", headers, body, self.timeout_s)
            msg = data["choices"][0]["message"]
            text = (msg.get("content") or msg.get("reasoning_content") or "").strip()

        # Check remaining quota headers; preemptively cool down direct cloud if limits get low
        for hk, hv in resp_hdrs.items():
            if "ratelimit-remaining" in hk.lower():
                try:
                    if int(hv) <= self.low_limit_threshold and not provider_name.startswith("omni_") and provider_name not in ("local_llm", "sfp_router"):
                        self.cooldown_until[provider_name] = time.time() + 45.0
                except ValueError:
                    pass

        ms = (time.perf_counter() - t0) * 1000.0
        self.verified_models[provider_name] = chosen
        self.stats["calls"] += 1
        if provider_name.startswith("omni_"):
            self.stats["omniroute_failovers"] += 1
        st = self.stats["by_provider"].setdefault(provider_name, {"calls": 0, "total_ms": 0.0})
        st["calls"] += 1
        st["total_ms"] += ms
        return {"provider": provider_name, "model": chosen, "text": text, "latency_ms": round(ms, 1)}

    def chat_tier(
        self,
        tier: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 256,
        json_mode: bool = False,
        simulate_low_limit: bool = False,
    ) -> dict:
        """Route across Local -> Free Direct -> OmniRoute (:20128/api/v1) with automatic low-limit failover."""
        now = time.time()
        errors = []
        chain = list(TIER_CHAINS[tier])
        for pname in chain:
            if simulate_low_limit and not pname.startswith("omni_") and pname not in ("local_llm", "sfp_router"):
                errors.append(f"{pname}: low_limit_bypass -> OmniRoute")
                continue
            if now < self.cooldown_until.get(pname, 0.0):
                continue
            try:
                return self.call_provider(
                    pname, system_prompt, user_prompt,
                    temperature=temperature, max_tokens=max_tokens, json_mode=json_mode,
                )
            except Exception as exc:
                self.stats["failures"] += 1
                self.cooldown_until[pname] = now + (5.0 if pname in ("local_llm", "sfp_router") else 60.0)
                errors.append(f"{pname}: {str(exc)[:80]}")
        raise RuntimeError(f"All providers in tier '{tier}' failed: " + " | ".join(errors))

    def probe_all(self, include_paid: bool = False) -> List[dict]:
        """Safe live endpoint probe across local, OmniRoute (:20128), SFP (:8787), and free cloud."""
        results = []
        local_eps = {e[0]: e for e in detect_local_endpoints()}
        for pname, spec in REGISTRY.items():
            if not include_paid and not spec.is_free_tier and not spec.free_models_only:
                continue
            key = self._get_key(spec)
            if spec.free_models_only and os.environ.get("DEEPSEEK_FREE_ONLY", "1") == "1":
                results.append({
                    "provider": pname, "tier": spec.tier_hint, "status": "SKIPPED_GUARD",
                    "model": "-", "latency_ms": None, "note": "DEEPSEEK_FREE_ONLY=1 (DeepSeek open models run on OmniRoute/Local)"
                })
                continue
            if pname == "local_llm" and not any(k in local_eps for k in ("lmstudio", "ollama")):
                results.append({
                    "provider": pname, "tier": spec.tier_hint, "status": "OFFLINE_LOCAL",
                    "model": "-", "latency_ms": None, "note": "Start LM Studio (:1234) or Ollama (:11434) for offline tier"
                })
                continue
            if pname == "sfp_router" and "sfp_router" not in local_eps:
                results.append({
                    "provider": pname, "tier": spec.tier_hint, "status": "OFFLINE_PROXY",
                    "model": "-", "latency_ms": None, "note": "Run python run_router.py or sfp_route.py serve for :8787"
                })
                continue
            if not spec.allow_no_key and not key:
                results.append({
                    "provider": pname, "tier": spec.tier_hint, "status": "NO_KEY",
                    "model": "-", "latency_ms": None, "note": f"Missing {spec.env_key}"
                })
                continue

            candidates = list(spec.models)
            discovered = self._discover_model(spec, key)
            if discovered and discovered not in candidates and not pname.startswith("omni_"):
                candidates.append(discovered)

            last_err = ""
            ok_res = None
            for cand in candidates[:4]:
                try:
                    ok_res = self.call_provider(
                        pname,
                        "Reply with one word: OK",
                        "Health check ping.",
                        model=cand,
                        temperature=0.0,
                        max_tokens=32,
                    )
                    if ok_res["text"]:
                        break
                except urllib.error.HTTPError as he:
                    msg = he.read().decode("utf-8", errors="ignore")[:100]
                    last_err = f"HTTP {he.code}: {msg}"
                    if he.code in (401, 402, 403):
                        break
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {str(exc)[:100]}"

            if ok_res is not None and ok_res.get("text"):
                results.append({
                    "provider": pname, "tier": spec.tier_hint, "status": "ONLINE",
                    "model": ok_res["model"], "latency_ms": ok_res["latency_ms"],
                    "note": f"reply={ok_res['text'][:24]!r}",
                })
            else:
                results.append({
                    "provider": pname, "tier": spec.tier_hint, "status": "FAILED",
                    "model": candidates[0] if candidates else "-", "latency_ms": None,
                    "note": last_err or "empty content",
                })
        return results

    def configured_inventory(self) -> Dict[str, dict]:
        """Return a key-free audit summary of all registered providers and their active tier assignments."""
        inv: Dict[str, dict] = {}
        local_eps = {e[0] for e in detect_local_endpoints()}
        for pname, spec in REGISTRY.items():
            has_key = bool(self._get_key(spec)) if spec.env_key else False
            if pname == "local_llm":
                configured = any(k in local_eps for k in ("lmstudio", "ollama"))
            elif pname == "sfp_router":
                configured = ("sfp_router" in local_eps)
            else:
                configured = spec.allow_no_key or has_key
            inv[pname] = {
                "configured": configured,
                "env_key": spec.env_key or None,
                "is_free_tier": spec.is_free_tier,
                "free_only_guard": spec.free_models_only,
                "tier_hint": spec.tier_hint,
                "default_model": spec.models[0] if spec.models else None,
                "in_chains": [t for t, chain in TIER_CHAINS.items() if pname in chain],
            }
        return inv


if __name__ == "__main__":
    import sys
    router = LLMRouter(timeout_s=12.0)
    if "--probe" in sys.argv:
        include_paid = "--all" in sys.argv
        res = router.probe_all(include_paid=include_paid)
        out_dir = os.path.join(DIR, "results")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "llm_probe_results.json")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=2)
        print(f"{'Provider':<14} | {'Status':<14} | {'Latency':<9} | {'Model':<38} | Note")
        print("-" * 115)
        for r in res:
            lat = f"{r['latency_ms']:.0f} ms" if r["latency_ms"] is not None else "-"
            print(f"{r['provider']:<14} | {r['status']:<14} | {lat:<9} | {r['model']:<38} | {r['note'][:60]}")
        print(f"\nSaved probe results to {out_path}")
    elif "--test-tiers" in sys.argv:
        for tier in ("edge", "tactical", "virus", "auditor"):
            out = router.chat_tier(tier, "Reply with OK.", f"Ping for tier {tier}", max_tokens=24)
            print(f"[{tier:<8}] -> {out['provider']} / {out['model']} ({out['latency_ms']} ms): {out['text']!r}")
        low = router.chat_tier("edge", "Reply with OK.", "Low-limit failover test", max_tokens=24, simulate_low_limit=True)
        print(f"[low-lim ] -> {low['provider']} / {low['model']} ({low['latency_ms']} ms): {low['text']!r}")
