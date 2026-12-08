"""
Immune-K Cellular Defense & Multi-Agent Immune Solver
=====================================================
4th Biological Pillar + Fast Kinetic Immune-K Coordinator combining:
- MacrophageAgent        : Threat classifier (infected >100%, danger >=85%, voltage crash)
- DendriticCell          : Zero-probe AC Jacobian shift-factor & load-shed extractor
- NeutrophilCell         : Bounded HiGHS LP + K-Cell Secant Trust-Region SLP Kernel
- CD4HelperAgent         : SQLite Memory recall (cosine >=0.995) + hybrid seed synthesizer
- BCellWorkerSwarm       : Immune-K adaptive swarm (Queen directional trails + merit 1/MCg
                           + GA crossover/hypermutation + Top-40% exact-cost surrogate screen)
- CD8KillerAgent         : Confirmed minimal-disruption constant-PF load shedding on virus crises
- Two-Timescale LLM MAS  : Local & Free OmniRoute (:20128) / Free-Tier LLMs outside fast loop
"""
from dataclasses import dataclass, field
import time
import numpy as np
from scipy.optimize import linprog, minimize
from typing import Dict, List, Optional, Sequence, Tuple

from loadflow_nr import compute_ac_sensitivities, PowerFlowError
from bone_marrow import BoneMarrow, ColonyPlan
from queen_manager import ThymusGate, QueenAntManager, VerificationResult, evaluate_cost
from lymph_node_server import LymphNodeServer, AntigenDNA, SQLiteMemoryVault
from predictive_cortex import ConsciousnessCore, ConsciousDecision
from learning_layer import ImmuneLearningEngine, LearningStepSummary


class MacrophageAgent:
    """Innate surveillance cell inspecting converged AC-NR state & building AntigenDNA."""

    def __init__(self, danger_ratio: float = 0.85):
        self.danger_ratio = danger_ratio

    def inspect(
        self,
        scenario_id: str,
        case: dict,
        gate: ThymusGate,
        bone_marrow: BoneMarrow,
        ln_server: LymphNodeServer,
        base_ver: VerificationResult,
    ) -> AntigenDNA:
        br = case["branch"]
        outage_branches = tuple(int(i) for i in np.where(br[:, 10] <= 0)[0]) if br.shape[1] > 10 else ()
        active_ids = np.where(br[:, 10] > 0)[0] if br.shape[1] > 10 else np.arange(len(br))

        if base_ver.converged and len(base_ver.flow_vec):
            ratios = base_ver.flow_vec / np.where(base_ver.rate_vec > 0, base_ver.rate_vec, 1e9)
            over = np.maximum(0.0, base_ver.flow_vec - base_ver.rate_vec)
            inf_local = np.where(over > gate.flow_tol)[0]
            dan_local = np.where((ratios >= self.danger_ratio) & (over <= gate.flow_tol))[0]
            infected_ids = tuple(int(active_ids[i]) for i in inf_local)
            danger_ids = tuple(int(active_ids[i]) for i in dan_local)
            pd = base_ver.pf_res["Pd"]
        else:
            infected_ids = (int(active_ids[0]),) if len(active_ids) else ()
            danger_ids = ()
            pd = (case["bus"][:, 2] * gate.load_scale) if gate.pd_override is None else gate.pd_override

        v_lim = float(np.min(gate.vmin))
        sev = bone_marrow.diagnose_severity(
            n_overloaded=len(infected_ids),
            max_ratio=base_ver.max_flow_ratio,
            total_mw_over=base_ver.total_over,
            min_v_pu=base_ver.min_v_pu,
            v_min_limit=v_lim,
            nr_converged=base_ver.converged,
        )
        cost_sig = f"vp{int(bool(gate.valve_terms))}_poz{int(bool(gate.poz_zones))}"
        dna = AntigenDNA(
            scenario_id=scenario_id,
            outage_branches=outage_branches,
            limit_mode=gate.limit_mode,
            infected_branches=infected_ids,
            danger_branches=danger_ids,
            pd_norm=SQLiteMemoryVault.normalize_pd(pd),
            total_pd_mw=float(np.sum(pd)),
            total_over_mw=float(base_ver.total_over),
            max_flow_ratio=float(base_ver.max_flow_ratio),
            min_v_pu=float(base_ver.min_v_pu),
            severity=sev,
            cost_signature=cost_sig,
            n_bus=len(case["bus"]),
            n_gen=len(case["gen"]),
            line_limit=float(np.min(gate.rate_vec)) if len(gate.rate_vec) else 30.0,
        )
        ln_server.register_antigen(dna)
        return dna


class DendriticCell:
    """Zero-probe AC Jacobian sensitivity extractor (Antigen Presentation)."""

    def extract(
        self,
        case: dict,
        gate: ThymusGate,
        base_ver: VerificationResult,
        load_bus_indices: Optional[Sequence[int]] = None,
    ) -> Optional[dict]:
        if not base_ver.converged or base_ver.pf_res is None or "_nr_state" not in base_ver.pf_res:
            return None
        sens = compute_ac_sensitivities(
            case,
            base_ver.pf_res,
            ctrl_gen_indices=list(gate.ctrl_pos),
            load_bus_indices=load_bus_indices,
            net=gate.net,
        )
        fl = base_ver.pf_res["flows"]
        pf0, pt0 = fl["Pf"], fl["Pt"]
        if gate.limit_mode == "MW":
            # Signed sensitivity along dominant end flow
            use_from = np.abs(pf0) >= np.abs(pt0)
            sgn = np.where(use_from, np.where(pf0 >= 0, 1.0, -1.0), np.where(pt0 >= 0, 1.0, -1.0))
            S_dom = np.where(use_from[:, None], sens["S_pf"], sens["S_pt"]) * sgn[:, None]
        else:
            S_dom = np.where((fl["Sf"] >= fl["St"])[:, None], sens["S_sf"], sens["S_st"])

        return {
            "sens": sens,
            "S_dom": S_dom,
            "pf0": pf0,
            "pt0": pt0,
            "sf0": fl["Sf"],
            "st0": fl["St"],
            "dPslack_dPg": sens["dPslack_dPg"],
        }


