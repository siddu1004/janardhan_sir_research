"""
Bone Marrow — Dynamic Immune Cell Dispenser & Apoptosis Controller
==================================================================
Allocates immune-cell colony population dynamically from live grid pathology
(Normal / Moderate / Severe / Virus Emergency) and prunes stagnant clones via
programmed cell death (apoptosis) while replenishing diverse naive B-Cells.
"""
from dataclasses import dataclass, field
import numpy as np
from typing import Dict, Tuple


@dataclass
class ColonyPlan:
    severity: str                    # NORMAL | MODERATE | SEVERE | VIRUS_EMERGENCY
    macrophages: int
    dendritics: int
    neutrophils: int
    cd4_helpers: int
    bcell_workers: int
    bcell_iters: int
    cd8_killers: int
    allow_surrogate_screen: bool
    surrogate_keep_frac: float = 0.40
    rationale: str = ""


class BoneMarrow:
    """Adaptive immune population allocator + apoptotic clone pruner."""

    def __init__(self, rng: np.random.Generator = None):
        self.rng = rng or np.random.default_rng(42)
        self.history: list = []

    def diagnose_severity(
        self,
        n_overloaded: int,
        max_ratio: float,
        total_mw_over: float,
        min_v_pu: float,
        v_min_limit: float,
        nr_converged: bool = True,
    ) -> str:
        if not nr_converged:
            return "VIRUS_EMERGENCY"
        if n_overloaded == 0 and min_v_pu >= v_min_limit - 1e-4:
            return "NORMAL"
        if min_v_pu < v_min_limit - 0.015 or max_ratio >= 1.75 or total_mw_over >= 60.0:
            return "VIRUS_EMERGENCY"
        if n_overloaded >= 2 or max_ratio >= 1.30 or total_mw_over >= 15.0:
            return "SEVERE"
        return "MODERATE"

    def dispense_colony(
        self,
        n_bus: int,
        n_gen: int,
        n_overloaded: int,
        max_ratio: float,
        total_mw_over: float,
        min_v_pu: float,
        v_min_limit: float = 0.95,
        nr_converged: bool = True,
        lp_feasible_hint: bool = True,
    ) -> ColonyPlan:
        """Dispense minimal effective immune cell counts sized to system & pathology."""
        sev = self.diagnose_severity(
            n_overloaded, max_ratio, total_mw_over, min_v_pu, v_min_limit, nr_converged
        )
        if not lp_feasible_hint and sev != "NORMAL":
            sev = "VIRUS_EMERGENCY"

        scale = 1.0 if n_bus <= 35 else 0.75
        if sev == "NORMAL":
            plan = ColonyPlan(
                severity=sev, macrophages=1, dendritics=0, neutrophils=0,
                cd4_helpers=0, bcell_workers=0, bcell_iters=0, cd8_killers=0,
                allow_surrogate_screen=False,
                rationale="No line thermal or voltage anomaly detected; standby surveillance only.",
            )
        elif sev == "MODERATE":
            workers = max(12, int(round(16 * scale)))
            iters = 10 if n_bus <= 35 else 7
            plan = ColonyPlan(
                severity=sev, macrophages=1, dendritics=1, neutrophils=1,
                cd4_helpers=1, bcell_workers=workers, bcell_iters=iters, cd8_killers=0,
                allow_surrogate_screen=True, surrogate_keep_frac=0.40,
                rationale=f"Localized congestion ({n_overloaded} lines, ratio={max_ratio:.2f}); lean HIS-ACO-GA + LP.",
            )
        elif sev == "SEVERE":
            workers = max(16, int(round(24 * scale)))
            iters = 14 if n_bus <= 35 else 8
            plan = ColonyPlan(
                severity=sev, macrophages=1, dendritics=1, neutrophils=2,
                cd4_helpers=1, bcell_workers=workers, bcell_iters=iters, cd8_killers=1,
                allow_surrogate_screen=True, surrogate_keep_frac=0.40,
                rationale=f"Multi-line/heavy overload ({n_overloaded} lines, +{total_mw_over:.1f} MW); escalated swarm.",
            )
        else:  # VIRUS_EMERGENCY
            workers = max(16, int(round(28 * scale)))
            iters = 16 if n_bus <= 35 else 9
            plan = ColonyPlan(
                severity=sev, macrophages=1, dendritics=1, neutrophils=2,
                cd4_helpers=2, bcell_workers=workers, bcell_iters=iters, cd8_killers=1,
                allow_surrogate_screen=True, surrogate_keep_frac=0.45,
                rationale=f"Emergency threat (Vmin={min_v_pu:.3f}, over={total_mw_over:.1f} MW, lp_ok={lp_feasible_hint}); CD8+ armed.",
            )

        self.history.append({
            "severity": plan.severity,
            "bcell_workers": plan.bcell_workers,
            "cd8_killers": plan.cd8_killers,
            "n_overloaded": n_overloaded,
            "max_ratio": round(float(max_ratio), 4),
        })
        return plan

    def apoptosis_and_replenish(
        self,
        population: np.ndarray,
        costs: np.ndarray,
        feasible_mask: np.ndarray,
        lb: np.ndarray,
        ub: np.ndarray,
        elite_anchor: np.ndarray,
        duplicate_tol: float = 0.05,
    ) -> Tuple[np.ndarray, Dict[str, int]]:
        """
        Programmed Cell Death (Apoptosis):
        1. Deduplicate premature converged clones within `duplicate_tol` MW L-inf.
        2. Cull worst infeasible tails beyond bottom quartile.
        3. Replenish culled slots with diverse hypermutated naive B-Cells anchored near elite.
        """
        pop = population.copy()
        n_pop, n_var = pop.shape
        # Rank: feasible first, then lowest penalized cost
        order = np.lexsort((costs, ~feasible_mask))
        kept_idx = []
        culled_dups = 0
        culled_weak = 0

        keep_target = max(4, int(round(0.65 * n_pop)))
        for idx in order:
            if len(kept_idx) >= keep_target:
                culled_weak += 1
                continue
            cand = pop[idx]
            is_dup = any(np.max(np.abs(cand - pop[k])) < duplicate_tol for k in kept_idx)
            if is_dup and len(kept_idx) >= 2:
                culled_dups += 1
            else:
                kept_idx.append(idx)

        new_pop = np.empty_like(pop)
        k_len = len(kept_idx)
        new_pop[:k_len] = pop[kept_idx]

        # Fresh somatic naive replenishment around elite_anchor + broad Uniform diversity
        span = np.maximum(ub - lb, 1e-6)
        n_fresh = n_pop - k_len
        for j in range(n_fresh):
            if j % 3 == 0:
                # Repertoire shift: broad random viable cell
                sample = lb + self.rng.random(n_var) * span
            else:
                # Somatic hypermutation around elite anchor
                sigma = 0.12 * span if (j % 2 == 0) else 0.04 * span
                sample = elite_anchor + self.rng.normal(0.0, sigma)
            new_pop[k_len + j] = np.clip(sample, lb, ub)

        return new_pop, {
            "kept": k_len,
            "culled_duplicates": culled_dups,
            "culled_weak": culled_weak,
            "replenished": n_fresh,
        }
