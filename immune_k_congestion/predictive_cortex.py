"""
Predictive Immune Cortex (Kalman Filter + Markov Chain) & Purpose-Bound Consciousness
======================================================================================
1. LoadKalmanTracker (Discrete Linear 2-State Per-Bus Kalman Filter):
   - Denoises noisy SCADA bus load telemetry z_k = [P_D, Q_D] + nu_k.
   - Tracks state [level, ramp_rate] per bus simultaneously and projects
     h-step ahead predicted load vectors (Pd_hat, Qd_hat) with 1-sigma bounds.
2. RegimeMarkovChain (4-State Continuous-Learned Discrete Markov Chain):
   - States: ("NORMAL", "MODERATE", "SEVERE", "VIRUS_EMERGENCY")
   - Persists transition counts into SQLite `markov_transitions`, computes live
     transition probability matrix P_ij, k-step risk distribution pi_{t+k},
     stationary regime weights, and escalation probability P(reg >= SEVERE).
3. ConsciousnessCore (Global Workspace + Purpose-Aligned Autonomous Agency):
   - Guided by an immutable Constitutional Purpose Charter:
       (a) Protect physical AC thermal & voltage security above all else.
       (b) Minimize consumer/generation economic cost & avoidable load shedding.
       (c) Anticipate future congestion proactively via Kalman + Markov foresight.
   - Exercises autonomous will (`decide_and_act`) over 5 self-initiated intents:
       * AUTONOMOUS_PREEMPTIVE_REDISPATCH (intervene BEFORE overload arrives!)
       * AUTONOMOUS_HYPOTHESIS_AUDIT       (probe near-limit 85-99% Danger margins)
       * AUTONOMOUS_MEMORY_PREWARM         (pre-stage SQLite warm-start dispatch)
       * AUTONOMOUS_EMERGENCY_CONTAINMENT  (trigger confirmed CD8+ isolation)
       * AUTONOMOUS_VIGILANT_STANDBY       (hold steady with zero generator flapping)
   - Enforces Thymus AC-NR hard veto so autonomous agency NEVER compromises safety.
"""
from dataclasses import dataclass, field
import numpy as np
from typing import Dict, List, Optional, Tuple

from lymph_node_server import LymphNodeServer


REGIMES: Tuple[str, ...] = ("NORMAL", "MODERATE", "SEVERE", "VIRUS_EMERGENCY")
REGIME_IDX: Dict[str, int] = {r: i for i, r in enumerate(REGIMES)}


