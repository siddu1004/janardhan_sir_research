"""
Thymus Gate & Queen Ant Directional Stigmergic Manager
=======================================================
1. ThymusGate:
   - Hard T_reg Self-Tolerance clamp (bounds + optional ramp rates)
   - Exact AC Newton-Raphson verifier (`loadflow_nr.run_pf`) supporting
     MW/MVA limits, warm-start V_init, quadratic & non-smooth valve-point costs
2. QueenAntManager:
   - Directional Trail Vector `tau_up`, `tau_down` (fixes scalar pheromone trap so
     cheap uncongested generators like G1..G4 are never starved)
   - Economic Merit Weighting `1 / MC_g` + continuous elite centroid guidance
"""
from dataclasses import dataclass
import numpy as np
from typing import List, Optional, Sequence, Tuple

from loadflow_nr import prepare_network, run_pf, PowerFlowError


PAPER_COST_30 = [
    (0.02, 2.0, 50.0),
    (0.0175, 1.75, 60.0),
    (0.015, 1.5, 70.0),
    (0.025, 3.0, 40.0),
    (0.03, 3.5, 30.0),
    (0.02, 3.0, 20.0),
]


def evaluate_cost(
    pg: np.ndarray,
    coeffs: Sequence[Tuple[float, float, float]],
    valve_terms: Optional[Sequence[Tuple[float, float]]] = None,
    pmin: Optional[np.ndarray] = None,
) -> float:
    """Quadratic cost or Non-Smooth Valve-Point sinusoidal ripples."""
    total = 0.0
    for i, (p, (a, b, c)) in enumerate(zip(pg, coeffs)):
        pf = float(p)
        total += a * pf * pf + b * pf + c
        if valve_terms is not None and i < len(valve_terms):
            e_i, f_i = valve_terms[i]
            pm = float(pmin[i]) if pmin is not None else 0.0
            total += abs(float(e_i) * np.sin(float(f_i) * (pm - pf)))
    return float(total)


@dataclass
class VerificationResult:
    feasible: bool
    converged: bool
    pg_full: np.ndarray
    cost: float
    total_over: float
    max_flow_ratio: float
    n_viol_lines: int
    n_viol_voltage: int
    slack_ok: bool
    min_v_pu: float
    max_v_pu: float
    losses_mw: float
    penalty_score: float
    pf_res: Optional[dict]
    flow_vec: np.ndarray
    rate_vec: np.ndarray