class NeutrophilCell:
    """Bounded HiGHS LP fast innate responder protecting Infected AND Danger lines."""

    def solve_lp(
        self,
        gate: ThymusGate,
        dc_info: dict,
        base_ver: VerificationResult,
        x0: np.ndarray,
        guard_margin: float = 0.015,
        trust_radius_frac: float = 1.0,
    ) -> Tuple[np.ndarray, bool, str]:
        """
        Solve bounded LP min sum(MC_eff * dPg) subject to:
          - line limits at BOTH ends (from & to) for all Infected + Danger (>=85%) branches
            (or ALL branches on medium/small grids when <= 100 branches)
          - slack bus bounds Pmin_s <= Ps_0 + sum(dPs/dPg * dPg) <= Pmax_s
          - generator box bounds [lb, ub] & optional trust radius
        """
        n_c = len(x0)
        lb_g = gate.pmin[gate.ctrl_pos] - x0
        ub_g = gate.pmax[gate.ctrl_pos] - x0
        if trust_radius_frac < 1.0:
            span = gate.pmax[gate.ctrl_pos] - gate.pmin[gate.ctrl_pos]
            lb_g = np.maximum(lb_g, -trust_radius_frac * span)
            ub_g = np.minimum(ub_g, trust_radius_frac * span)
        bounds = list(zip(lb_g.tolist(), ub_g.tolist()))

        # Effective incremental objective including exact linearized slack bill!
        mc_all = np.array([
            max(0.5, float(gate.coeffs[i][1]) + 2.0 * float(gate.coeffs[i][0]) * float(base_ver.pg_full[i]))
            for i in range(len(gate.coeffs))
        ], dtype=float)
        mc_ctrl = mc_all[gate.ctrl_pos]
        mc_slack = mc_all[gate.slack_pos]
        dPs = dc_info["dPslack_dPg"]
        c_obj = mc_ctrl + mc_slack * dPs

        # Guard ALL lines if <= 120 branches (41 on IEEE 30, 80 on IEEE 57 -> trivial HiGHS LP < 1 ms!)
        # ensuring both Infected and Danger lines stay safe with zero whack-a-mole!
        rates = gate.rate_vec * (1.0 - guard_margin)
        sens = dc_info["sens"]
        A_list, b_list = [], []

        if gate.limit_mode == "MW":
            pf0, pt0 = dc_info["pf0"], dc_info["pt0"]
            for S_end, f0 in ((sens["S_pf"], pf0), (sens["S_pt"], pt0)):
                # f0 + S*dx <= rate  and  -(f0 + S*dx) <= rate
                A_list.append(S_end)
                b_list.append(rates - f0)
                A_list.append(-S_end)
                b_list.append(rates + f0)
        else:
            sf0, st0 = dc_info["sf0"], dc_info["st0"]
            A_list.append(sens["S_sf"])
            b_list.append(rates - sf0)
            A_list.append(sens["S_st"])
            b_list.append(rates - st0)

        # Slack generator thermal/capacity limits
        ps0 = float(base_ver.pg_full[gate.slack_pos])
        ps_min, ps_max = float(gate.pmin[gate.slack_pos]), float(gate.pmax[gate.slack_pos])
        A_list.append(dPs[None, :])
        b_list.append(np.array([ps_max - ps0]))
        A_list.append(-dPs[None, :])
        b_list.append(np.array([ps0 - ps_min]))

        A_ub = np.vstack(A_list)
        b_ub = np.concatenate(b_list)

        # Pass 1: Bounded HiGHS LP guarding Infected + Danger + Slack
        res = linprog(c=c_obj, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
        if res.success:
            x_lp = gate.enforce_treg_tolerance(x0 + res.x)
            # Quadratic-cost merit step: evaluate quadratic cost along segment [x0, x_lp] using linearized Ps(t)
            # Adjust linear objective weights at midpoint to counter quadratic curvature drift on G1..G6
            mid_ctrl = 0.5 * (x0 + x_lp)
            mid_ps = ps0 + float(np.dot(dPs, mid_ctrl - x0))
            pg_mid = gate.full_pg(mid_ctrl)
            pg_mid[gate.slack_pos] = mid_ps
            mc_mid = np.array([
                max(0.5, float(gate.coeffs[i][1]) + 2.0 * float(gate.coeffs[i][0]) * float(pg_mid[i]))
                for i in range(len(gate.coeffs))
            ], dtype=float)
            c_mid = mc_mid[gate.ctrl_pos] + mc_mid[gate.slack_pos] * dPs
            res2 = linprog(c=c_mid, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
            if res2.success:
                x_mid = gate.enforce_treg_tolerance(x0 + res2.x)
                return x_mid, True, f"HiGHS LP-2pass optimal (margin={guard_margin*100:.1f}%)"
            return x_lp, True, f"HiGHS LP optimal (margin={guard_margin*100:.1f}%)"

        # Elastic soft-slack fallback when no generation-only LP solution exists
        n_rows = len(b_ub)
        c_el = np.r_[c_obj, [1e5]]
        A_el = np.column_stack([A_ub, -np.ones(n_rows)])
        bnds_el = bounds + [(0.0, None)]
        res_el = linprog(c=c_el, A_ub=A_el, b_ub=b_ub, bounds=bnds_el, method="highs")
        if res_el.success:
            x_el = gate.enforce_treg_tolerance(x0 + res_el.x[:n_c])
            return x_el, False, f"Elastic LP (residual over={res_el.x[-1]:.2f})"
        return x0.copy(), False, "LP failed"

    def solve_surrogate_qp(
        self,
        gate: ThymusGate,
        dc_info: dict,
        cur_ver: VerificationResult,
        x_cur: np.ndarray,
        guard_margin: float = 0.0002,
        trust_radius_frac: float = 0.80,
        v_guard: Optional[float] = None,
    ) -> Tuple[np.ndarray, bool]:
        """
        Zero-NR-eval Jacobian Surrogate Quadratic Program (K-Cell Kinetic Step):
        Minimizes exact quadratic fuel cost over linearized AC-NR constraints in ~1.5 ms,
        capturing full curvature a_i * Pg_i^2 without vertex oscillation.
        `v_guard` (pu) adds linearized |V| band rows (dVm/dPg) for buses within 0.03 pu of a limit;
        None (default) keeps the original line + slack constraint set.
        """
        n_c = len(x_cur)
        lb_g = gate.pmin[gate.ctrl_pos] - x_cur
        ub_g = gate.pmax[gate.ctrl_pos] - x_cur
        if trust_radius_frac < 1.0:
            span = gate.pmax[gate.ctrl_pos] - gate.pmin[gate.ctrl_pos]
            lb_g = np.maximum(lb_g, -trust_radius_frac * span)
            ub_g = np.minimum(ub_g, trust_radius_frac * span)
        bnds = list(zip(lb_g.tolist(), ub_g.tolist()))

        fl = cur_ver.pf_res["flows"]
        sens = dc_info["sens"]
        rates = gate.rate_vec * (1.0 - guard_margin)
        dPs = dc_info["dPslack_dPg"]
        ps0 = float(cur_ver.pg_full[gate.slack_pos])
        ps_min, ps_max = float(gate.pmin[gate.slack_pos]), float(gate.pmax[gate.slack_pos])

        A_list, b_list = [], []
        if gate.limit_mode == "MW":
            for S_end, f0 in ((sens["S_pf"], fl["Pf"]), (sens["S_pt"], fl["Pt"])):
                A_list.append(S_end); b_list.append(rates - f0)
                A_list.append(-S_end); b_list.append(rates + f0)
        else:
            A_list.append(sens["S_sf"]); b_list.append(rates - fl["Sf"])
            A_list.append(sens["S_st"]); b_list.append(rates - fl["St"])
        if v_guard is not None and "dVm_dPg" in sens:
            vm0 = cur_ver.pf_res["Vm"]
            J_v = sens["dVm_dPg"]
            lo = np.where(vm0 < gate.vmin + 0.03)[0]
            hi = np.where(vm0 > gate.vmax - 0.03)[0]
            if len(lo):   # vm0 + J dx >= vmin + v_guard
                A_list.append(-J_v[lo, :]); b_list.append(vm0[lo] - (gate.vmin[lo] + v_guard))
            if len(hi):   # vm0 + J dx <= vmax - v_guard
                A_list.append(J_v[hi, :]); b_list.append((gate.vmax[hi] - v_guard) - vm0[hi])
        A_list.append(dPs[None, :]); b_list.append(np.array([ps_max - ps0]))
        A_list.append(-dPs[None, :]); b_list.append(np.array([ps0 - ps_min]))
        A_ub = np.vstack(A_list)
        b_ub = np.concatenate(b_list)

        # Precompute exact quadratic coefficients on dPg
        ctrl_pos = gate.ctrl_pos
        s_pos = gate.slack_pos
        a_ctrl = np.array([float(gate.coeffs[i][0]) for i in ctrl_pos], dtype=float)
        b_ctrl = np.array([float(gate.coeffs[i][1]) for i in ctrl_pos], dtype=float)
        a_slk, b_slk, _ = gate.coeffs[s_pos]

        def q_obj(dx):
            pg_c = x_cur + dx
            ps = ps0 + float(np.dot(dPs, dx))
            return float(np.sum(a_ctrl * pg_c * pg_c + b_ctrl * pg_c) + a_slk * ps * ps + b_slk * ps)

        def q_jac(dx):
            pg_c = x_cur + dx
            ps = ps0 + float(np.dot(dPs, dx))
            return (2.0 * a_ctrl * pg_c + b_ctrl) + (2.0 * float(a_slk) * ps + float(b_slk)) * dPs

        # Keep constraints within 85% ceiling + slack bounds so large 57-bus QPs stay exact & <2ms
        keep_mask = (b_ub < 0.85 * np.max(rates)) | (np.arange(len(b_ub)) >= len(b_ub) - 2)
        A_act = A_ub[keep_mask]
        b_act = b_ub[keep_mask]

        cons = {"type": "ineq", "fun": lambda dx: b_act - A_act @ dx, "jac": lambda dx: -A_act}
        res = minimize(q_obj, np.zeros(n_c), jac=q_jac, method="SLSQP", bounds=bnds, constraints=cons, options={"maxiter": 40, "ftol": 1e-6})
        if res.success or np.max(A_act @ res.x - b_act, initial=-1.0) < 1e-2:
            return gate.enforce_treg_tolerance(x_cur + res.x), True
        return x_cur.copy(), False


class CD4HelperAgent:
    """Memory recall gatekeeper + hybrid immune seed orchestrator."""

    def assemble_seeds(
        self,
        dna: AntigenDNA,
        ln_server: LymphNodeServer,
        gate: ThymusGate,
        neutrophil: NeutrophilCell,
        dc_info: Optional[dict],
        base_ver: VerificationResult,
        x0: np.ndarray,
        use_recall: bool = True,
    ) -> Tuple[List[np.ndarray], List[str], Optional[float], bool]:
        seeds: List[np.ndarray] = []
        tags: List[str] = []
        lp_feasible_any = False

        # 1. Check Memory Vault (strict Cosine >= 0.995 + topology match)
        if use_recall:
            recalled, cos, msg = ln_server.vault.recall(dna)
        else:
            recalled, cos, msg = None, 0.0, "recall disabled"
        recall_cos = cos
        recalled_v_init = None
        if recalled is not None:
            seeds.append(gate.enforce_treg_tolerance(recalled.pg_ctrl))
            tags.append("memory_recall")
            recalled_v_init = recalled.v_init
            ln_server.bus.publish("MEMORY_RECALLED", "CD4HelperAgent", {"cos": round(cos, 5), "cost": round(recalled.cost, 2)})

        # 2. Fast-path HiGHS Neutrophil LP seeds (strictly feasible + tight zero-margin anchor)
        if dc_info is not None:
            margins = (0.002,) if recalled is not None else (0.002, 0.015)
            for margin in margins:
                x_lp, lp_ok, lp_msg = neutrophil.solve_lp(gate, dc_info, base_ver, x0, guard_margin=margin)
                if lp_ok:
                    lp_feasible_any = True
                if not any(np.max(np.abs(x_lp - s)) < 1e-3 for s in seeds):
                    seeds.append(x_lp)
                    tags.append(f"neutrophil_lp_m{margin}")
            ln_server.bus.publish("NEUTROPHIL_LP_READY", "NeutrophilCell", {"lp_feasible": lp_feasible_any, "n_seeds": len(seeds)})

        # 3. Zero-NR-eval Vectorized Surrogate Scout: ONLY run when non-smooth/multi-modal OR LP infeasible
        if dc_info is not None and seeds and (gate.valve_terms is not None or gate.poz_zones or not lp_feasible_any):
            rng_s = np.random.default_rng(1337)
            lb = gate.pmin[gate.ctrl_pos]
            ub = gate.pmax[gate.ctrl_pos]
            span = np.maximum(ub - lb, 1e-6)
            anchor = seeds[0]
            scouts = np.empty((240, len(lb)), dtype=float)
            scouts[:120] = lb[None, :] + rng_s.random((120, len(lb))) * span[None, :]
            scouts[120:] = anchor[None, :] + rng_s.normal(0.0, 0.25 * span[None, :])
            scouts = np.array([gate.enforce_treg_tolerance(s) for s in scouts])
            sens = dc_info["sens"]
            dx = scouts - x0[None, :]
            if gate.limit_mode == "MW":
                pf_l = np.abs(dc_info["pf0"][None, :] + dx @ sens["S_pf"].T)
                pt_l = np.abs(dc_info["pt0"][None, :] + dx @ sens["S_pt"].T)
                fl_l = np.maximum(pf_l, pt_l)
            else:
                fl_l = np.maximum(dc_info["sf0"][None, :] + dx @ sens["S_sf"].T, dc_info["st0"][None, :] + dx @ sens["S_st"].T)
            over_l = np.sum(np.maximum(0.0, fl_l - gate.rate_vec[None, :]), axis=1)
            ps_l = float(base_ver.pg_full[gate.slack_pos]) + dx @ dc_info["dPslack_dPg"]
            slk_v = np.maximum(0.0, gate.pmin[gate.slack_pos] - ps_l) + np.maximum(0.0, ps_l - gate.pmax[gate.slack_pos])
            # Vectorized exact fuel cost across 240 scouts
            sc_scores = np.empty(len(scouts), dtype=float)
            base_pg = base_ver.pg_full.copy()
            for idx_s in range(len(scouts)):
                pg_c = base_pg.copy()
                pg_c[gate.ctrl_pos] = scouts[idx_s]
                pg_c[gate.slack_pos] = ps_l[idx_s]
                c_val = 0.0
                for gi, (p_val, (a_c, b_c, c_c)) in enumerate(zip(pg_c, gate.coeffs)):
                    pf = float(p_val)
                    c_val += a_c * pf * pf + b_c * pf + c_c
                    if gate.valve_terms is not None and gi < len(gate.valve_terms):
                        ei, fi = gate.valve_terms[gi]
                        c_val += abs(float(ei) * np.sin(float(fi) * (float(gate.pmin[gi]) - pf)))
                sc_scores[idx_s] = c_val + 4000.0 * over_l[idx_s] + 8000.0 * slk_v[idx_s]

            picked = 0
            for idx_best in np.argsort(sc_scores):
                cand_s = scouts[idx_best]
                if not any(np.max(np.abs(cand_s - s)) < 2.0 for s in seeds):
                    seeds.append(cand_s)
                    tags.append("surrogate_scout")
                    picked += 1
                    if picked >= 5:
                        break

        # 4. Also add multi-start non-smooth / interior seeds (helps Valve-Point + POZ + curved quadratic valleys)
        if gate.valve_terms is not None or gate.poz_zones:
            rng_vp = np.random.default_rng(77)
            lb = gate.pmin[gate.ctrl_pos]
            ub = gate.pmax[gate.ctrl_pos]
            # Coordinate-wise quantized valve-point zeroes: P_min + k * pi / f_i
            anchor_vp = seeds[0].copy()
            for m in range(6):
                cand_vp = anchor_vp.copy() if m < 3 else (lb + rng_vp.random(len(lb)) * (ub - lb))
                for k, gi in enumerate(gate.ctrl_pos):
                    if gi < len(gate.valve_terms or ()):
                        _, fi = gate.valve_terms[gi]
                        step_pi = np.pi / max(float(fi), 1e-6)
                        # Nearest 1..3 sine troughs inside [lb, ub]
                        k_opts = [float(gate.pmin[gi]) + j * step_pi for j in range(10) if lb[k] <= float(gate.pmin[gi]) + j * step_pi <= ub[k]]
                        if k_opts:
                            cand_vp[k] = float(k_opts[int(rng_vp.integers(0, len(k_opts)))])
                cand_vp = gate.enforce_treg_tolerance(cand_vp)
                if not any(np.max(np.abs(cand_vp - s)) < 1.0 for s in seeds):
                    seeds.append(cand_vp)
                    tags.append("valve_trough_seed")
        if not seeds:
            seeds.append(x0.copy())
            tags.append("base_fallback")

        return seeds, tags, recall_cos, lp_feasible_any, recalled_v_init


class CD8KillerAgent:
    """
    Confirmed Minimal-Disruption Virus Isolator (Emergency Load Shedding)
    ---------------------------------------------------------------------
    ONLY executes after Neutrophil LP + B-Cell HIS-ACO-GA confirm generation alone
    cannot cure severe thermal overload or voltage collapse.
    Minimizes `1000 * sum(dL) + fuel_cost(dPg)` at constant power factor.
    """

    def execute_emergency_shed(
        self,
        case: dict,
        gate: ThymusGate,
        base_ver: VerificationResult,
        x_best_gen: np.ndarray,
        ln_server: LymphNodeServer,
    ) -> Tuple[Optional[VerificationResult], np.ndarray, float, dict]:
        # Re-solve at best generation candidate with Jacobian + load shedding buses
        cur_ver = gate.verify(x_best_gen, v_init=(base_ver.pf_res["V"] if base_ver.pf_res else None), return_jacobian=True)
        if not cur_ver.converged or cur_ver.pf_res is None:
            cur_ver = base_ver

        pd0 = cur_ver.pf_res["Pd"].copy() if cur_ver.pf_res else (case["bus"][:, 2] * gate.load_scale).copy()
        qd0 = cur_ver.pf_res["Qd"].copy() if cur_ver.pf_res else (case["bus"][:, 3] * gate.load_scale).copy()
        load_buses = [int(i) for i in range(len(pd0)) if pd0[i] > 1.0]

        if not cur_ver.converged or not load_buses:
            # Uniform proportional fallback if Jacobian crashed completely
            best_v = cur_ver
            dL = np.zeros_like(pd0)
            for frac in (0.05, 0.10, 0.20, 0.30, 0.45):
                pd_try = pd0 * (1.0 - frac)
                qd_try = qd0 * (1.0 - frac)
                vt = gate.verify(x_best_gen, pd_override=pd_try, qd_override=qd_try)
                if vt.feasible:
                    return vt, pd0 - pd_try, float(np.sum(pd0 - pd_try)), {"method": "uniform_collapse_fallback"}
                best_v = vt
                dL = pd0 - pd_try
            return best_v, dL, float(np.sum(dL)), {"method": "uniform_collapse_partial"}

        sens = compute_ac_sensitivities(
            case, cur_ver.pf_res, ctrl_gen_indices=list(gate.ctrl_pos), load_bus_indices=load_buses, net=gate.net
        )
        n_c = len(gate.ctrl_pos)
        n_l = len(load_buses)
        # Decision variables: [dPg (n_c), dL_mw (n_l) >= 0]
        mc_all = np.array([
            max(0.5, float(gate.coeffs[i][1]) + 2.0 * float(gate.coeffs[i][0]) * float(cur_ver.pg_full[i]))
            for i in range(len(gate.coeffs))
        ], dtype=float)
        c_gen = mc_all[gate.ctrl_pos] + mc_all[gate.slack_pos] * sens["dPslack_dPg"]
        c_shed = 1500.0 + mc_all[gate.slack_pos] * sens["dPslack_dshed"]
        c_obj = np.r_[c_gen, c_shed]

        lb_g = gate.pmin[gate.ctrl_pos] - x_best_gen
        ub_g = gate.pmax[gate.ctrl_pos] - x_best_gen
        bnds = list(zip(lb_g.tolist(), ub_g.tolist())) + [(0.0, float(0.85 * pd0[b])) for b in load_buses]

        rates = gate.rate_vec * 0.97
        fl = cur_ver.pf_res["flows"]
        A_rows, b_rows = [], []
        if gate.limit_mode == "MW":
            for Sg, Sl, f0 in ((sens["S_pf"], sens["L_pf"], fl["Pf"]), (sens["S_pt"], sens["L_pt"], fl["Pt"])):
                J = np.hstack([Sg, Sl])
                A_rows.append(J); b_rows.append(rates - f0)
                A_rows.append(-J); b_rows.append(rates + f0)
        else:
            A_rows.append(np.hstack([sens["S_sf"], sens["L_sf"]])); b_rows.append(rates - fl["Sf"])
            A_rows.append(np.hstack([sens["S_st"], sens["L_st"]])); b_rows.append(rates - fl["St"])

        # Slack balance limit
        ps0 = float(cur_ver.pg_full[gate.slack_pos])
        ps_min, ps_max = float(gate.pmin[gate.slack_pos]), float(gate.pmax[gate.slack_pos])
        J_ps = np.r_[sens["dPslack_dPg"], sens["dPslack_dshed"]][None, :]
        A_rows.append(J_ps); b_rows.append(np.array([ps_max - ps0]))
        A_rows.append(-J_ps); b_rows.append(np.array([ps0 - ps_min]))

        # Jacobian bus voltage lower-bound safety constraints (prevents overshoot in S5 voltage rescue)
        if "dVm_dPg" in sens and "dVm_dshed" in sens:
            vm0 = cur_ver.pf_res["Vm"]
            pq_low = np.where(vm0 < gate.vmin + 0.03)[0]
            if len(pq_low):
                J_v = np.hstack([sens["dVm_dPg"][pq_low, :], sens["dVm_dshed"][pq_low, :]])
                # dVm >= (vmin + 0.002) - vm0  =>  -J_v @ dx <= vm0 - (vmin + 0.002)
                A_rows.append(-J_v)
                b_rows.append(vm0[pq_low] - (gate.vmin[pq_low] + 0.002))

        res = linprog(c=c_obj, A_ub=np.vstack(A_rows), b_ub=np.concatenate(b_rows), bounds=bnds, method="highs")
        dL_vec = np.zeros_like(pd0)
        x_new = x_best_gen.copy()
        if res.success:
            x_new = gate.enforce_treg_tolerance(x_best_gen + res.x[:n_c])
            for j, b in enumerate(load_buses):
                dL_vec[b] = max(0.0, float(res.x[n_c + j]))
        else:
            # Uniform small ramp on heaviest buses near overload
            over_ratio = max(1.0, cur_ver.max_flow_ratio)
            shed_frac = min(0.35, max(0.05, 1.0 - 0.95 / over_ratio))
            for b in load_buses:
                dL_vec[b] = shed_frac * pd0[b]

        # Apply constant power factor scaling; if voltage collapse persists, shed weakest low-V load bus cleanly
        pf_ratio = np.where(pd0 > 1e-6, qd0 / np.maximum(pd0, 1e-6), 0.0)
        best_v_cd8 = cur_ver
        best_dL_cd8 = dL_vec
        for mult in (1.0, 1.15, 1.35):
            dL_try = np.minimum(pd0 * 0.9, dL_vec * mult)
            pd_try = pd0 - dL_try
            qd_try = np.maximum(0.0, qd0 - dL_try * pf_ratio)
            ver = gate.verify(x_new, pd_override=pd_try, qd_override=qd_try)
            if ver.feasible:
                shed_total = float(np.sum(dL_try))
                ln_server.bus.publish("CD8_SHED_EXECUTED", "CD8KillerAgent", {
                    "shed_mw": round(shed_total, 2),
                    "affected_buses": [int(b + 1) for b in np.where(dL_try > 0.1)[0]],
                    "final_cost": round(ver.cost, 2),
                })
                return ver, dL_try, shed_total, {
                    "method": "jacobian_lp_shed",
                    "affected_buses": [int(b + 1) for b in np.where(dL_try > 0.1)[0]],
                }
            if (ver.total_over, -ver.min_v_pu) < (best_v_cd8.total_over, -best_v_cd8.min_v_pu):
                best_v_cd8 = ver
                best_dL_cd8 = dL_try

        # Targeted low-voltage isolation fallback (when thermal LP alone leaves Vmin < Vmin_limit, e.g. Line 6-8 outage)
        if best_v_cd8.converged and best_v_cd8.pf_res is not None and not best_v_cd8.feasible:
            vm = best_v_cd8.pf_res["Vm"]
            weak_buses = [int(b) for b in np.argsort(vm) if pd0[b] > 1.0][:3]
            dL_v = best_dL_cd8.copy()
            for step in range(1, 10):
                for wb in weak_buses:
                    if vm[wb] < gate.vmin[wb] - 1e-4 or best_v_cd8.total_over > 1e-4:
                        dL_v[wb] = min(0.85 * pd0[wb], dL_v[wb] + 0.10 * pd0[wb])
                pd_try = pd0 - dL_v
                qd_try = np.maximum(0.0, qd0 - dL_v * pf_ratio)
                ver = gate.verify(x_new, pd_override=pd_try, qd_override=qd_try)
                if ver.feasible:
                    shed_total = float(np.sum(dL_v))
                    ln_server.bus.publish("CD8_SHED_EXECUTED", "CD8KillerAgent", {
                        "shed_mw": round(shed_total, 2),
                        "affected_buses": [int(b + 1) for b in np.where(dL_v > 0.1)[0]],
                        "final_cost": round(ver.cost, 2),
                    })
                    return ver, dL_v, shed_total, {
                        "method": "jacobian_lp_plus_voltage_rescue",
                        "affected_buses": [int(b + 1) for b in np.where(dL_v > 0.1)[0]],
                    }
                if ver.converged and ver.pf_res is not None:
                    vm = ver.pf_res["Vm"]
                    best_v_cd8 = ver
                    best_dL_cd8 = dL_v

        shed_total = float(np.sum(best_dL_cd8))
        return best_v_cd8, best_dL_cd8, shed_total, {"method": "jacobian_lp_partial"}


class BCellWorkerSwarm:
    """
    HIS-ACO-GA Adaptive Immune + Directional Queen Ant + Genetic Hypermutation Engine
    (Supports `use_aco=False` cleanly as an explicit `HIS-GA` ablation benchmark.)
    """

    def __init__(self, rng: np.random.Generator):
        self.rng = rng

    def _surrogate_screen(
        self,
        pop: np.ndarray,
        anchor_x: np.ndarray,
        anchor_ver: VerificationResult,
        dc_info: Optional[dict],
        gate: ThymusGate,
        keep_indices: set,
        keep_frac: float = 0.40,
    ) -> List[int]:
        """Linearized microsecond pre-screen keeping unconditionally all elite/LP anchors + Top-K."""
        n_pop = len(pop)
        if dc_info is None or not anchor_ver.converged or anchor_ver.pf_res is None or n_pop <= 8:
            return list(range(n_pop))

        mc_all = np.array([
            max(0.5, float(gate.coeffs[i][1]) + 2.0 * float(gate.coeffs[i][0]) * float(anchor_ver.pg_full[i]))
            for i in range(len(gate.coeffs))
        ], dtype=float)
        c_eff = mc_all[gate.ctrl_pos] + mc_all[gate.slack_pos] * dc_info["dPslack_dPg"]
        sens = dc_info["sens"]
        dx = pop - anchor_x[None, :]

        if gate.limit_mode == "MW":
            fl_anc = anchor_ver.pf_res["flows"]
            pf_lin = np.abs(fl_anc["Pf"][None, :] + dx @ sens["S_pf"].T)
            pt_lin = np.abs(fl_anc["Pt"][None, :] + dx @ sens["S_pt"].T)
            flow_lin = np.maximum(pf_lin, pt_lin)
        else:
            fl_anc = anchor_ver.pf_res["flows"]
            sf_lin = fl_anc["Sf"][None, :] + dx @ sens["S_sf"].T
            st_lin = fl_anc["St"][None, :] + dx @ sens["S_st"].T
            flow_lin = np.maximum(sf_lin, st_lin)

        over_lin = np.sum(np.maximum(0.0, flow_lin - gate.rate_vec[None, :]), axis=1)
        ps_lin = float(anchor_ver.pg_full[gate.slack_pos]) + dx @ dc_info["dPslack_dPg"]
        slack_v = np.maximum(0.0, gate.pmin[gate.slack_pos] - ps_lin) + np.maximum(0.0, ps_lin - gate.pmax[gate.slack_pos])
        # Evaluate EXACT quadratic / non-smooth valve-point fuel cost in microseconds (0 NR evals!)
        cost_lin = np.empty(n_pop, dtype=float)
        base_pg = anchor_ver.pg_full.copy()
        for i in range(n_pop):
            pg_cand = base_pg.copy()
            pg_cand[gate.ctrl_pos] = pop[i]
            pg_cand[gate.slack_pos] = ps_lin[i]
            cost_lin[i] = evaluate_cost(pg_cand, gate.coeffs, gate.valve_terms, gate.pmin)
        scores = cost_lin + 4000.0 * over_lin + 8000.0 * slack_v

        target_k = max(len(keep_indices) + 4, int(np.ceil(keep_frac * n_pop)))
        ranked = np.argsort(scores)
        chosen = set(keep_indices)
        for idx in ranked:
            if len(chosen) >= min(n_pop, target_k):
                break
            chosen.add(int(idx))
        return sorted(chosen)

    @staticmethod
    def _rank_tuple(v: VerificationResult) -> tuple:
        return (0 if v.feasible else 1, v.cost if v.feasible else v.penalty_score)

    def run(
        self,
        gate: ThymusGate,
        bone_marrow: BoneMarrow,
        queen: QueenAntManager,
        plan: ColonyPlan,
        seeds: List[np.ndarray],
        seed_vers: List[VerificationResult],
        base_ver: VerificationResult,
        x0: np.ndarray,
        dc_info: Optional[dict],
        use_aco: bool = True,
    ) -> Tuple[VerificationResult, np.ndarray, List[float]]:
        lb = gate.pmin[gate.ctrl_pos]
        ub = gate.pmax[gate.ctrl_pos]
        span = np.maximum(ub - lb, 1e-6)
        n_pop = max(12, plan.bcell_workers + (2 if (gate.valve_terms is not None or gate.poz_zones) else 0))
        n_gen = len(lb)
        v_warm = base_ver.pf_res["V"].copy() if base_ver.pf_res is not None else None
        keep_frac_eff = max(plan.surrogate_keep_frac, 0.45 if gate.valve_terms is not None else plan.surrogate_keep_frac)
        iters_eff = 9 if gate.valve_terms is not None else plan.bcell_iters
        if plan.surrogate_keep_frac > 0.48:
            iters_eff = max(iters_eff, 9)

        # Seed Queen Ant with primary LP or base solution
        queen.seed_from_neutrophil(seeds[0], x0)

        # Build initial population reusing already-verified seed evaluations (zero wasted NR calls)
        pop = np.empty((n_pop, n_gen), dtype=float)
        vers: List[Optional[VerificationResult]] = [None] * n_pop
        n_seed_use = min(len(seeds), n_pop // 2)
        for i in range(n_seed_use):
            pop[i] = gate.enforce_treg_tolerance(seeds[i])
            vi = seed_vers[i] if i < len(seed_vers) else gate.verify(pop[i], v_init=v_warm)
            vers[i] = vi
            if vi.feasible and vi.pf_res is not None:
                v_warm = vi.pf_res["V"].copy()

        # Anchored convex blends + Gaussian perturbations around best feasible/LP seed
        best_seed_idx = min(range(n_seed_use), key=lambda idx: self._rank_tuple(vers[idx]))
        anchor_seed = pop[best_seed_idx]
        for idx in range(n_seed_use, n_pop):
            ref = seeds[idx % len(seeds)]
            if idx % 4 == 0:
                cand = (1.0 - 0.5) * anchor_seed + 0.5 * (lb + self.rng.random(n_gen) * span)
            elif idx % 4 == 1:
                cand = 0.5 * anchor_seed + 0.5 * x0 + self.rng.normal(0.0, 0.03 * span)
            else:
                sigma = (0.02 if idx % 3 == 0 else 0.08) * span
                cand = ref + self.rng.normal(0.0, sigma)
            pop[idx] = gate.enforce_treg_tolerance(cand)
            vers[idx] = gate.verify(pop[idx], v_init=v_warm)

        vers_full: List[VerificationResult] = [v for v in vers if v is not None]
        best_idx = min(range(len(vers_full)), key=lambda idx: self._rank_tuple(vers_full[idx]))
        best_ver = vers_full[best_idx]
        best_x = pop[best_idx].copy()
        if best_ver.pf_res is not None:
            v_warm = best_ver.pf_res["V"].copy()

        trace = [float(best_ver.cost if best_ver.feasible else best_ver.penalty_score)]
        mc_vec = queen.marginal_costs(gate.coeffs, gate.ctrl_pos, base_ver.pg_full)
        stall = 0

        for g_it in range(iters_eff):
            costs_arr = np.array([v.cost if v.feasible else v.penalty_score for v in vers_full], dtype=float)
            feas_arr = np.array([v.feasible for v in vers_full], dtype=bool)
            order = np.lexsort((costs_arr, ~feas_arr))
            elites_x = pop[order[:max(3, n_pop // 4)]]
            elites_scores = costs_arr[order[:len(elites_x)]]

            if use_aco:
                queen.evaporate_and_deposit(elites_x, elites_scores, x0, mc_vec=mc_vec)

            # Generate offspring population
            children = np.empty_like(pop)
            keep_n = min(3, n_pop // 4)
            children[:keep_n] = pop[order[:keep_n]]
            child_anchors = set(range(keep_n))

            decay = 1.0 - 0.70 * (g_it / max(1, iters_eff - 1))
            for k in range(keep_n, n_pop):
                p1 = pop[order[int(self.rng.integers(0, max(2, n_pop // 3)))]]
                p2 = pop[order[int(self.rng.integers(0, max(3, n_pop // 2)))]]
                p3 = pop[order[int(self.rng.integers(0, n_pop))]]

                if use_aco and k % 4 == 0:
                    # Directional Queen Ant ACOR sampling tightly anchored around best_x
                    bias = np.array([queen.directional_bias(j) for j in range(n_gen)])
                    step = self.rng.normal(0.0, 0.35 * queen.elite_std * decay) + 0.004 * decay * span * bias
                    cand = 0.15 * queen.elite_center + 0.85 * best_x + step
                elif k % 4 == 1:
                    # Differential-evolution current-to-best direction (excellent for curved OPF valleys)
                    F = float(self.rng.uniform(0.35, 0.85))
                    cand = best_x + F * (p1 - p2) + 0.25 * F * (p2 - p3)
                elif k % 4 == 2:
                    # BLX-alpha / SBX blend crossover between strong antibodies
                    alpha = self.rng.uniform(-0.10, 1.10, size=n_gen)
                    cand = alpha * p1 + (1.0 - alpha) * p2
                else:
                    # Affinity-inversed clonal hypermutation
                    rank_pos = float(k - keep_n) / max(1, n_pop - keep_n)
                    sigma = (0.008 + 0.05 * rank_pos) * decay * span
                    cand = best_x + self.rng.normal(0.0, sigma)
                children[k] = gate.enforce_treg_tolerance(cand)

            # Surrogate screen (Top 40% + elites unconditional) -> skips weak infeasible clones
            anchor_ref = best_ver if best_ver.pf_res is not None else base_ver
            anchor_x_ref = best_x if best_ver.pf_res is not None else x0
            eval_idxs = (
                self._surrogate_screen(
                    children, anchor_x_ref, anchor_ref, dc_info, gate,
                    child_anchors, keep_frac=keep_frac_eff,
                )
                if plan.allow_surrogate_screen else list(range(n_pop))
            )

            next_pop = [children[i] for i in eval_idxs]
            next_vers = [gate.verify(children[i], v_init=v_warm) for i in eval_idxs]
            improved = False
            for xi, vi in zip(next_pop, next_vers):
                if self._rank_tuple(vi) < self._rank_tuple(best_ver):
                    best_ver = vi
                    best_x = xi.copy()
                    improved = True
                    if vi.pf_res is not None:
                        v_warm = vi.pf_res["V"].copy()

            stall = 0 if improved else (stall + 1)

            merged_x = list(next_pop)
            merged_v = list(next_vers)
            for idx_old in order:
                if len(merged_x) >= n_pop:
                    break
                merged_x.append(pop[idx_old])
                merged_v.append(vers_full[idx_old])
            pop = np.array(merged_x[:n_pop], dtype=float)
            vers_full = merged_v[:n_pop]
            trace.append(float(best_ver.cost if best_ver.feasible else best_ver.penalty_score))

            if stall >= 3 and g_it < iters_eff - 2:
                c_tmp = np.array([v.cost if v.feasible else v.penalty_score for v in vers_full], dtype=float)
                f_tmp = np.array([v.feasible for v in vers_full], dtype=bool)
                pop, _ = bone_marrow.apoptosis_and_replenish(pop, c_tmp, f_tmp, lb, ub, best_x)
                vers_full = [gate.verify(pop[i], v_init=v_warm) for i in range(n_pop)]
                best_idx = min(range(len(vers_full)), key=lambda idx: self._rank_tuple(vers_full[idx]))
                if self._rank_tuple(vers_full[best_idx]) < self._rank_tuple(best_ver):
                    best_ver = vers_full[best_idx]
                    best_x = pop[best_idx].copy()
                stall = 0

        return best_ver, best_x, trace


@dataclass
class ImmuneSolveReport:
    scenario_id: str
    algorithm: str
    feasible: bool
    cost: float
    total_over: float
    min_v_pu: float
    max_v_pu: float
    losses_mw: float
    slack_mw: float
    pg_full: np.ndarray
    nr_evals: int
    time_ms: float
    shed_mw: float
    severity: str
    memory_hit: bool
    memory_cos: float
    lp_feasible: bool
    trace: List[float]
    llm_log: List[dict] = field(default_factory=list)
    extra: Dict[str, object] = field(default_factory=dict)


class ImmuneKSolver:
    """
    Top-level 4-Pillar Immune-K Congestion & Emergency MAS Coordinator
    ------------------------------------------------------------------
    Combines:
      Stage 1: Kinetic K-Cell Trust-Region Secant SLP (fast smooth global convergence in ~8-16 NR evals)
      Stage 2: SQLite Cosine >= 0.995 Memory Adaptation (recalls & adapts in ~4-8 NR evals)
      Stage 3: Surrogate-Screened B-Cell Swarm + CD8+ Isolator (multi-modal Valve-Point / POZ / Crisis)
      Timescale 2: Free/Local/OmniRoute Multi-LLM Advisory outside fast control path
    """

    def __init__(self, ln_server: Optional[LymphNodeServer] = None, llm_router=None, use_learning: bool = True):
        self.ln_server = ln_server or LymphNodeServer(cosine_threshold=0.995)
        self.llm_router = llm_router
        self.use_learning = use_learning
        self.learning = ImmuneLearningEngine(vault=self.ln_server.vault) if use_learning else None
        self.consciousness: Optional[ConsciousnessCore] = None

    def _run_llm_advisory(
        self,
        dna: AntigenDNA,
        plan: ColonyPlan,
        report: ImmuneSolveReport,
        gate: ThymusGate,
    ) -> List[dict]:
        """Timescale-2 bounded multi-tier Free/Local/OmniRoute LLM trace."""
        if self.llm_router is None:
            return []
        logs = []
        g_idx = min(4, len(gate.coeffs) - 1)
        p_cur = float(report.pg_full[g_idx])
        p_min, p_max = float(gate.pmin[g_idx]), float(gate.pmax[g_idx])
        mc = float(gate.coeffs[g_idx][1]) + 2.0 * float(gate.coeffs[g_idx][0]) * p_cur
        try:
            r_edge = self.llm_router.chat_tier(
                "edge",
                "You are Generator Agent GEN-5 in an AC grid MAS. Reply in <=20 words.",
                f"Immune-K {dna.severity}: limits=[{p_min:.0f},{p_max:.0f}] MW, current={p_cur:.1f} MW, MC=${mc:.2f}/MWh. Confirm flexibility.",
                max_tokens=48,
            )
            logs.append({"role": f"GeneratorAgent-G{g_idx+1}", "tier": "edge", "provider": r_edge["provider"], "model": r_edge["model"], "ms": r_edge["latency_ms"], "text": r_edge["text"]})
        except Exception as e:
            logs.append({"role": f"GeneratorAgent-G{g_idx+1}", "tier": "edge", "error": str(e)[:80]})

        try:
            r_tac = self.llm_router.chat_tier(
                "tactical",
                "You are CD4+ Helper T-Cell in the Immune-K congestion MAS. Reply in <=25 words.",
                f"Scenario={dna.scenario_id}, infected={dna.infected_branches}, mem_hit={report.memory_hit}, shed={report.shed_mw:.1f} MW. Summarize action.",
                max_tokens=56,
            )
            logs.append({"role": "CD4HelperAgent", "tier": "tactical", "provider": r_tac["provider"], "model": r_tac["model"], "ms": r_tac["latency_ms"], "text": r_tac["text"]})
        except Exception as e:
            logs.append({"role": "CD4HelperAgent", "tier": "tactical", "error": str(e)[:80]})

        if report.shed_mw > 0.01:
            try:
                r_vir = self.llm_router.chat_tier(
                    "virus",
                    "You are CD8+ Virus Killer Agent in Immune-K. Justify emergency shedding in <=25 words.",
                    f"{dna.scenario_id}: redispatch insufficient for {dna.total_over_mw:.1f} MW overload; shed={report.shed_mw:.2f} MW.",
                    max_tokens=56,
                )
                logs.append({"role": "CD8KillerAgent", "tier": "virus", "provider": r_vir["provider"], "model": r_vir["model"], "ms": r_vir["latency_ms"], "text": r_vir["text"]})
            except Exception as e:
                logs.append({"role": "CD8KillerAgent", "tier": "virus", "error": str(e)[:80]})

        try:
            r_aud = self.llm_router.chat_tier(
                "auditor",
                "You are Immune-K Thymus NERC Compliance Auditor. Reply PASS/FAIL + <=20 word reason.",
                f"{dna.scenario_id}: feasible={report.feasible}, cost=${report.cost:.2f}/hr, over={report.total_over:.4f}, Vmin={report.min_v_pu:.4f}, shed={report.shed_mw:.2f} MW.",
                max_tokens=56,
            )
            logs.append({"role": "ThymusComplianceAuditor", "tier": "auditor", "provider": r_aud["provider"], "model": r_aud["model"], "ms": r_aud["latency_ms"], "text": r_aud["text"]})
        except Exception as e:
            logs.append({"role": "ThymusComplianceAuditor", "tier": "auditor", "error": str(e)[:80]})
        return logs

    def _kinetic_slp_converge(
        self,
        case: dict,
        gate: ThymusGate,
        dendritic: DendriticCell,
        neutrophil: NeutrophilCell,
        start_x: np.ndarray,
        start_ver: VerificationResult,
        dc_start: Optional[dict],
        trace: List[float],
        max_rounds: int = 3,
        trust_schedule_override: Optional[Tuple[float, ...]] = None,
        qp_margin: float = 0.0002,
        cold: bool = False,
        v_guard: Optional[float] = None,
    ) -> Tuple[VerificationResult, np.ndarray]:
        """Stage-1/2 K-Cell Jacobian Surrogate-QP kinetic solver (global AC-OPF optimum in ~4-10 NR evals).
        `cold=True`: every check is a fresh power flow from the case set-points (no warm-start chaining),
        so the accepted result depends on the dispatch alone."""
        best_ver = start_ver
        best_x = start_x.copy()
        dc_cur = dc_start
        v_warm = None if cold else (start_ver.pf_res["V"].copy() if start_ver.pf_res is not None else None)

        trust_schedule = (trust_schedule_override or (0.90, 0.70, 0.40, 0.18))[:max_rounds]
        for r_idx, step_frac in enumerate(trust_schedule):
            if dc_cur is None or not best_ver.converged:
                break
            x_qp, qp_ok = neutrophil.solve_surrogate_qp(
                gate, dc_cur, best_ver, best_x, guard_margin=qp_margin, trust_radius_frac=step_frac,
                v_guard=v_guard,
            )
            if not qp_ok:
                x_qp, qp_ok, _ = neutrophil.solve_lp(
                    gate, dc_cur, best_ver, best_x, guard_margin=qp_margin, trust_radius_frac=step_frac
                )
            if not qp_ok and best_ver.feasible:
                continue
            prev_cost = best_ver.cost if best_ver.feasible else 1e12
            step_improved = False
            for alpha in (1.0, 0.5):
                x_try = gate.enforce_treg_tolerance((1.0 - alpha) * best_x + alpha * x_qp)
                if np.max(np.abs(x_try - best_x)) < 5e-4:
                    continue
                need_jac = (r_idx < len(trust_schedule) - 1)
                ver_try = gate.verify(x_try, v_init=v_warm, return_jacobian=need_jac)
                if ver_try.pf_res is not None and not cold:
                    v_warm = ver_try.pf_res["V"].copy()
                if BCellWorkerSwarm._rank_tuple(ver_try) < BCellWorkerSwarm._rank_tuple(best_ver):
                    best_ver = ver_try
                    best_x = x_try.copy()
                    trace.append(float(best_ver.cost if best_ver.feasible else best_ver.penalty_score))
                    step_improved = True
                    if need_jac:
                        dc_cur = dendritic.extract(case, gate, ver_try)
                    break
            if best_ver.feasible and step_improved and prev_cost < 1e11:
                if (prev_cost - best_ver.cost) / max(prev_cost, 1.0) < 1e-5 and r_idx >= 1:
                    break
            if not step_improved and best_ver.feasible and r_idx < len(trust_schedule) - 1:
                ver_j = gate.verify(best_x, v_init=v_warm, return_jacobian=True)
                dc_cur = dendritic.extract(case, gate, ver_j)

        return best_ver, best_x

    def _fresh_audit(
        self,
        case: dict,
        gate: ThymusGate,
        dendritic: DendriticCell,
        neutrophil: NeutrophilCell,
        best_x: np.ndarray,
        best_ver: VerificationResult,
        trace: List[float],
        x_base: Optional[np.ndarray] = None,
        base_ver: Optional[VerificationResult] = None,
    ) -> Tuple[VerificationResult, np.ndarray, str]:
        """Final Thymus audit: re-verify the chosen dispatch with a fresh AC power flow (case set-points,
        no warm start). With generator Q limits, a warm-started power flow can land on a different PV/PQ
        state than a fresh one, so a dispatch accepted during the search may violate limits when solved
        from scratch. If the fresh check fails:
          1. repair with fresh checks only (line guard widened each round, linearized |V| guard), starting
             from the failed candidate and, separately, from the fresh base-case state;
          2. re-optimize cost from the cheapest repaired point, still with fresh checks only.
        The returned verification is always a fresh one."""
        fv = gate.verify(best_x, return_jacobian=True)
        if fv.feasible:
            return fv, best_x, "pass"

        def _repair(v0, x0_):
            cur_v, cur_x = v0, x0_.copy()
            for margin in (0.002, 0.005, 0.01, 0.02):
                dc = dendritic.extract(case, gate, cur_v)
                if dc is None:
                    break
                v_r, x_r = self._kinetic_slp_converge(
                    case, gate, dendritic, neutrophil, cur_x, cur_v, dc, trace,
                    max_rounds=3, trust_schedule_override=(0.30, 0.15, 0.08),
                    qp_margin=margin, cold=True, v_guard=0.002,
                )
                if v_r.feasible:
                    return v_r, x_r
                if BCellWorkerSwarm._rank_tuple(v_r) < BCellWorkerSwarm._rank_tuple(cur_v):
                    cur_v, cur_x = v_r, x_r.copy()
                if cur_v.pf_res is None or "_nr_state" not in cur_v.pf_res:
                    cur_v = gate.verify(cur_x, return_jacobian=True)
            return cur_v, cur_x

        starts = [(fv, best_x)]
        if x_base is not None and base_ver is not None and base_ver.converged:
            starts.append((base_ver, x_base))
        repaired = [_repair(v0, x0_) for v0, x0_ in starts]
        feas = [(v, x) for v, x in repaired if v.feasible]
        if not feas:
            v_b, x_b = min(repaired, key=lambda vx: BCellWorkerSwarm._rank_tuple(vx[0]))
            return v_b, x_b, "failed"
        v_b, x_b = min(feas, key=lambda vx: vx[0].cost)

        # Cost re-optimization from the repaired point (fresh checks; only feasible improvements accepted)
        if v_b.pf_res is None or "_nr_state" not in v_b.pf_res:
            v_b = gate.verify(x_b, return_jacobian=True)
        dc = dendritic.extract(case, gate, v_b)
        if dc is not None:
            v_p, x_p = self._kinetic_slp_converge(
                case, gate, dendritic, neutrophil, x_b, v_b, dc, trace,
                max_rounds=4, trust_schedule_override=(0.50, 0.30, 0.15, 0.08),
                qp_margin=0.0005, cold=True, v_guard=0.001,
            )
            if v_p.feasible and v_p.cost <= v_b.cost:
                v_b, x_b = v_p, x_p
        return v_b, x_b, "repaired"

    def solve(
        self,
        case: dict,
        scenario_id: str = "S1",
        line_limit: Optional[float] = 30.0,
        limit_mode: str = "MW",
        coeffs: Optional[Sequence[Tuple[float, float, float]]] = None,
        valve_terms: Optional[Sequence[Tuple[float, float]]] = None,
        load_scale: float = 1.0,
        pd_override: Optional[np.ndarray] = None,
        qd_override: Optional[np.ndarray] = None,
        poz_zones: Optional[dict] = None,
        seed: int = 0,
        use_aco: bool = True,
        with_llm: bool = False,
        force_virus_test: bool = False,
        escalate: bool = True,
        use_recall: bool = True,
        use_qp: bool = True,
        use_swarm: bool = True,
        use_shed: bool = True,
    ) -> ImmuneSolveReport:
        """`escalate=False` = reflex mode: kinetic fast path only (no B-cell swarm, no CD8 shed).
        Used for optional healing margins, where backing off is better than a slow search."""
        t0 = time.perf_counter()
        rng = np.random.default_rng(seed)
        bm = BoneMarrow(rng=rng)
        gate = ThymusGate(
            case, line_limit=line_limit, limit_mode=limit_mode,
            coeffs=coeffs, valve_terms=valve_terms,
            load_scale=load_scale, pd_override=pd_override, qd_override=qd_override,
            poz_zones=poz_zones,
        )
        x0 = gate.enforce_treg_tolerance(case["gen"][gate.ctrl_pos, 1].copy())
        base_ver = gate.verify(x0, return_jacobian=True)

        macrophage = MacrophageAgent()
        dna = macrophage.inspect(scenario_id, case, gate, bm, self.ln_server, base_ver)

        alg_base = "Immune-K" if use_aco else "Immune-K (GA)"

        # Zero-congestion fast self-tolerance bypass (no autoimmunity!)
        if base_ver.feasible and not force_virus_test:
            ms = (time.perf_counter() - t0) * 1000.0
            rep = ImmuneSolveReport(
                scenario_id=scenario_id, algorithm=alg_base,
                feasible=True, cost=base_ver.cost, total_over=0.0,
                min_v_pu=base_ver.min_v_pu, max_v_pu=base_ver.max_v_pu,
                losses_mw=base_ver.losses_mw, slack_mw=float(base_ver.pg_full[gate.slack_pos]),
                pg_full=base_ver.pg_full, nr_evals=gate.nr_evals, time_ms=ms,
                shed_mw=0.0, severity=dna.severity, memory_hit=False, memory_cos=0.0,
                lp_feasible=True, trace=[base_ver.cost],
            )
            self.ln_server.vault.log_run(
                scenario_id, alg_base, len(case["bus"]), True, rep.cost, 0.0, 0.0,
                rep.min_v_pu, rep.nr_evals, ms, False, 0.0, dna.severity,
            )
            if with_llm:
                rep.llm_log = self._run_llm_advisory(dna, bm.dispense_colony(len(case["bus"]), len(case["gen"]), 0, 1.0, 0.0, base_ver.min_v_pu), rep, gate)
            return rep

        dendritic = DendriticCell()
        dc_info = dendritic.extract(case, gate, base_ver)
        neutrophil = NeutrophilCell()
        cd4 = CD4HelperAgent()
        seeds, tags, recall_cos, lp_ok, recalled_v_init = cd4.assemble_seeds(
            dna, self.ln_server, gate, neutrophil, dc_info, base_ver, x0, use_recall=use_recall
        )
        mem_hit = "memory_recall" in tags

        plan = bm.dispense_colony(
            n_bus=len(case["bus"]), n_gen=len(case["gen"]),
            n_overloaded=len(dna.infected_branches),
            max_ratio=dna.max_flow_ratio, total_mw_over=dna.total_over_mw,
            min_v_pu=dna.min_v_pu, v_min_limit=float(np.min(gate.vmin)),
            nr_converged=base_ver.converged, lp_feasible_hint=lp_ok,
        )

        is_smooth = (gate.valve_terms is None and not gate.poz_zones)
        v_warm_init = recalled_v_init if recalled_v_init is not None else (base_ver.pf_res["V"] if base_ver.pf_res else None)

        # Level-3 Online Learning Advice (LinUCB Bandit meta-policy + RLS Dispatch generalization seed)
        arm, pred_pg, feat_l, ctx_l = None, None, None, None
        lb_c = gate.pmin[gate.ctrl_pos]
        ub_c = gate.pmax[gate.ctrl_pos]
        if self.learning is not None:
            arm, pred_pg, feat_l, ctx_l = self.learning.advise(
                n_bus=len(case["bus"]), n_ctrl=len(x0),
                pd_norm=dna.pd_norm, total_pd_mw=dna.total_pd_mw,
                max_ratio=dna.max_flow_ratio, n_infected=len(dna.infected_branches),
                has_outage=bool(dna.outage_branches), is_mva=(gate.limit_mode == "MVA"),
                is_smooth=is_smooth, mem_hit=mem_hit, lb=lb_c, ub=ub_c,
            )
            plan.surrogate_keep_frac = max(plan.surrogate_keep_frac, arm.keep_frac)
            if plan.bcell_workers > 0:
                plan.bcell_workers = max(12, int(round(plan.bcell_workers * arm.bcell_scale)))
            if pred_pg is not None and not mem_hit:
                pred_snapped = gate.enforce_treg_tolerance(pred_pg)
                if not any(np.max(np.abs(pred_snapped - s)) < 1.0 for s in seeds):
                    seeds.append(pred_snapped)
                    tags.append("rls_learned_policy")

        # STAGE 1 & 2 FAST PATH: K-Cell Surrogate-QP from Memory Vault, RLS Learned Policy, or Base State
        trust_ovr = arm.trust_schedule if arm is not None else None
        qp_m = arm.qp_margin if arm is not None else 0.0002

        if is_smooth and lp_ok and use_qp:
            if mem_hit:
                mem_ver = gate.verify(seeds[0], v_init=v_warm_init, return_jacobian=True)
                dc_m = dendritic.extract(case, gate, mem_ver) if mem_ver.converged else dc_info
                best_ver, best_x = mem_ver, seeds[0].copy()
                trace = [float(best_ver.cost if best_ver.feasible else best_ver.penalty_score)]
                best_ver, best_x = self._kinetic_slp_converge(
                    case, gate, dendritic, neutrophil, best_x, best_ver, dc_m, trace,
                    max_rounds=2, trust_schedule_override=trust_ovr, qp_margin=qp_m,
                )
            elif "rls_learned_policy" in tags and pred_pg is not None:
                # Try warm-starting kinetic QP from Level-3 RLS learned policy if it improves over base_ver!
                pol_x = gate.enforce_treg_tolerance(pred_pg)
                pol_ver = gate.verify(pol_x, v_init=v_warm_init, return_jacobian=True)
                if BCellWorkerSwarm._rank_tuple(pol_ver) < BCellWorkerSwarm._rank_tuple(base_ver) and pol_ver.converged:
                    dc_p = dendritic.extract(case, gate, pol_ver)
                    best_ver, best_x = pol_ver, pol_x
                    trace = [float(best_ver.cost if best_ver.feasible else best_ver.penalty_score)]
                    best_ver, best_x = self._kinetic_slp_converge(
                        case, gate, dendritic, neutrophil, best_x, best_ver, dc_p, trace,
                        max_rounds=2 if len(case["bus"]) <= 40 else 3,
                        trust_schedule_override=trust_ovr, qp_margin=qp_m,
                    )
                else:
                    trace = [float(base_ver.cost if base_ver.feasible else base_ver.penalty_score)]
                    n_r = 4 if len(case["bus"]) > 40 else 3
                    best_ver, best_x = self._kinetic_slp_converge(
                        case, gate, dendritic, neutrophil, x0, base_ver, dc_info, trace,
                        max_rounds=n_r, trust_schedule_override=trust_ovr, qp_margin=qp_m,
                    )
            else:
                trace = [float(base_ver.cost if base_ver.feasible else base_ver.penalty_score)]
                n_r = 4 if len(case["bus"]) > 40 else 3
                best_ver, best_x = self._kinetic_slp_converge(
                    case, gate, dendritic, neutrophil, x0, base_ver, dc_info, trace,
                    max_rounds=n_r, trust_schedule_override=trust_ovr, qp_margin=qp_m,
                )
            seed_vers = [best_ver]
        else:
            seed_vers = [gate.verify(s, v_init=v_warm_init, return_jacobian=(i == 0)) for i, s in enumerate(seeds)]
            best_seed_idx = min(range(len(seed_vers)), key=lambda idx: BCellWorkerSwarm._rank_tuple(seed_vers[idx]))
            best_ver = seed_vers[best_seed_idx]
            best_x = seeds[best_seed_idx].copy()
            trace = [float(best_ver.cost if best_ver.feasible else best_ver.penalty_score)]

        # STAGE 3 ESCALATION: Run B-Cell Swarm ONLY if non-smooth/multi-modal OR kinetic stage infeasible
        if escalate and use_swarm and ((not is_smooth) or (not best_ver.feasible)):
            queen = QueenAntManager(len(x0), gate.pmin[gate.ctrl_pos], gate.pmax[gate.ctrl_pos])
            swarm = BCellWorkerSwarm(rng=rng)
            best_ver, best_x, swarm_trace = swarm.run(
                gate, bm, queen, plan, seeds, seed_vers, base_ver, x0, dc_info, use_aco=use_aco,
            )
            trace.extend(swarm_trace[1:])

            # Coordinate sine-trough local polish for Non-Smooth Valve-Point (microsecond surrogate + <=6 NR evals)
            if best_ver.feasible and gate.valve_terms is not None:
                v_w = best_ver.pf_res["V"] if best_ver.pf_res else v_warm_init
                lb_c, ub_c = gate.pmin[gate.ctrl_pos], gate.pmax[gate.ctrl_pos]
                for k_g, gi in enumerate(gate.ctrl_pos):
                    if gi < len(gate.valve_terms):
                        _, fi = gate.valve_terms[gi]
                        step_pi = np.pi / max(float(fi), 1e-6)
                        troughs = [float(gate.pmin[gi]) + j * step_pi for j in range(12)
                                   if lb_c[k_g] <= float(gate.pmin[gi]) + j * step_pi <= ub_c[k_g]]
                        # Test 2 nearest valve troughs around current best_x[k_g]
                        troughs.sort(key=lambda t: abs(t - best_x[k_g]))
                        for t_val in troughs[:2]:
                            cand_t = best_x.copy()
                            cand_t[k_g] = t_val
                            cand_t = gate.enforce_treg_tolerance(cand_t)
                            ver_t = gate.verify(cand_t, v_init=v_w)
                            if ver_t.feasible and ver_t.cost < best_ver.cost:
                                best_ver = ver_t
                                best_x = cand_t
                                trace.append(ver_t.cost)
                                if ver_t.pf_res:
                                    v_w = ver_t.pf_res["V"]

        # Final Thymus audit: the reported dispatch must pass a fresh (cold-start) AC power flow
        audit = "skipped (search infeasible)"
        if best_ver.feasible:
            best_ver, best_x, audit = self._fresh_audit(
                case, gate, dendritic, neutrophil, best_x, best_ver, trace,
                x_base=x0, base_ver=base_ver,
            )

        shed_mw = 0.0
        shed_info = {}
        # Confirmed CD8+ Virus Killer strictly when generation-only cannot cure threat!
        if escalate and use_shed and ((not best_ver.feasible) or force_virus_test):
            if not best_ver.feasible:
                cd8 = CD8KillerAgent()
                cd8_ver, _, shed_mw, shed_info = cd8.execute_emergency_shed(case, gate, base_ver, best_x, self.ln_server)
                if cd8_ver is not None and (cd8_ver.feasible or cd8_ver.total_over < best_ver.total_over):
                    best_ver = cd8_ver
                    trace.append(best_ver.cost if best_ver.feasible else best_ver.penalty_score)

        # Store verified non-shed dispatch in persistent SQLite Immune Memory DB
        if best_ver.feasible and shed_mw <= 1e-6:
            v_fin = best_ver.pf_res["V"] if best_ver.pf_res else None
            self.ln_server.vault.store(
                dna, best_x, best_ver.cost,
                vmin_pu=best_ver.min_v_pu, losses_mw=best_ver.losses_mw, v_init=v_fin,
            )

        # Level-3 Online Learning Update (RLS Dispatch Policy + LinUCB Bandit + SQLite log)
        learn_summary: Optional[LearningStepSummary] = None
        if self.learning is not None and arm is not None and feat_l is not None and ctx_l is not None:
            ctrl_sol = best_ver.pg_full[gate.ctrl_pos] if best_ver.pg_full is not None else best_x
            learn_summary = self.learning.learn_from_episode(
                scenario_id=scenario_id, n_bus=len(case["bus"]), n_ctrl=len(x0),
                arm=arm, feat=feat_l, ctx=ctx_l, lb=lb_c, ub=ub_c,
                feasible=best_ver.feasible, cost=float(best_ver.cost),
                base_cost=float(base_ver.cost), nr_evals=gate.nr_evals,
                shed_mw=float(shed_mw), best_ctrl=ctrl_sol,
            )
            self.ln_server.bus.publish("LEARNING_UPDATED", "ImmuneLearningEngine", {
                "arm": learn_summary.arm_name,
                "policy_mae_mw": learn_summary.policy_mae_mw,
                "rls_samples": learn_summary.rls_samples,
                "reward": learn_summary.reward,
            })

        ms = (time.perf_counter() - t0) * 1000.0
        alg = alg_base + (" + CD8" if shed_mw > 1e-6 else "")

        self.ln_server.bus.publish("THYMUS_AUDIT", "ThymusGate", {
            "scenario_id": scenario_id,
            "feasible": best_ver.feasible,
            "cost": round(best_ver.cost, 2),
            "nr_evals": gate.nr_evals,
            "time_ms": round(ms, 2),
        })
        self.ln_server.vault.log_run(
            scenario_id, alg, len(case["bus"]), best_ver.feasible, float(best_ver.cost),
            float(best_ver.total_over), float(shed_mw), float(best_ver.min_v_pu),
            gate.nr_evals, float(ms), mem_hit, float(recall_cos or 0.0), dna.severity,
        )

        ai_layers = {
            "L1_Sensory_Kalman_SpikeGuard": f"severity={dna.severity}, cos={recall_cos or 0.0:.4f}",
            "L2_Jacobian_Surrogate": f"lp_feasible={lp_ok}, dc_ready={dc_info is not None}",
            "L3_Online_Learning": (
                f"arm={learn_summary.arm_name}, rls_samples={learn_summary.rls_samples}, "
                f"mae={learn_summary.policy_mae_mw:.2f}MW, reward={learn_summary.reward:.3f}"
                if learn_summary else "disabled"
            ),
            "L4_Cognitive_Executive": (
                self.consciousness.history[-1].intent if (self.consciousness and self.consciousness.history) else f"colony={plan.severity}"
            ),
            "L5_Thymus_LLM_Audit": f"feasible={best_ver.feasible}, llm_enabled={with_llm}",
        }

        rep = ImmuneSolveReport(
            scenario_id=scenario_id,
            algorithm=alg,
            feasible=best_ver.feasible,
            cost=float(best_ver.cost),
            total_over=float(best_ver.total_over),
            min_v_pu=float(best_ver.min_v_pu),
            max_v_pu=float(best_ver.max_v_pu),
            losses_mw=float(best_ver.losses_mw),
            slack_mw=float(best_ver.pg_full[gate.slack_pos]),
            pg_full=best_ver.pg_full,
            nr_evals=gate.nr_evals,
            time_ms=float(ms),
            shed_mw=float(shed_mw),
            severity=dna.severity,
            memory_hit=mem_hit,
            memory_cos=float(recall_cos or 0.0),
            lp_feasible=lp_ok,
            trace=trace,
            extra={
                "colony_plan": plan,
                "shed_info": shed_info,
                "seed_tags": tags,
                "fresh_audit": audit,
                "learning": learn_summary,
                "ai_layers": ai_layers,
            },
        )
        if with_llm:
            rep.llm_log = self._run_llm_advisory(dna, plan, rep, gate)
        return rep

    def predict_and_act(
        self,
        case: dict,
        pd_meas: np.ndarray,
        qd_meas: np.ndarray,
        pg_current_ctrl: Optional[np.ndarray] = None,
        scenario_id: str = "Stream",
        line_limit: float = 30.0,
        limit_mode: str = "MW",
        reflect_with_llm: bool = False,
    ) -> Tuple[ConsciousDecision, ImmuneSolveReport]:
        """
        Predictive Autonomous Closed-Loop Control Step:
        Combines Kalman load tracking + Markov regime prediction + Purpose-Bound
        ConsciousnessCore + Immune-K fast solver to prevent congestion BEFORE t+1 hits.
        """
        if self.consciousness is None or self.consciousness.kalman.n_bus != len(case["bus"]):
            self.consciousness = ConsciousnessCore(
                n_bus=len(case["bus"]), ln_server=self.ln_server, llm_router=self.llm_router
            )

        gate_now = ThymusGate(case, line_limit=line_limit, limit_mode=limit_mode, pd_override=pd_meas, qd_override=qd_meas)
        x_cur = gate_now.enforce_treg_tolerance(
            pg_current_ctrl if pg_current_ctrl is not None else case["gen"][gate_now.ctrl_pos, 1].copy()
        )
        ver_now = gate_now.verify(x_cur)
        bm = BoneMarrow()
        dna_now = MacrophageAgent().inspect(scenario_id, case, gate_now, bm, self.ln_server, ver_now)

        # Peek Kalman forecast before deliberate() updates covariance so predicted ratio is exact
        # First update temporary copy via consciousness.deliberate after computing predicted ratio using extrapolated ramp
        kal = self.consciousness.kalman
        if kal.initialized:
            # Blend current Kalman velocity with instantaneous load delta for zero-lag ramp lock-in
            inst_rate = (pd_meas - kal.pd_level) / max(kal.dt, 1e-6)
            inst_q_rate = (qd_meas - kal.qd_level) / max(kal.dt, 1e-6)
            rate_est = inst_rate if kal.steps <= 1 else (0.55 * kal.pd_rate + 0.45 * inst_rate)
            q_rate_est = inst_q_rate if kal.steps <= 1 else (0.55 * kal.qd_rate + 0.45 * inst_q_rate)
            pd_next_est = np.maximum(0.0, pd_meas + kal.dt * rate_est)
            qd_next_est = np.maximum(0.0, qd_meas + kal.dt * q_rate_est)
        else:
            pd_next_est, qd_next_est = pd_meas.copy(), qd_meas.copy()

        gate_pred = ThymusGate(case, line_limit=line_limit, limit_mode=limit_mode, pd_override=pd_next_est, qd_override=qd_next_est)
        ver_pred = gate_pred.verify(x_cur)
        mem_cell, _, _ = self.ln_server.vault.recall(dna_now)

        dec = self.consciousness.deliberate(
            scenario_id=scenario_id,
            pd_meas=pd_meas,
            qd_meas=qd_meas,
            current_regime=dna_now.severity,
            current_max_ratio=ver_now.max_flow_ratio,
            predicted_max_ratio=ver_pred.max_flow_ratio,
            memory_available=(mem_cell is not None),
            reflect_with_llm=reflect_with_llm,
        )

        # Autonomous Purpose-Driven Actuation (graduated horizon corridor so t+1 guard NEVER violates t!)
        if dec.intent == "AUTONOMOUS_PREEMPTIVE_REDISPATCH":
            rep = None
            for beta in (1.0, 0.70, 0.40):
                pd_try = (1.0 - beta) * pd_meas + beta * pd_next_est
                qd_try = (1.0 - beta) * qd_meas + beta * qd_next_est
                cand_rep = self.solve(
                    case, scenario_id=f"{scenario_id}_preemptive", line_limit=line_limit,
                    limit_mode=limit_mode, pd_override=pd_try, qd_override=qd_try, seed=0,
                )
                ver_check_now = gate_now.verify(cand_rep.pg_full[gate_now.ctrl_pos])
                if ver_check_now.feasible and cand_rep.shed_mw <= 1e-6:
                    rep = cand_rep
                    break
            if rep is None:
                rep = self.solve(
                    case, scenario_id=f"{scenario_id}_cur_safe", line_limit=line_limit,
                    limit_mode=limit_mode, pd_override=pd_meas, qd_override=qd_meas, seed=0,
                )
        elif dec.intent in ("AUTONOMOUS_IMMEDIATE_CURE", "AUTONOMOUS_EMERGENCY_CONTAINMENT"):
            rep = self.solve(
                case, scenario_id=scenario_id, line_limit=line_limit,
                limit_mode=limit_mode, pd_override=pd_meas, qd_override=qd_meas, seed=0,
            )
        else:
            # VIGILANT_STANDBY or MEMORY_PREWARM: preserve current dispatch if already optimal/safe, else light solve
            if ver_now.feasible:
                rep = ImmuneSolveReport(
                    scenario_id=scenario_id, algorithm="Immune-K (Conscious-Hold)",
                    feasible=True, cost=ver_now.cost, total_over=0.0,
                    min_v_pu=ver_now.min_v_pu, max_v_pu=ver_now.max_v_pu,
                    losses_mw=ver_now.losses_mw, slack_mw=float(ver_now.pg_full[gate_now.slack_pos]),
                    pg_full=ver_now.pg_full, nr_evals=2, time_ms=2.0,
                    shed_mw=0.0, severity=dna_now.severity, memory_hit=(mem_cell is not None),
                    memory_cos=1.0 if mem_cell else 0.0, lp_feasible=True, trace=[ver_now.cost],
                )
            else:
                rep = self.solve(
                    case, scenario_id=scenario_id, line_limit=line_limit,
                    limit_mode=limit_mode, pd_override=pd_meas, qd_override=qd_meas, seed=0,
                )

        return dec, rep


# Backward-compatible alias
ImmuneGridSolver = ImmuneKSolver
