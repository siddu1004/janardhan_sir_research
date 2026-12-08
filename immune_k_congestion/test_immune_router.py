"""Offline tests for immune_router (fake upstreams, no network)."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from immune_router import CircuitBreaker, Hop, ImmuneRouter, Role, parse_json_object  # noqa: E402

os.environ["GROQ_API_KEY"] = "test-key-0123456789abcdef"
os.environ["GEMINI_API_KEY"] = "test-key-0123456789abcdef"


def fake(behaviour):
    """behaviour: provider -> callable() returning text or raising; records calls."""
    calls = []

    def call(provider, model, system, user, max_tokens, json_mode, timeout_s):
        calls.append(provider)
        text = behaviour[provider]()
        return {"provider": provider, "model": model, "text": text, "latency_ms": 1.0}
    return call, calls


def boom():
    raise RuntimeError("HTTP 500")


ROLE = Role("t", (Hop("groq", "a"), Hop("gemini", "b"), Hop("sfp_router", "c")), timeout_s=1, max_tokens=10)
HEDGED = Role("h", ROLE.chain, timeout_s=1, max_tokens=10, hedge=True)


class TestRouter(unittest.TestCase):
    def mk(self, behaviour, roles=None, breaker=None):
        call, calls = fake(behaviour)
        r = ImmuneRouter(roles=roles or {"t": ROLE, "h": HEDGED}, call_fn=call,
                         breaker=breaker or CircuitBreaker(), load_env_files=False)
        return r, calls

    def test_first_hop_answers(self):
        r, calls = self.mk({"groq": lambda: "hi", "gemini": boom, "sfp_router": boom})
        out = r.ask("t", "s", "u")
        self.assertEqual((out["provider"], out["fell_back"]), ("groq", False))
        self.assertEqual(calls, ["groq"])

    def test_failover_to_next_hop(self):
        r, calls = self.mk({"groq": boom, "gemini": lambda: "ok", "sfp_router": boom})
        out = r.ask("t", "s", "u")
        self.assertEqual(out["provider"], "gemini")
        self.assertEqual(len(out["errors"]), 1)

    def test_invalid_json_moves_on(self):
        r, _ = self.mk({"groq": lambda: "not json", "gemini": lambda: '```json\n{"a": 1}\n```',
                        "sfp_router": boom})
        out = r.ask("t", "s", "u", json_mode=True)
        self.assertEqual((out["provider"], out["data"]), ("gemini", {"a": 1}))

    def test_validation_rejects(self):
        r, _ = self.mk({"groq": lambda: '{"a": 1}', "gemini": lambda: '{"a": 2}', "sfp_router": boom})
        out = r.ask("t", "s", "u", json_mode=True, validate=lambda d: d["a"] == 2)
        self.assertEqual(out["provider"], "gemini")

    def test_fallback_when_all_fail(self):
        r, _ = self.mk({"groq": boom, "gemini": boom, "sfp_router": boom})
        out = r.ask("t", "s", "u", json_mode=True, fallback=lambda: {"rule": True})
        self.assertTrue(out["fell_back"])
        self.assertEqual(out["data"], {"rule": True})
        self.assertEqual(len(out["errors"]), 3)

    def test_chat_tier_raises_without_fallback(self):
        r, _ = self.mk({"groq": boom, "gemini": boom, "sfp_router": boom}, roles={"tactical": ROLE})
        with self.assertRaises(RuntimeError):
            r.chat_tier("tactical", "s", "u")

    def test_breaker_skips_dead_upstream(self):
        now = [0.0]
        br = CircuitBreaker(threshold=2, cooldown_cloud_s=30, clock=lambda: now[0])
        r, calls = self.mk({"groq": boom, "gemini": lambda: "ok", "sfp_router": boom}, breaker=br)
        r.ask("t", "s", "u")
        r.ask("t", "s", "u")          # groq fails twice -> open
        calls.clear()
        out = r.ask("t", "s", "u")
        self.assertEqual(calls, ["gemini"])
        self.assertIn("groq:a", out["skipped"])
        now[0] = 31.0                  # cooldown over -> half-open trial
        calls.clear()
        r.ask("t", "s", "u")
        self.assertEqual(calls[0], "groq")

    def test_rate_limit_opens_immediately(self):
        now = [0.0]
        br = CircuitBreaker(threshold=5, clock=lambda: now[0])

        def rl():
            raise RuntimeError("HTTP 429 Too Many Requests")
        r, calls = self.mk({"groq": rl, "gemini": lambda: "ok", "sfp_router": boom}, breaker=br)
        r.ask("t", "s", "u")
        calls.clear()
        r.ask("t", "s", "u")
        self.assertEqual(calls, ["gemini"])

    def test_hedge_returns_fastest(self):
        def slow():
            time.sleep(0.4)
            return "slow"
        r, _ = self.mk({"groq": slow, "gemini": lambda: "fast", "sfp_router": boom})
        t0 = time.perf_counter()
        out = r.ask("h", "s", "u")
        self.assertEqual(out["provider"], "gemini")
        self.assertLess(time.perf_counter() - t0, 0.35)

    def test_hedge_both_fail_then_chain(self):
        r, _ = self.mk({"groq": boom, "gemini": boom, "sfp_router": lambda: "third"})
        self.assertEqual(r.ask("h", "s", "u")["provider"], "sfp_router")

    def test_missing_key_is_skipped(self):
        old = os.environ.pop("GROQ_API_KEY")
        try:
            r, calls = self.mk({"groq": lambda: "x", "gemini": lambda: "ok", "sfp_router": boom})
            r.ask("t", "s", "u")
            self.assertEqual(calls, ["gemini"])
        finally:
            os.environ["GROQ_API_KEY"] = old

    def test_parse_json_with_prose(self):
        self.assertEqual(parse_json_object('Sure! {"x": {"y": 2}} done'), {"x": {"y": 2}})
        self.assertIsNone(parse_json_object("no json here"))


if __name__ == "__main__":
    unittest.main()
