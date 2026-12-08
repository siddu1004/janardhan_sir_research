"""
Tissue Damage Assessment & Regulatory Healing (post-cure safety margin)
=======================================================================
Biology: after an infection is cleared, the body grades how badly each tissue was
injured and protects the damaged tissue more while it heals. Healthy tissue is left alone.

Grid mapping (per transmission line = tissue):
  - Stress     : how overloaded the line was BEFORE the cure (injury severity)
  - Fragility  : how close it gets to its limit if load grows by `growth` (re-injury risk)
  - History    : how often immune memory recorded this line as infected (scar tissue)

damage_score in [0, 1]  ->  per-line margin = max_margin * damage_score
Healing = re-solve Immune-KS with tightened per-line limits rate_i * (1 - margin_i).
Healthy lines keep their full limit, so the safety margin costs as little as possible.
"""
from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import numpy as np

from queen_manager import ThymusGate, VerificationResult
from lymph_node_server import LymphNodeServer


@dataclass
class TissueReport:
    stress: np.ndarray
    fragility: np.ndarray
    history: np.ndarray
    score: np.ndarray
    margin: np.ndarray
    rates_tight: np.ndarray


class TissueDamageAssessor:
    """Grades every line's injury and converts it into a per-line healing margin."""

    def __init__(
        self,
        w_stress: float = 0.50,
        w_fragility: float = 0.35,
        w_history: float = 0.15,
        max_margin: float = 0.10,
        growth: float = 0.05,
    ):
        self.w = np.array([w_stress, w_fragility, w_history], dtype=float)
        self.w = self.w / self.w.sum()
        self.max_margin = float(max_margin)
        self.growth = float(growth)

    def assess(
        self,
        gate: ThymusGate,
        base_ver: VerificationResult,
        cure_ver: VerificationResult,
        vault=None,
    ) -> TissueReport:
        rate = np.where(gate.rate_vec > 0, gate.rate_vec, 1e9)

        # 1. Stress: pre-cure loading (70% -> 0, 120% -> 1)
        base_ratio = base_ver.flow_vec / rate if base_ver.converged else np.ones_like(rate)
        stress = np.clip((base_ratio - 0.70) / 0.50, 0.0, 1.0)

        # 2. Fragility: loading of the CURED dispatch if load grows by `growth` (80% -> 0, 105% -> 1)
        fragility = np.zeros_like(rate)
        if cure_ver.converged and cure_ver.pf_res is not None:
            pd = cure_ver.pf_res["Pd"] * (1.0 + self.growth)
            qd = cure_ver.pf_res["Qd"] * (1.0 + self.growth)
            grown = gate.verify(cure_ver.pg_full[gate.ctrl_pos], pd_override=pd, qd_override=qd)
            if grown.converged:
                fragility = np.clip((grown.flow_vec / rate - 0.80) / 0.25, 0.0, 1.0)

        # 3. History: scar tissue from repeated infections in immune memory (3+ hits -> 1)
        history = np.zeros_like(rate)
        if vault is not None and getattr(vault, "cells", None):
            br = gate.case["branch"]
            active = np.where(br[:, 10] > 0)[0] if br.shape[1] > 10 else np.arange(len(br))
            pos = {int(g): k for k, g in enumerate(active)}
            for cell in vault.cells:
                for g in cell.infected_branches:
                    if int(g) in pos:
                        history[pos[int(g)]] += 1.0
            history = np.clip(history / 3.0, 0.0, 1.0)

        score = self.w[0] * stress + self.w[1] * fragility + self.w[2] * history
        margin = self.max_margin * score
        return TissueReport(stress, fragility, history, score, margin, gate.rate_vec * (1.0 - margin))


