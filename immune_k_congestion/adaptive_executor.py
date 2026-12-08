"""
Adaptive Immune Executor — forecast-driven fast algorithm + AI adaptation on anomalies
======================================================================================
Two timescales (user design):
  FAST LOOP (every dispatch step, milliseconds, no AI):
    1. Kalman forecaster predicts next-step load per bus; a per-bus forecast-error tracker
       (EMA of past forecast misses) gives a data-driven uncertainty band.
    2. If the current dispatch already survives "now" AND the forecast envelope -> HOLD
       (no generator hunting).
    3. Else re-dispatch with Immune-KS + tissue-damage healing for the forecast envelope
       (recruit cells before the infection grows), verified against today's load.
  SLOW LOOP (only when an ANOMALY is detected):
    - Anomalies: sudden load jump beyond forecast band, localized spike (load-shape change),
      topology change (line outage), or solver distress (infeasible / load shed).
    - An AI (LLM via LLMRouter, JSON) reads the anomaly and adapts the algorithm's settings
      (margin budget, uncertainty multiplier, forecast horizon). Output is validated + clamped.
      If the AI is unavailable, a deterministic rule-based adapter takes over.
    - Adapted settings apply from the NEXT step (AI latency never blocks the fast loop) and
      decay back to defaults after calm steps (return to homeostasis).
"""
from dataclasses import dataclass, replace
import json
import time
from typing import List, Optional

import numpy as np

from lymph_node_server import LymphNodeServer
from predictive_cortex import LoadKalmanTracker
from queen_manager import ThymusGate
from tissue_damage import heal


@dataclass(frozen=True)
class ExecParams:
    margin_budget: float = 0.05   # max per-line healing margin (tissue damage)
    sigma_mult: float = 1.0       # forecast-uncertainty band multiplier
    horizon: int = 1              # forecast steps ahead to protect
    calm_steps_to_relax: int = 3

    def clamp(self) -> "ExecParams":
        return replace(
            self,
            margin_budget=float(np.clip(self.margin_budget, 0.0, 0.20)),
            sigma_mult=float(np.clip(self.sigma_mult, 0.0, 4.0)),
            horizon=int(np.clip(self.horizon, 1, 3)),
        )


DEFAULT_PARAMS = ExecParams()


@dataclass
class StepResult:
    pg_full: np.ndarray
    action: str
    anomalies: List[str]
    params: ExecParams
    feasible_now: bool
    cost: float
    shed_mw: float
    fast_ms: float
    ai_ms: float = 0.0
    ai_source: str = ""
    ai_note: str = ""
    recall_hits: int = 0
    recall_cos_mean: float = float("nan")


class RuleAdapter:
    """Deterministic fallback adapter (also the offline ablation)."""

    name = "rules"

    def adapt(self, anomalies: List[str], ctx: dict, cur: ExecParams) -> tuple:
        p = cur
        for a in anomalies:
            if a.startswith("LOAD_JUMP"):
                p = replace(p, sigma_mult=max(p.sigma_mult, 2.5), margin_budget=max(p.margin_budget, 0.10))
            elif a.startswith("LOCAL_SPIKE"):
                p = replace(p, margin_budget=max(p.margin_budget, 0.10), sigma_mult=max(p.sigma_mult, 1.5))
            elif a.startswith("TOPOLOGY"):
                p = replace(p, margin_budget=max(p.margin_budget, 0.08), horizon=max(p.horizon, 2))
            elif a.startswith("SOLVER_DISTRESS"):
                p = replace(p, margin_budget=min(p.margin_budget, 0.03))  # do not over-tighten a stressed grid
        return p.clamp(), "rule-based adaptation"


class LLMAdapter:
    """AI adapter: LLM proposes new algorithm settings as JSON; validated + clamped; rule fallback."""

    name = "llm"
    SYSTEM = (
        "You tune a power-grid congestion algorithm after an anomaly. Reply ONLY JSON: "
        '{"margin_budget": 0..0.20, "sigma_mult": 0..4, "horizon": 1..3, "reason": "<=15 words"}. '
        "margin_budget = max safety margin on damaged lines (higher = safer, costlier). "
        "sigma_mult = how wide the load-forecast uncertainty band is. horizon = steps ahead to protect. "
        "Raise protection for sudden load jumps/spikes/outages; lower margin if the solver is distressed (shedding)."
    )

    def __init__(self, router):
        self.router = router
        self.fallback = RuleAdapter()

    def adapt(self, anomalies: List[str], ctx: dict, cur: ExecParams) -> tuple:
        user = json.dumps({"anomalies": anomalies, "context": ctx,
                           "current": {"margin_budget": cur.margin_budget, "sigma_mult": cur.sigma_mult,
                                       "horizon": cur.horizon}})
        try:
            res = self.router.chat_tier("tactical", self.SYSTEM, user, max_tokens=120, json_mode=True)
            txt = res["text"].strip()
            txt = txt[txt.find("{"): txt.rfind("}") + 1]
            d = json.loads(txt)
            p = replace(cur, margin_budget=float(d["margin_budget"]), sigma_mult=float(d["sigma_mult"]),
                        horizon=int(d["horizon"])).clamp()
            return p, f"[{res['provider']}/{res['model']}] {str(d.get('reason', ''))[:80]}"
        except Exception as exc:
            p, note = self.fallback.adapt(anomalies, ctx, cur)
            return p, f"AI unavailable ({str(exc)[:40]}) -> {note}"