class ThymusGate:
    """Central Thymus Negative-Selection & T_reg Self-Tolerance Gate."""

    def __init__(
        self,
        case: dict,
        line_limit: Optional[float] = 30.0,
        limit_mode: str = "MW",
        coeffs: Optional[Sequence[Tuple[float, float, float]]] = None,
        valve_terms: Optional[Sequence[Tuple[float, float]]] = None,
        load_scale: float = 1.0,
        pd_override: Optional[np.ndarray] = None,
        qd_override: Optional[np.ndarray] = None,
        poz_zones: Optional[dict] = None,
        slack_tol: float = 1e-4,
        flow_tol: float = 1e-4,
    ):
        self.case = case
        self.net = prepare_network(case)
        self.limit_mode = limit_mode.upper()
        self.load_scale = float(load_scale)
        self.pd_override = pd_override
        self.qd_override = qd_override
        self.poz_zones = poz_zones or {}
        self.slack_tol = slack_tol
        self.flow_tol = flow_tol

        gen = case["gen"]
        bus = case["bus"]
        slack_bus = int(bus[bus[:, 1] == 3, 0][0])
        self.slack_pos = int(np.where(gen[:, 0] == slack_bus)[0][0])
        self.ctrl_pos = np.array([k for k in range(len(gen)) if k != self.slack_pos], dtype=int)
        self.pmin = gen[:, 9].astype(float).copy()
        self.pmax = gen[:, 8].astype(float).copy()
        self.vmin = bus[:, 12].astype(float).copy()
        self.vmax = bus[:, 11].astype(float).copy()

        # Resolve per-branch limits from scalar `line_limit` or RATE_A (col 5)
        raw_rate = self.net["rows"][:, 5].astype(float)
        if line_limit is not None and np.ndim(line_limit) > 0:
            # Per-line limits (e.g. tissue-damage healing margins), one per in-service branch
            self.rate_vec = np.asarray(line_limit, dtype=float).copy()
            if len(self.rate_vec) != len(self.net["rows"]):
                raise ValueError("per-line limit vector must match in-service branch count")
        elif line_limit is not None:
            self.rate_vec = np.full(len(self.net["rows"]), float(line_limit), dtype=float)
        else:
            self.rate_vec = np.where(raw_rate > 0, raw_rate, 1e9)

        if coeffs is not None:
            self.coeffs = list(coeffs)
        elif "coeffs" in case:
            self.coeffs = list(case["coeffs"])
        else:
            self.coeffs = list(PAPER_COST_30[:len(gen)])
        self.valve_terms = valve_terms

        self.nr_evals = 0
        self.thymus_rejects = 0
        self.feasible_count = 0

    def enforce_treg_tolerance(
        self,
        pg_ctrl: np.ndarray,
        base_ctrl: Optional[np.ndarray] = None,
        ramp_up: Optional[np.ndarray] = None,
        ramp_down: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """Hard T_reg box, ramp, and Prohibited Operating Zone (POZ) projection."""
        lb = self.pmin[self.ctrl_pos].copy()
        ub = self.pmax[self.ctrl_pos].copy()
        if base_ctrl is not None and ramp_down is not None:
            lb = np.maximum(lb, base_ctrl - np.asarray(ramp_down, dtype=float))
        if base_ctrl is not None and ramp_up is not None:
            ub = np.minimum(ub, base_ctrl + np.asarray(ramp_up, dtype=float))
        x = np.clip(np.asarray(pg_ctrl, dtype=float), lb, np.maximum(lb, ub))
        # Snap out of any prohibited operating zones onto nearest valid edge
        for k, g_pos in enumerate(self.ctrl_pos):
            for z_lo, z_hi in self.poz_zones.get(int(g_pos), ()):
                if z_lo < x[k] < z_hi:
                    d_lo = abs(x[k] - z_lo) if z_lo >= lb[k] else 1e9
                    d_hi = abs(z_hi - x[k]) if z_hi <= ub[k] else 1e9
                    x[k] = z_lo if d_lo <= d_hi else z_hi
        return x

    def full_pg(self, pg_ctrl: np.ndarray) -> np.ndarray:
        pg = self.case["gen"][:, 1].astype(float).copy()
        pg[self.ctrl_pos] = pg_ctrl
        return pg

    def verify(
        self,
        pg_ctrl: np.ndarray,
        v_init: Optional[np.ndarray] = None,
        return_jacobian: bool = False,
        pd_override: Optional[np.ndarray] = None,
        qd_override: Optional[np.ndarray] = None,
    ) -> VerificationResult:
        """Execute exact AC-NR power flow and classify immune compatibility."""
        clamped = self.enforce_treg_tolerance(pg_ctrl)
        pg_in = self.full_pg(clamped)
        pd_use = pd_override if pd_override is not None else self.pd_override
        qd_use = qd_override if qd_override is not None else self.qd_override

        self.nr_evals += 1
        try:
            pf_res = run_pf(
                self.case,
                pg=pg_in,
                load_scale=self.load_scale,
                enforce_q_limits=None,
                V_init=v_init,
                net=self.net,
                pd_override=pd_use,
                qd_override=qd_use,
                return_jacobian=return_jacobian,
            )
        except PowerFlowError:
            self.thymus_rejects += 1
            return VerificationResult(
                feasible=False, converged=False, pg_full=pg_in, cost=1e9,
                total_over=1e6, max_flow_ratio=10.0, n_viol_lines=999,
                n_viol_voltage=999, slack_ok=False, min_v_pu=0.0, max_v_pu=2.0,
                losses_mw=0.0, penalty_score=1e9, pf_res=None,
                flow_vec=np.array([]), rate_vec=self.rate_vec,
            )

        pg_actual = pf_res["Pg"].astype(float)
        fl = pf_res["flows"]
        if self.limit_mode == "MW":
            flow_vec = np.maximum(np.abs(fl["Pf"]), np.abs(fl["Pt"]))
        else:
            flow_vec = np.maximum(fl["Sf"], fl["St"])

        over = np.maximum(0.0, flow_vec - self.rate_vec)
        n_viol_lines = int(np.sum(over > self.flow_tol))
        total_over = float(np.sum(over))
        finite_rates = np.where(self.rate_vec > 0, self.rate_vec, 1e9)
        max_ratio = float(np.max(flow_vec / finite_rates))

        vm = pf_res["Vm"]
        v_low = np.maximum(0.0, self.vmin - vm)
        v_high = np.maximum(0.0, vm - self.vmax)
        v_viol_sum = float(np.sum(v_low) + np.sum(v_high))
        n_viol_v = int(np.sum((v_low > 1e-4) | (v_high > 1e-4)))

        ps = float(pg_actual[self.slack_pos])
        ps_min = float(self.pmin[self.slack_pos])
        ps_max = float(self.pmax[self.slack_pos])
        slack_viol = max(0.0, ps_min - ps) + max(0.0, ps - ps_max)
        slack_ok = slack_viol <= self.slack_tol

        cost = evaluate_cost(pg_actual, self.coeffs, self.valve_terms, self.pmin)
        feasible = (n_viol_lines == 0) and (n_viol_v == 0) and slack_ok
        if feasible:
            self.feasible_count += 1
        else:
            self.thymus_rejects += 1

        penalty = cost + 5000.0 * total_over + 20000.0 * v_viol_sum + 8000.0 * slack_viol
        return VerificationResult(
            feasible=feasible,
            converged=True,
            pg_full=pg_actual,
            cost=cost,
            total_over=total_over,
            max_flow_ratio=max_ratio,
            n_viol_lines=n_viol_lines,
            n_viol_voltage=n_viol_v,
            slack_ok=slack_ok,
            min_v_pu=float(np.min(vm)),
            max_v_pu=float(np.max(vm)),
            losses_mw=float(pf_res["loss_p"]),
            penalty_score=float(penalty),
            pf_res=pf_res,
            flow_vec=flow_vec,
            rate_vec=self.rate_vec,
        )


class QueenAntManager:
    """
    Queen Ant Directional Stigmergic Orchestrator
    ---------------------------------------------
    Tracks directional up/down pheromone trails `tau_up`, `tau_down` weighted by
    generator marginal economic merit `1 / MC_g`, plus an elite centroid vector.
    Fixes scalar pheromone traps by distinguishing relief direction vs cost increase.
    """

    def __init__(self, n_ctrl: int, lb: np.ndarray, ub: np.ndarray, rho: float = 0.25):
        self.n_ctrl = n_ctrl
        self.lb = lb.astype(float).copy()
        self.ub = ub.astype(float).copy()
        self.span = np.maximum(self.ub - self.lb, 1e-6)
        self.rho = rho

        self.tau_up = np.ones(n_ctrl, dtype=float)
        self.tau_down = np.ones(n_ctrl, dtype=float)
        self.elite_center = 0.5 * (self.lb + self.ub)
        self.elite_std = 0.25 * self.span
        self.step_history: List[dict] = []

    def marginal_costs(
        self,
        coeffs: Sequence[Tuple[float, float, float]],
        ctrl_pos: np.ndarray,
        pg_full: np.ndarray,
    ) -> np.ndarray:
        """Compute marginal cost $/MWh = 2*a*Pg + b for controllable generators."""
        mc = np.ones(len(ctrl_pos), dtype=float)
        for k, pos in enumerate(ctrl_pos):
            a, b, _ = coeffs[int(pos)]
            mc[k] = max(0.5, float(b) + 2.0 * float(a) * float(pg_full[int(pos)]))
        return mc

    def seed_from_neutrophil(self, x_lp: np.ndarray, base_ctrl: np.ndarray, boost: float = 2.5) -> None:
        delta = np.asarray(x_lp, dtype=float) - np.asarray(base_ctrl, dtype=float)
        for k in range(self.n_ctrl):
            if delta[k] > 0.25:
                self.tau_up[k] += boost
            elif delta[k] < -0.25:
                self.tau_down[k] += boost
        self.elite_center = np.clip(x_lp.copy(), self.lb, self.ub)
        self.elite_std = np.maximum(0.08 * self.span, 0.35 * np.abs(delta))

    def evaporate_and_deposit(
        self,
        elites_ctrl: np.ndarray,
        elite_scores: np.ndarray,
        base_ctrl: np.ndarray,
        mc_vec: Optional[np.ndarray] = None,
    ) -> None:
        self.tau_up = np.maximum(0.25, (1.0 - self.rho) * self.tau_up)
        self.tau_down = np.maximum(0.25, (1.0 - self.rho) * self.tau_down)

        if len(elites_ctrl) == 0:
            return
        merit = 1.0 / np.maximum(mc_vec, 0.5) if mc_vec is not None else np.ones(self.n_ctrl)
        merit = merit / np.mean(merit)

        weights = np.array([1.0 / (r + 1.0) for r in range(len(elites_ctrl))], dtype=float)
        weights /= np.sum(weights)
        self.elite_center = np.clip(np.sum(weights[:, None] * elites_ctrl, axis=0), self.lb, self.ub)
        if len(elites_ctrl) >= 2:
            emp_std = np.std(elites_ctrl, axis=0)
            self.elite_std = np.clip(0.5 * emp_std + 0.03 * self.span, 0.015 * self.span, 0.35 * self.span)
        else:
            self.elite_std = np.maximum(0.03 * self.span, 0.5 * self.elite_std)

        for rank, x in enumerate(elites_ctrl):
            dep = 2.0 / (rank + 1.0)
            diff = x - base_ctrl
            for k in range(self.n_ctrl):
                if diff[k] > 0.2:
                    self.tau_up[k] += dep * (0.7 + 0.3 * merit[k])
                elif diff[k] < -0.2:
                    self.tau_down[k] += dep * (0.7 + 0.3 / max(merit[k], 0.2))

        self.step_history.append({
            "best_score": float(elite_scores[0]),
            "mean_tau_up": round(float(np.mean(self.tau_up)), 3),
            "mean_tau_down": round(float(np.mean(self.tau_down)), 3),
        })

    def directional_bias(self, k: int) -> float:
        num = self.tau_up[k] - self.tau_down[k]
        den = self.tau_up[k] + self.tau_down[k] + 1e-9
        return float(num / den)