def heal(
    case: dict,
    line_limit: float = 30.0,
    limit_mode: str = "MW",
    coeffs: Optional[Sequence[Tuple[float, float, float]]] = None,
    load_scale: float = 1.0,
    max_margin: float = 0.10,
    uniform: bool = False,
    vault=None,
    seed: int = 0,
    rounds: int = 3,
    pd_override=None,
    qd_override=None,
    cure_escalate: bool = True,
    equal_headroom: bool = False,
    use_recall: bool = True,
    use_qp: bool = True,
    use_swarm: bool = True,
    use_shed: bool = True,
    ln_server=None,
    use_learning: bool = False,
):
    """
    Cure, grade tissue damage, then heal with per-line margins.
    Healing re-examines the tissue up to `rounds` times (newly stressed lines get margin too).
    `uniform=True` applies `max_margin` to every line (ablation baseline).
    Margins back off (x0.5, x0.25) if healing would need load shedding.
    Healing runs in reflex mode (escalate=False): if the fast path cannot meet a margin it
    backs off instead of launching the slow B-cell swarm. `cure_escalate=False` makes the cure
    itself reflex-only (used for optional preemptive actions).
    Returns (cure_report, healed_report, tissue_report, true_limit_verification).
    """
    from immune_cells import ImmuneKSolver

    def fresh():
        ln = ln_server if ln_server is not None else LymphNodeServer(db_path=":memory:")
        return ImmuneKSolver(ln, use_learning=use_learning)

    ov = {"pd_override": pd_override, "qd_override": qd_override}
    solve_sw = dict(use_recall=use_recall, use_qp=use_qp, use_swarm=use_swarm, use_shed=use_shed)
    cure = fresh().solve(case, "cure", line_limit, limit_mode, coeffs=coeffs,
                         load_scale=load_scale, seed=seed, escalate=cure_escalate, **solve_sw, **ov)
    gate = ThymusGate(case, line_limit=line_limit, limit_mode=limit_mode, coeffs=coeffs,
                      load_scale=load_scale, **ov)
    base_ver = gate.verify(case["gen"][gate.ctrl_pos, 1])
    cure_ver = gate.verify(cure.pg_full[gate.ctrl_pos])

    assessor = TissueDamageAssessor(max_margin=max_margin)
    tissue = assessor.assess(gate, base_ver, cure_ver, vault=vault)
    if uniform:
        if equal_headroom:
            m_eq = float(np.sum(gate.rate_vec * tissue.margin) / max(float(np.sum(gate.rate_vec)), 1e-12))
            tissue.margin = np.full_like(tissue.margin, m_eq)
        else:
            tissue.margin = np.full_like(tissue.margin, max_margin)
        tissue.rates_tight = gate.rate_vec * (1.0 - tissue.margin)

    healed, healed_true = cure, cure_ver
    for rnd in range(rounds):
        ok = False
        for factor in (1.0, 0.5, 0.25):
            rates = gate.rate_vec * (1.0 - factor * tissue.margin)
            rep = fresh().solve(case, "heal", rates, limit_mode, coeffs=coeffs,
                                load_scale=load_scale, seed=seed, escalate=False, **solve_sw, **ov)
            if rep.feasible and rep.shed_mw <= 1e-6:
                healed = rep
                healed_true = gate.verify(rep.pg_full[gate.ctrl_pos])
                tissue.margin = factor * tissue.margin
                tissue.rates_tight = rates
                ok = True
                break
        if not ok or uniform or rnd == rounds - 1:
            break
        # Re-examine tissue after healing: redispatch may have stressed other lines (whack-a-mole).
        # Keep every margin already granted; add margin to newly fragile lines only.
        re = assessor.assess(gate, base_ver, healed_true, vault=vault)
        new_margin = np.maximum(tissue.margin, re.margin)
        if np.max(new_margin - tissue.margin) < 1e-3:
            break
        tissue.fragility = np.maximum(tissue.fragility, re.fragility)
        tissue.score = np.maximum(tissue.score, re.score)
        tissue.margin = new_margin
    return cure, healed, tissue, healed_true