_DEFAULT_ADAPTER = object()


class AdaptiveImmuneExecutor:
    def __init__(self, n_bus: int, adapter=_DEFAULT_ADAPTER, line_limit: float = 30.0, coeffs=None,
                 jump_z: float = 3.0, jump_min_frac: float = 0.03, spike_cos: float = 0.995,
                 use_forecast: bool = True, use_hold: bool = False,
                 use_damage_margins: bool = True, equal_headroom_uniform: bool = False,
                 use_recall: bool = True, ln_server=None):
        self.kalman = LoadKalmanTracker(n_bus=n_bus)
        self.adapter = RuleAdapter() if adapter is _DEFAULT_ADAPTER else adapter
        self.line_limit = line_limit
        self.coeffs = coeffs
        self.params = DEFAULT_PARAMS
        self.err_ema = np.zeros(n_bus)      # per-bus forecast error magnitude (MW)
        self.prev_forecast: Optional[np.ndarray] = None
        self.prev_pd: Optional[np.ndarray] = None
        self.prev_outages: Optional[tuple] = None
        self.calm = 0
        self.jump_z, self.jump_min_frac, self.spike_cos = jump_z, jump_min_frac, spike_cos
        self.ai_calls = 0
        self.use_forecast = use_forecast
        self.use_hold = use_hold
        self.use_damage_margins = use_damage_margins
        self.equal_headroom_uniform = equal_headroom_uniform
        self.use_recall = use_recall
        self.ln_server = (
            ln_server
            if ln_server is not None
            else LymphNodeServer(db_path=":memory:", cosine_threshold=0.995, load_existing=False)
        )

    def _forecast(self, h: int, sigma_mult: float):
        pd_h, qd_h, _ = self.kalman.predict_ahead(horizon=h, sigma_mult=0.0)
        band = sigma_mult * np.maximum(self.err_ema, 0.02 * pd_h)
        return pd_h, qd_h, pd_h + band

    def _detect(self, pd: np.ndarray, outages: tuple) -> List[str]:
        out = []
        if self.prev_forecast is not None:
            miss = float(pd.sum() - self.prev_forecast.sum())
            band = self.jump_z * max(float(np.sqrt(np.sum(self.err_ema ** 2))), 1e-6)
            if abs(miss) > max(band, self.jump_min_frac * float(pd.sum())):
                out.append(f"LOAD_JUMP({miss:+.1f}MW vs forecast)")
        if self.prev_pd is not None:
            a, b = pd, self.prev_pd
            cos = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))
            if cos < self.spike_cos:
                bus = int(np.argmax(a - b * (a.sum() / max(b.sum(), 1e-9)))) + 1
                out.append(f"LOCAL_SPIKE(bus {bus}, cos={cos:.4f})")
        if self.prev_outages is not None and outages != self.prev_outages:
            out.append(f"TOPOLOGY(outages {list(outages)})")
        return out

    def step(self, case: dict, pd: np.ndarray, qd: np.ndarray, pg_cur_ctrl: Optional[np.ndarray]) -> StepResult:
        t0 = time.perf_counter()
        br = case["branch"]
        outages = tuple(int(i) for i in np.where(br[:, 10] <= 0)[0])

        anomalies = self._detect(pd, outages)
        if self.prev_forecast is None:
            self.err_ema = 0.03 * pd
        elif not anomalies:
            # Learn uncertainty only from normal steps (anomalies would poison the band)
            self.err_ema = 0.7 * self.err_ema + 0.3 * np.abs(pd - self.prev_forecast)
        self.kalman.update(pd, qd)

        p = self.params
        pd_h, qd_h, pd_env = self._forecast(p.horizon, p.sigma_mult)
        qd_env = qd_h * np.where(pd_h > 1e-6, pd_env / np.maximum(pd_h, 1e-6), 1.0)
        pd_env = np.maximum(pd_env, pd)
        qd_env = np.maximum(qd_env, qd)

        gate_now = ThymusGate(case, line_limit=self.line_limit, coeffs=self.coeffs, pd_override=pd, qd_override=qd)
        gate_env = ThymusGate(case, line_limit=self.line_limit, coeffs=self.coeffs, pd_override=pd_env, qd_override=qd_env)
        x_cur = gate_now.enforce_treg_tolerance(
            pg_cur_ctrl if pg_cur_ctrl is not None else case["gen"][gate_now.ctrl_pos, 1])
        v_now = gate_now.verify(x_cur)
        v_env = gate_env.verify(x_cur)

        hkw = dict(
            uniform=not self.use_damage_margins,
            equal_headroom=self.equal_headroom_uniform,
            use_recall=self.use_recall,
            ln_server=self.ln_server,
        )
        shed = 0.0
        h0 = len(self.ln_server.vault.hit_cosines)
        if not self.use_forecast:
            _, rep_n, _, _ = heal(case, self.line_limit, coeffs=self.coeffs, max_margin=p.margin_budget,
                                  pd_override=pd, qd_override=qd, **hkw)
            pg_full, shed = rep_n.pg_full, rep_n.shed_mw
            action = "CURE_NOW" + ("+CD8_SHED" if shed > 1e-6 else "")
        elif self.use_hold and v_now.feasible and v_env.feasible and v_env.max_flow_ratio <= 1.0 - 0.5 * p.margin_budget:
            action, pg_full = "HOLD", v_now.pg_full
        else:
            # Recruit early: heal against the forecast envelope; must also be safe today
            _, rep_e, _, _ = heal(case, self.line_limit, coeffs=self.coeffs, max_margin=p.margin_budget,
                                  pd_override=pd_env, qd_override=qd_env, cure_escalate=False, **hkw)
            v_chk = gate_now.verify(rep_e.pg_full[gate_now.ctrl_pos]) if (rep_e.feasible and rep_e.shed_mw <= 1e-6) else None
            if v_chk is not None and v_chk.feasible:
                action, pg_full = "PREEMPTIVE_HEAL", v_chk.pg_full
            else:
                _, rep_n, _, _ = heal(case, self.line_limit, coeffs=self.coeffs, max_margin=p.margin_budget,
                                      pd_override=pd, qd_override=qd, **hkw)
                pg_full, shed = rep_n.pg_full, rep_n.shed_mw
                action = "CURE_NOW" + ("+CD8_SHED" if shed > 1e-6 else "")
        v_fin = gate_now.verify(pg_full[gate_now.ctrl_pos])
        new_cos = self.ln_server.vault.hit_cosines[h0:]
        recall_hits = len(new_cos)
        recall_cos_mean = float(np.mean(new_cos)) if new_cos else float("nan")
        if shed > 1e-6:
            anomalies.append(f"SOLVER_DISTRESS(shed {shed:.1f}MW)")
        fast_ms = (time.perf_counter() - t0) * 1e3

        ai_ms, ai_src, ai_note = 0.0, "", ""
        if anomalies and self.adapter is not None:
            self.calm = 0
            t1 = time.perf_counter()
            ctx = {"total_load_mw": round(float(pd.sum()), 1), "max_loading_now": round(v_fin.max_flow_ratio, 3),
                   "forecast_next_mw": round(float(pd_h.sum()), 1), "action": action, "shed_mw": round(shed, 2)}
            new_p, ai_note = self.adapter.adapt(anomalies, ctx, self.params)
            ai_ms = (time.perf_counter() - t1) * 1e3
            ai_src = self.adapter.name
            self.ai_calls += 1
            self.params = new_p  # applies from the NEXT step: AI never blocks the fast loop
        elif self.adapter is not None:
            self.calm += 1
            if self.calm >= self.params.calm_steps_to_relax and self.params != DEFAULT_PARAMS:
                self.params = DEFAULT_PARAMS  # homeostasis

        self.prev_forecast = self.kalman.predict_ahead(horizon=1, sigma_mult=0.0)[0]
        self.prev_pd = pd.copy()
        self.prev_outages = outages
        return StepResult(pg_full=pg_full, action=action, anomalies=anomalies, params=p,
                          feasible_now=v_fin.feasible, cost=v_fin.cost, shed_mw=shed,
                          fast_ms=fast_ms, ai_ms=ai_ms, ai_source=ai_src, ai_note=ai_note,
                          recall_hits=recall_hits, recall_cos_mean=recall_cos_mean)
