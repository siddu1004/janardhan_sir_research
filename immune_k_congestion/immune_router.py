"""
Immune Router — Immune-KS's own AI router (role-based, failover, hedged, never blocks the solver)
===============================================================================================
Every AI element of Immune-KS asks a *role*, not a provider. Each role has its own chain of
best-fit models; the router walks the chain with a circuit breaker per upstream, optional hedging
(two upstreams in parallel, first valid answer wins), strict JSON validation, and a final
deterministic fallback supplied by the caller. The AI is never on the solver's critical path.

Roles (Immune-KS element -> chain):
  edge      fast triage of a threat                 Groq -> SFP best-fast -> Gemini -> SFP light -> local
  tactical  executor adapter (changes margins)       [Groq || Gemini] -> SFP light -> SFP groq -> local
  virus     anomaly / attack analysis (reasoning)    Gemini -> SFP best-reasoning -> SFP Cohere -> Groq -> local
  auditor   explains each decision (careful prose)   SFP Cohere -> Gemini -> SFP heavy -> Groq -> local

Upstreams: direct Groq / Gemini (keys from the environment or a .env found by walking up from this
file), the local SFP proxy (:8787, which itself reaches Groq, Gemini, Cohere, OmniRoute and local
LM Studio / Ollama models), and a local LM Studio / Ollama server when running.

Drop-in: `ImmuneRouter.chat_tier(tier, system, user, ...)` has the same contract as
`llm_router.LLMRouter.chat_tier` (returns {"provider","model","text","latency_ms"} or raises
RuntimeError), so existing call sites keep their own rule fallbacks. New code should use
`ask(role, ..., fallback=...)`, which never raises when a fallback is given.

Server mode (like the SFP proxy), OpenAI-compatible, localhost only:
    python immune_router.py serve [--port 8790]
    POST /v1/chat/completions  {"model": "immune/tactical", "messages": [...]}
    GET  /v1/models | /health
Other commands:
    python immune_router.py status        # which upstreams are configured / reachable (no AI calls)
    python immune_router.py warm          # load the pinned local models (LM Studio, Ollama)
    python immune_router.py smoke         # one real call per role
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, FIRST_COMPLETED, wait
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from llm_router import LLMRouter, REGISTRY, _http_json  # noqa: E402


# --------------------------------------------------------------------------- keys

def load_keys(start_dir: str = DIR, max_up: int = 6) -> List[str]:
    """Load KEY=VALUE pairs from every .env found walking up from `start_dir` (nearest first).
    Existing environment variables win. Returns the .env paths used (never the values)."""
    used, d = [], os.path.abspath(start_dir)
    for _ in range(max_up + 1):
        p = os.path.join(d, ".env")
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8") as fh:
                for raw in fh:
                    line = raw.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            used.append(p)
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return used


def has_real_key(env_key: str) -> bool:
    """A key counts only if it looks real (placeholders like 'xxxx' are treated as missing)."""
    v = os.environ.get(env_key, "")
    return len(v) >= 16 and not any(w in v.lower() for w in ("your", "xxx", "placeholder", "changeme"))


# --------------------------------------------------------------------------- local servers
# One pinned model per local server: LM Studio swaps models on demand (40-70 s per swap) and Ollama
# unloads idle models, so each server gets exactly one model and is asked to keep it loaded.
# Measured 2026-12-08 (warm, JSON task): qwen2.5-coder-14b ~3 s, lfm2:24b ~6 s, both valid JSON.
LOCAL_SERVERS: Dict[str, Tuple[str, str]] = {
    "lmstudio": (os.environ.get("LMSTUDIO_URL", "http://127.0.0.1:1234/v1"),
                 os.environ.get("LMSTUDIO_MODEL", "qwen2.5-coder-14b-instruct")),
    "ollama": (os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"),
               os.environ.get("OLLAMA_MODEL", "lfm2:24b")),
}
LOCAL_TIMEOUT_S = 25.0
KEEP_LOADED_S = 1800


def call_local(server: str, model: Optional[str], system: str, user: str, max_tokens: int,
               json_mode: bool, timeout_s: float) -> dict:
    """Direct call to a local LM Studio / Ollama server, asking it to keep the model loaded."""
    base, default_model = LOCAL_SERVERS[server]
    model = model or default_model
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    t0 = time.perf_counter()
    if server == "ollama":
        body = {"model": model, "messages": msgs, "stream": False, "keep_alive": f"{KEEP_LOADED_S}s",
                "options": {"temperature": 0.1, "num_predict": max_tokens}}
        if json_mode:
            body["format"] = "json"
        _, _, d = _http_json(base.rstrip("/") + "/api/chat", {"Content-Type": "application/json"}, body, timeout_s)
        text = (d.get("message") or {}).get("content", "")
    else:
        body = {"model": model, "messages": msgs, "temperature": 0.1, "max_tokens": max_tokens,
                "ttl": KEEP_LOADED_S}
        _, _, d = _http_json(base.rstrip("/") + "/chat/completions", {"Content-Type": "application/json"}, body, timeout_s)
        served = d.get("model")
        if served and served != model:
            raise RuntimeError(f"{server} served '{served}' instead of '{model}'")
        text = d["choices"][0]["message"].get("content") or ""
    return {"provider": server, "model": model, "text": text,
            "latency_ms": round((time.perf_counter() - t0) * 1e3, 1)}


def local_state() -> Dict[str, dict]:
    """Is each local server up, and is its pinned model present / loaded? (no generation)"""
    out = {}
    lm_base, lm_model = LOCAL_SERVERS["lmstudio"]
    try:
        _, _, d = _http_json(lm_base.replace("/v1", "/api/v0") + "/models", {}, None, timeout_s=2.0)
        st = {m["id"]: m.get("state") for m in d.get("data", [])}
        out["lmstudio"] = {"up": True, "model": lm_model, "present": lm_model in st, "loaded": st.get(lm_model) == "loaded"}
    except Exception:  # noqa: BLE001
        out["lmstudio"] = {"up": False, "model": lm_model}
    ol_base, ol_model = LOCAL_SERVERS["ollama"]
    try:
        _, _, tags = _http_json(ol_base.rstrip("/") + "/api/tags", {}, None, timeout_s=2.0)
        _, _, ps = _http_json(ol_base.rstrip("/") + "/api/ps", {}, None, timeout_s=2.0)
        out["ollama"] = {"up": True, "model": ol_model,
                         "present": any(m.get("name") == ol_model for m in tags.get("models", [])),
                         "loaded": any(m.get("name") == ol_model for m in ps.get("models", []))}
    except Exception:  # noqa: BLE001
        out["ollama"] = {"up": False, "model": ol_model}
    return out


def warm_local(timeout_s: float = 120.0) -> Dict[str, str]:
    """Load each pinned local model once (first load can take ~1 min) so later calls are fast."""
    res = {}
    for server in LOCAL_SERVERS:
        try:
            r = call_local(server, None, "Reply OK.", "ping", 4, False, timeout_s)
            res[server] = f"ready ({r['latency_ms']:.0f} ms)"
        except Exception as exc:  # noqa: BLE001
            res[server] = f"unavailable: {type(exc).__name__}: {str(exc)[:80]}"
    return res


# --------------------------------------------------------------------------- roles

@dataclass(frozen=True)
class Hop:
    provider: str            # key in llm_router.REGISTRY, or a LOCAL_SERVERS name
    model: Optional[str]     # None -> provider default
    timeout_s: Optional[float] = None   # overrides the role timeout (local models are slower)


@dataclass
class Role:
    name: str
    chain: Tuple[Hop, ...]
    timeout_s: float
    max_tokens: int
    hedge: bool = False      # run the first two healthy hops in parallel


LM = Hop("lmstudio", None, LOCAL_TIMEOUT_S)
OL = Hop("ollama", None, LOCAL_TIMEOUT_S)

ROLES: Dict[str, Role] = {
    "edge": Role("edge", (
        Hop("groq", "qwen/qwen3.8-27b"),
        Hop("sfp_router", "omniroute/auto/best-fast"),
        Hop("gemini", "gemini-flash-lite-latest"),
        Hop("sfp_router", "sfp/light"),
        LM,
        OL,
    ), timeout_s=5.0, max_tokens=160),
    "tactical": Role("tactical", (
        Hop("groq", "qwen/qwen3.8-27b"),
        Hop("gemini", "gemini-flash-lite-latest"),
        Hop("sfp_router", "sfp/light"),
        Hop("sfp_router", "groq/qwen/qwen3.8-27b"),
        LM,
        OL,
    ), timeout_s=6.0, max_tokens=160, hedge=True),
    "virus": Role("virus", (
        Hop("gemini", "gemini-flash-latest"),
        Hop("sfp_router", "omniroute/auto/best-reasoning"),
        Hop("sfp_router", "cohere/command-a-03-2025"),
        Hop("groq", "qwen/qwen3.8-27b"),
        LM,
        OL,
    ), timeout_s=15.0, max_tokens=400),
    "auditor": Role("auditor", (
        Hop("sfp_router", "cohere/command-a-03-2025"),
        Hop("gemini", "gemini-flash-latest"),
        Hop("sfp_router", "sfp/heavy"),
        Hop("groq", "qwen/qwen3.8-27b"),
        LM,
        OL,
    ), timeout_s=15.0, max_tokens=400),
}


# --------------------------------------------------------------------------- breaker

@dataclass
class _BreakerState:
    consecutive_failures: int = 0
    open_until: float = 0.0
    calls: int = 0
    failures: int = 0
    total_ms: float = 0.0
    last_error: str = ""


class CircuitBreaker:
    """Per-upstream breaker: opens after `threshold` consecutive failures (immediately on a rate
    limit), stays open for a cooldown, then lets one trial call through (half-open)."""

    def __init__(self, threshold: int = 2, cooldown_cloud_s: float = 30.0, cooldown_local_s: float = 10.0,
                 cooldown_ratelimit_s: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.threshold = threshold
        self.cd_cloud, self.cd_local, self.cd_rl = cooldown_cloud_s, cooldown_local_s, cooldown_ratelimit_s
        self.clock = clock
        self._s: Dict[str, _BreakerState] = {}
        self._lock = threading.Lock()

    def _st(self, key: str) -> _BreakerState:
        return self._s.setdefault(key, _BreakerState())

    def available(self, key: str) -> bool:
        with self._lock:
            return self.clock() >= self._st(key).open_until

    def success(self, key: str, ms: float) -> None:
        with self._lock:
            s = self._st(key)
            s.consecutive_failures, s.open_until = 0, 0.0
            s.calls += 1
            s.total_ms += ms

    def failure(self, key: str, err: str, local: bool) -> None:
        with self._lock:
            s = self._st(key)
            s.calls += 1
            s.failures += 1
            s.consecutive_failures += 1
            s.last_error = err[:120]
            rate_limited = "429" in err or "rate" in err.lower()
            if rate_limited:
                s.open_until = self.clock() + self.cd_rl
            elif s.consecutive_failures >= self.threshold:
                s.open_until = self.clock() + (self.cd_local if local else self.cd_cloud)

    def snapshot(self) -> Dict[str, dict]:
        now = self.clock()
        with self._lock:
            return {k: {"calls": s.calls, "failures": s.failures,
                        "mean_ms": round(s.total_ms / max(1, s.calls - s.failures), 1),
                        "open": now < s.open_until, "last_error": s.last_error}
                    for k, s in self._s.items()}


# --------------------------------------------------------------------------- json

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def parse_json_object(text: str) -> Optional[dict]:
    """Extract the first JSON object from a model reply (tolerates code fences / leading prose)."""
    t = _FENCE.sub("", (text or "").strip())
    try:
        v = json.loads(t)
        return v if isinstance(v, dict) else None
    except ValueError:
        pass
    start = t.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(t)):
            if t[i] == "{":
                depth += 1
            elif t[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        v = json.loads(t[start:i + 1])
                        return v if isinstance(v, dict) else None
                    except ValueError:
                        break
        start = t.find("{", start + 1)
    return None


# --------------------------------------------------------------------------- router

TIER_TO_ROLE = {"edge": "edge", "tactical": "tactical", "virus": "virus", "auditor": "auditor"}


class ImmuneRouter:
    """Role-based AI router for Immune-KS. `call_fn(provider, model, system, user, max_tokens,
    json_mode, timeout_s) -> {"provider","model","text","latency_ms"}` can be injected for tests."""

    def __init__(self, roles: Optional[Dict[str, Role]] = None, call_fn: Optional[Callable] = None,
                 breaker: Optional[CircuitBreaker] = None, load_env_files: bool = True):
        self.env_files = load_keys() if load_env_files else []
        self.roles = dict(roles or ROLES)
        self.breaker = breaker or CircuitBreaker()
        self._call = call_fn or self._default_call
        self._inner: Dict[float, LLMRouter] = {}
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="immune-router")
        self.stats = {"asks": 0, "answered_by_ai": 0, "fell_back": 0, "hedged": 0}

    # ----- upstream call (reuses llm_router's HTTP code; one LLMRouter per timeout, thread-safe use)
    def _inner_router(self, timeout_s: float) -> LLMRouter:
        r = self._inner.get(timeout_s)
        if r is None:
            r = self._inner[timeout_s] = LLMRouter(env_path=os.path.join(DIR, ".env"), timeout_s=timeout_s)
        return r

    def _default_call(self, provider, model, system, user, max_tokens, json_mode, timeout_s):
        if provider in LOCAL_SERVERS:
            return call_local(provider, model, system, user, max_tokens, json_mode, timeout_s)
        return self._inner_router(timeout_s).call_provider(
            provider, system, user, model=model, temperature=0.1, max_tokens=max_tokens, json_mode=json_mode)

    @staticmethod
    def _key(hop: Hop) -> str:
        model = hop.model or (LOCAL_SERVERS[hop.provider][1] if hop.provider in LOCAL_SERVERS else "auto")
        return f"{hop.provider}:{model}"

    def _usable(self, hop: Hop) -> bool:
        if hop.provider in LOCAL_SERVERS:
            return self.breaker.available(self._key(hop))
        spec = REGISTRY.get(hop.provider)
        if spec is None:
            return False
        if not spec.allow_no_key and not has_real_key(spec.env_key):
            return False
        return self.breaker.available(self._key(hop))

    def _try(self, hop: Hop, role: Role, system: str, user: str, json_mode: bool,
             validate: Optional[Callable[[dict], bool]]) -> dict:
        key = self._key(hop)
        local = hop.provider in LOCAL_SERVERS or hop.provider == "sfp_router"
        t0 = time.perf_counter()
        try:
            res = self._call(hop.provider, hop.model, system, user, role.max_tokens, json_mode,
                             hop.timeout_s or role.timeout_s)
            text = (res.get("text") or "").strip()
            if not text:
                raise RuntimeError("empty reply")
            data = None
            if json_mode:
                data = parse_json_object(text)
                if data is None:
                    raise RuntimeError("invalid JSON")
                if validate is not None and not validate(data):
                    raise RuntimeError("JSON failed validation")
            ms = (time.perf_counter() - t0) * 1e3
            self.breaker.success(key, ms)
            return {"provider": res.get("provider", hop.provider), "model": res.get("model", hop.model),
                    "text": text, "data": data, "latency_ms": round(ms, 1)}
        except Exception as exc:  # noqa: BLE001 - any upstream error means "try the next hop"
            self.breaker.failure(key, f"{type(exc).__name__}: {exc}", local)
            raise

    def ask(self, role: str, system: str, user: str, json_mode: bool = False,
            validate: Optional[Callable[[dict], bool]] = None,
            fallback: Optional[Callable[[], object]] = None) -> dict:
        """Route one request. Returns {"provider","model","text","data","latency_ms","fell_back","errors"}.
        Never raises if `fallback` is given (its return value becomes text/data, provider="fallback")."""
        r = self.roles[role]
        self.stats["asks"] += 1
        errors: List[str] = []
        hops = [h for h in r.chain if self._usable(h)]
        skipped = [self._key(h) for h in r.chain if h not in hops]

        if r.hedge and len(hops) >= 2:
            self.stats["hedged"] += 1
            first, rest = hops[:2], hops[2:]
            futs = {self._pool.submit(self._try, h, r, system, user, json_mode, validate): h for h in first}
            pending = set(futs)
            while pending:
                done, pending = wait(pending, return_when=FIRST_COMPLETED)
                for f in done:
                    try:
                        out = f.result()
                        self.stats["answered_by_ai"] += 1
                        return {**out, "fell_back": False, "errors": errors, "skipped": skipped}
                    except Exception as exc:  # noqa: BLE001
                        errors.append(f"{self._key(futs[f])}: {str(exc)[:80]}")
            hops = rest

        for h in hops:
            try:
                out = self._try(h, r, system, user, json_mode, validate)
                self.stats["answered_by_ai"] += 1
                return {**out, "fell_back": False, "errors": errors, "skipped": skipped}
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{self._key(h)}: {str(exc)[:80]}")

        if fallback is not None:
            self.stats["fell_back"] += 1
            v = fallback()
            text = v if isinstance(v, str) else json.dumps(v)
            return {"provider": "fallback", "model": "deterministic", "text": text,
                    "data": v if isinstance(v, dict) else None, "latency_ms": 0.0,
                    "fell_back": True, "errors": errors, "skipped": skipped}
        raise RuntimeError(f"Immune router: every upstream for role '{role}' failed: " + " | ".join(errors or skipped))

    # ----- drop-in for llm_router.LLMRouter.chat_tier (callers keep their own fallback on RuntimeError)
    def chat_tier(self, tier: str, system_prompt: str, user_prompt: str, temperature: float = 0.1,
                  max_tokens: int = 256, json_mode: bool = False, simulate_low_limit: bool = False) -> dict:
        out = self.ask(TIER_TO_ROLE.get(tier, "tactical"), system_prompt, user_prompt, json_mode=json_mode)
        return {"provider": out["provider"], "model": out["model"], "text": out["text"],
                "latency_ms": out["latency_ms"]}

    def status(self) -> dict:
        """Configured / reachable upstreams without making any AI call."""
        sfp_ok = False
        try:
            code, _, _ = _http_json(REGISTRY["sfp_router"].base_url.rstrip("/") + "/models", {}, None, timeout_s=2.0)
            sfp_ok = code == 200
        except Exception:  # noqa: BLE001
            pass
        return {
            "env_files": self.env_files,
            "keys": {p: has_real_key(REGISTRY[p].env_key) for p in ("groq", "gemini")},
            "sfp_proxy": sfp_ok,
            "local": local_state(),
            "roles": {n: [self._key(h) for h in r.chain] for n, r in self.roles.items()},
            "breaker": self.breaker.snapshot(),
            "stats": dict(self.stats),
        }


# --------------------------------------------------------------------------- server

def serve(port: int = 8790, router: Optional[ImmuneRouter] = None) -> None:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    rt = router or ImmuneRouter()

    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):  # quiet
            pass

        def do_GET(self):
            if self.path.rstrip("/") in ("/v1/models", "/models"):
                return self._send(200, {"object": "list", "data": [
                    {"id": f"immune/{n}", "object": "model", "owned_by": "immune-ks"} for n in rt.roles]})
            if self.path.rstrip("/") == "/health":
                return self._send(200, rt.status())
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path.rstrip("/") not in ("/v1/chat/completions", "/chat/completions"):
                return self._send(404, {"error": "not found"})
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                role = str(req.get("model", "immune/tactical")).split("/")[-1]
                if role not in rt.roles:
                    return self._send(400, {"error": f"unknown role '{role}'"})
                msgs = req.get("messages", [])
                system = "\n".join(m.get("content", "") for m in msgs if m.get("role") == "system")
                user = "\n".join(m.get("content", "") for m in msgs if m.get("role") != "system")
                json_mode = (req.get("response_format") or {}).get("type") == "json_object"
                out = rt.ask(role, system, user, json_mode=json_mode)
                return self._send(200, {
                    "id": f"immune-{int(time.time() * 1e3)}", "object": "chat.completion",
                    "model": f"{out['provider']}/{out['model']}",
                    "choices": [{"index": 0, "finish_reason": "stop",
                                 "message": {"role": "assistant", "content": out["text"]}}],
                    "immune": {"role": role, "latency_ms": out["latency_ms"], "errors": out["errors"]},
                })
            except RuntimeError as exc:
                return self._send(503, {"error": str(exc)[:400]})
            except Exception as exc:  # noqa: BLE001
                return self._send(500, {"error": f"{type(exc).__name__}: {str(exc)[:200]}"})

    threading.Thread(target=warm_local, daemon=True).start()   # load local models in the background
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Immune router on http://127.0.0.1:{port}/v1  (roles: {', '.join(rt.roles)})", flush=True)
    srv.serve_forever()


def _smoke(rt: ImmuneRouter) -> None:
    sys_p = 'You are a power-system assistant. Reply with JSON only: {"ok": true, "word": "<one word>"}.'
    for role in rt.roles:
        out = rt.ask(role, sys_p, "Name one power-system device in one word.", json_mode=True,
                     fallback=lambda: {"ok": True, "word": "rules"})
        print(f"{role:9s} -> {out['provider']}:{out['model']}  {out['latency_ms']} ms  "
              f"fell_back={out['fell_back']}  data={out['data']}  errors={len(out['errors'])}", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "serve":
        p = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8790
        serve(p)
    elif cmd == "warm":
        print(json.dumps(warm_local(), indent=2))
    elif cmd == "smoke":
        _smoke(ImmuneRouter())
    else:
        print(json.dumps(ImmuneRouter().status(), indent=2))