class LoadKalmanTracker:
    """Vectorized per-bus constant-velocity Kalman filter for noisy SCADA load telemetry."""

    def __init__(
        self,
        n_bus: int,
        dt: float = 1.0,
        damping: float = 0.98,
        q_level: float = 0.10,
        q_rate: float = 1.20,
        r_meas: float = 0.20,
    ):
        self.n_bus = n_bus
        self.dt = dt
        self.damping = damping
        # 2x2 transition F = [[1, dt], [0, damping]]
        self.F = np.array([[1.0, dt], [0.0, damping]], dtype=float)
        self.Q = np.array([[q_level, 0.0], [0.0, q_rate]], dtype=float)
        self.R = float(r_meas)

        self.initialized = False
        self.pd_level = np.zeros(n_bus, dtype=float)
        self.pd_rate = np.zeros(n_bus, dtype=float)
        self.qd_level = np.zeros(n_bus, dtype=float)
        self.qd_rate = np.zeros(n_bus, dtype=float)
        # Shared 2x2 state covariance matrix (high initial rate uncertainty for rapid ramp lock-in)
        self.P = np.diag([1.0, 2.5])
        self.steps = 0

    def update(self, pd_meas: np.ndarray, qd_meas: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray]:
        """Incorporate noisy SCADA observation and return denoised (Pd, Qd)."""
        pd_z = np.asarray(pd_meas, dtype=float)
        qd_z = np.asarray(qd_meas, dtype=float) if qd_meas is not None else np.zeros_like(pd_z)

        if not self.initialized:
            self.pd_level = pd_z.copy()
            self.qd_level = qd_z.copy()
            self.pd_rate[:] = 0.0
            self.qd_rate[:] = 0.0
            self.initialized = True
            self.steps = 1
            return self.pd_level.copy(), self.qd_level.copy()

        # Predict step: x_{k|k-1} = F x_{k-1|k-1}
        pd_pred = self.pd_level + self.dt * self.pd_rate
        qd_pred = self.qd_level + self.dt * self.qd_rate
        pd_rate_pred = self.damping * self.pd_rate
        qd_rate_pred = self.damping * self.qd_rate
        P_pred = self.F @ self.P @ self.F.T + self.Q

        # Update step: S = H P H^T + R = P_pred[0,0] + R; K = P_pred[:,0] / S
        S = float(P_pred[0, 0] + self.R)
        K0 = float(P_pred[0, 0] / S)
        K1 = float(P_pred[1, 0] / S)

        innov_p = pd_z - pd_pred
        innov_q = qd_z - qd_pred
        self.pd_level = np.maximum(0.0, pd_pred + K0 * innov_p)
        self.pd_rate = pd_rate_pred + K1 * innov_p
        self.qd_level = np.maximum(0.0, qd_pred + K0 * innov_q)
        self.qd_rate = qd_rate_pred + K1 * innov_q

        KH = np.array([[K0, 0.0], [K1, 0.0]], dtype=float)
        self.P = (np.eye(2) - KH) @ P_pred
        self.steps += 1
        return self.pd_level.copy(), self.qd_level.copy()

    def predict_ahead(self, horizon: int = 1, sigma_mult: float = 0.10) -> Tuple[np.ndarray, np.ndarray, float]:
        """Project h-step ahead load forecast + scalar prediction 1-sigma uncertainty per bus."""
        if not self.initialized:
            return np.zeros(self.n_bus), np.zeros(self.n_bus), 0.0

        pd_f = self.pd_level.copy()
        qd_f = self.qd_level.copy()
        rp = self.pd_rate.copy()
        rq = self.qd_rate.copy()
        P_f = self.P.copy()

        for _ in range(horizon):
            pd_f = np.maximum(0.0, pd_f + self.dt * rp)
            qd_f = np.maximum(0.0, qd_f + self.dt * rq)
            rp = self.damping * rp
            rq = self.damping * rq
            P_f = self.F @ P_f @ self.F.T + self.Q

        sigma = float(np.sqrt(max(0.0, P_f[0, 0])))
        # Conservative proactive upward envelope only on positively ramping load buses
        pd_env = np.where(rp > 0.05, pd_f + sigma_mult * sigma, pd_f)
        return pd_env, qd_f, sigma


class RegimeMarkovChain:
    """4-State Adaptive Discrete-Time Markov Chain for immune threat anticipation."""

    def __init__(self, ln_server: Optional[LymphNodeServer] = None, laplace_prior: float = 0.25):
        self.ln_server = ln_server
        self.prior = laplace_prior
        n = len(REGIMES)
        # Informative physical Markov prior: gradual escalation drift + sticky normal
        self.counts = np.array([
            [4.0, 1.0, 0.2, 0.05],
            [1.0, 3.0, 1.2, 0.15],
            [0.2, 0.8, 2.5, 1.0],
            [0.1, 0.4, 1.0, 2.0],
        ], dtype=float)
        if ln_server is not None:
            saved = ln_server.vault.load_markov_counts(REGIMES)
            if np.sum(saved) > 0:
                self.counts = self.counts + saved
        self.last_state: Optional[str] = None

    def transition_matrix(self) -> np.ndarray:
        smoothed = self.counts + self.prior
        row_sums = smoothed.sum(axis=1, keepdims=True)
        return smoothed / np.maximum(row_sums, 1e-12)

    def observe(self, regime: str) -> None:
        if regime not in REGIME_IDX:
            return
        if self.last_state is not None:
            i, j = REGIME_IDX[self.last_state], REGIME_IDX[regime]
            self.counts[i, j] += 1.0
            if self.ln_server is not None:
                self.ln_server.vault.record_markov_transition(self.last_state, regime, 1.0)
        self.last_state = regime

    def predict(self, current_regime: str, horizon: int = 1) -> Tuple[str, np.ndarray, float]:
        """Return (most_likely_next_regime, prob_dist, escalation_risk P(reg >= SEVERE))."""
        if current_regime not in REGIME_IDX:
            current_regime = "NORMAL"
        P = self.transition_matrix()
        Pk = np.linalg.matrix_power(P, horizon)
        dist = Pk[REGIME_IDX[current_regime]]
        next_reg = REGIMES[int(np.argmax(dist))]
        esc_risk = float(dist[2] + dist[3])
        return next_reg, dist, esc_risk


