import os
from dotenv import load_dotenv

# Load env variables from root .env
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    # Do not fail at import: llm/client.py falls back to its deterministic path when no
    # client is configured, and tests/CI must be importable without a live key.
    import warnings
    warnings.warn(
        "GEMINI_API_KEY missing - LLM calls will use the offline fallback. "
        "Copy .env.example to .env and add your key for live Gemini reasoning.",
        RuntimeWarning,
        stacklevel=2,
    )

GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_TIMEOUT_S = 8.0
GEMINI_MAX_RETRIES = 2

# Phase 1E — LLM call-pattern selection.
# "every_event"   : LLM called for every congestion event (full agentic claim, adds latency)
# "ambiguous_only": LLM called only when PTDF scope is ambiguous (cheaper, narrower claim)
# Default: ambiguous_only (Option B per master prompt).
LLM_MODE = os.environ.get("LLM_MODE", "ambiguous_only")
NVIDIA_API_KEY = os.environ.get("NVIDIA_API_KEY")