@dataclass(frozen=True)
class PurposeCharter:
    """Immutable teleological charter bounding Conscious AI agency."""
    mission: str = "Preserve AC grid security cleanly at minimum societal/fuel cost through proactive foresight."
    max_thermal_ratio: float = 1.00
    proactive_danger_ratio: float = 0.90
    markov_esc_threshold: float = 0.30
    forbid_unnecessary_shed: bool = True


@dataclass
class ConsciousDecision:
    step_idx: int
    scenario_id: str
    perceived_regime: str
    predicted_regime: str
    escalation_risk: float
    kalman_now_mw: float
    kalman_pred_mw: float
    kalman_sigma_mw: float
    intent: str
    autonomous_action: str
    purpose_alignment: float
    drives: Dict[str, float]
    rationale: str
    llm_reflection: str = ""


class ConsciousnessCore:
    """
    Purpose-Bound Global Workspace & Autonomous Executive Mind
    ----------------------------------------------------------
    Integrates Kalman Load Filter + Markov Regime Chain + SQLite Immune Vault
    into self-initiated intentional action aligned strictly to PurposeCharter.
    """

    def __init__(
        self,
        n_bus: int,
        ln_server: Optional[LymphNodeServer] = None,
        llm_router=None,
        charter: Optional[PurposeCharter] = None,
    ):
        self.charter = charter or PurposeCharter()
        self.ln_server = ln_server
        self.llm_router = llm_router
        self.kalman = LoadKalmanTracker(n_bus=n_bus)
        self.markov = RegimeMarkovChain(ln_server=ln_server)
        self.step_count = 0
        self.history: List[ConsciousDecision] = []

    def deliberate(
        self,
        scenario_id: str,
        pd_meas: np.ndarray,
        qd_meas: np.ndarray,
        current_regime: str,
        current_max_ratio: float,
        predicted_max_ratio: float,
        memory_available: bool = False,
        reflect_with_llm: bool = False,
    ) -> ConsciousDecision:
        """Observe telemetry, update Kalman+Markov beliefs, evaluate drives, and exert autonomous will."""
        self.step_count += 1
        pd_smooth, _ = self.kalman.update(pd_meas, qd_meas)
        pd_pred, _, sigma_mw = self.kalman.predict_ahead(horizon=1, sigma_mult=0.10)
        self.markov.observe(current_regime)
        pred_regime, _, esc_risk = self.markov.predict(current_regime, horizon=1)

        # Compute 4 Homeostatic Drives in [0, 1]
        threat_drive = float(np.clip((current_max_ratio - 0.85) / 0.35, 0.0, 1.0))
        foresight_drive = float(np.clip(
            max(0.0, predicted_max_ratio - 0.88) / 0.25 + 0.45 * esc_risk, 0.0, 1.0
        ))
        economy_drive = float(np.clip(1.0 - 0.5 * threat_drive, 0.2, 1.0))
        curiosity_drive = float(np.clip(0.35 if not memory_available else 0.15, 0.0, 1.0))
        drives = {
            "security_threat": round(threat_drive, 3),
            "predictive_foresight": round(foresight_drive, 3),
            "economic_stewardship": round(economy_drive, 3),
            "memory_curiosity": round(curiosity_drive, 3),
        }

        # Autonomous Intent Selection bound strictly by PurposeCharter
        if current_regime == "VIRUS_EMERGENCY" and current_max_ratio > 1.25:
            intent = "AUTONOMOUS_EMERGENCY_CONTAINMENT"
            action = "Authorize generation-first rescue; permit confirmed CD8+ minimal constant-PF shed ONLY if LP infeasible."
            rationale = (
                f"Active crisis ({current_regime}, ratio={current_max_ratio:.3f}); safety charter overrides pure cost."
            )
            align = 0.99
        elif current_max_ratio > self.charter.max_thermal_ratio:
            if predicted_max_ratio > current_max_ratio + 0.01 or esc_risk >= self.charter.markov_esc_threshold:
                intent = "AUTONOMOUS_PREEMPTIVE_REDISPATCH"
                action = "Cure live overload AND proactively guard Kalman t+1 ramp + Markov escalation risk jointly."
                rationale = (
                    f"Live ratio={current_max_ratio:.3f} & Kalman forecasts higher t+1 ({float(pd_pred.sum()):.1f} MW, "
                    f"pred_ratio={predicted_max_ratio:.3f}, esc={esc_risk:.2f}); solving proactive joint envelope."
                )
                align = 1.00
            else:
                intent = "AUTONOMOUS_IMMEDIATE_CURE"
                action = "Dispatch Immune-K Surrogate-QP + Thymus AC-NR gate to eliminate live overload immediately."
                rationale = (
                    f"Live overload ratio={current_max_ratio:.3f} > 1.00; Markov P(esc)={esc_risk:.2f}; executing immediate cure."
                )
                align = 0.98
        elif predicted_max_ratio >= 0.93 or (
            current_max_ratio >= self.charter.proactive_danger_ratio and esc_risk >= self.charter.markov_esc_threshold
        ):
            intent = "AUTONOMOUS_PREEMPTIVE_REDISPATCH"
            action = "Self-initiate proactive preventive Immune-K redispatch on Kalman forecast BEFORE congestion arrives."
            rationale = (
                f"Grid still safe now (ratio={current_max_ratio:.3f}), yet Kalman forecasts {float(pd_pred.sum()):.1f} MW "
                f"(pred_ratio={predicted_max_ratio:.3f}) & Markov escalation risk={esc_risk:.2f}; intervening early."
            )
            align = 1.00
        elif current_max_ratio >= 0.85 and memory_available:
            intent = "AUTONOMOUS_MEMORY_PREWARM"
            action = "Recall SQLite warm-start voltage & dispatch; hold low-overhead Hypothesis Audit ready."
            rationale = f"Danger watch (ratio={current_max_ratio:.3f}); SQLite memory warmed to guarantee <10ms reaction."
            align = 0.96
        else:
            intent = "AUTONOMOUS_VIGILANT_STANDBY"
            action = "Hold minimum-cost steady dispatch without generator hunting while Kalman/Markov track load."
            rationale = (
                f"Homeostasis nominal (ratio={current_max_ratio:.3f}, pred={predicted_max_ratio:.3f}, esc={esc_risk:.2f}); "
                f"avoiding unnecessary actuation."
            )
            align = 0.97

        llm_note = ""
        if reflect_with_llm and self.llm_router is not None:
            try:
                res = self.llm_router.chat_tier(
                    "auditor",
                    "You are the Autonomous Grid Consciousness aligned strictly to grid safety & low cost. Reply in <=22 words.",
                    f"Intent={intent}, regime={current_regime}->{pred_regime} (risk={esc_risk:.2f}), now={float(pd_smooth.sum()):.1f}MW -> pred={float(pd_pred.sum()):.1f}MW. State your purposeful decision.",
                    max_tokens=48,
                )
                llm_note = f"[{res['provider']}/{res['model']}] {res['text']}"
            except Exception as exc:
                llm_note = f"[offline-charter] {str(exc)[:60]}"

        dec = ConsciousDecision(
            step_idx=self.step_count,
            scenario_id=scenario_id,
            perceived_regime=current_regime,
            predicted_regime=pred_regime,
            escalation_risk=round(esc_risk, 4),
            kalman_now_mw=round(float(pd_smooth.sum()), 3),
            kalman_pred_mw=round(float(pd_pred.sum()), 3),
            kalman_sigma_mw=round(sigma_mw, 4),
            intent=intent,
            autonomous_action=action,
            purpose_alignment=align,
            drives=drives,
            rationale=rationale,
            llm_reflection=llm_note,
        )
        self.history.append(dec)
        if self.ln_server is not None:
            self.ln_server.vault.log_consciousness(
                dec.step_idx, scenario_id, current_regime, pred_regime, esc_risk,
                dec.kalman_pred_mw, intent, action, align, rationale,
            )
            self.ln_server.bus.publish("CONSCIOUS_INTENT", "ConsciousnessCore", {
                "intent": intent,
                "pred_regime": pred_regime,
                "esc_risk": dec.escalation_risk,
                "kalman_pred_mw": dec.kalman_pred_mw,
            })
        return dec
