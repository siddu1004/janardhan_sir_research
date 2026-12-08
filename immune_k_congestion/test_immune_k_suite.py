"""
Comprehensive Unit & Fault-Audit Test Suite for Immune-K Framework
==================================================================
Verifies physics, numerical Jacobians, SQLite Memory DB persistence,
Kalman filter + Markov chain predictions, Purpose-Bound Consciousness
agency, fault detection & CD8+ self-healing, Valve-Point + POZ, and IEEE 57-bus.
"""
import os
import sys
import tempfile
import unittest
import numpy as np

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from loadflow_nr import load_case30, load_case57, case5_stagg, run_pf, compute_ac_sensitivities
from bone_marrow import BoneMarrow
from queen_manager import ThymusGate, QueenAntManager
from lymph_node_server import LymphNodeServer, AntigenDNA, SQLiteMemoryVault
from predictive_cortex import LoadKalmanTracker, RegimeMarkovChain, ConsciousnessCore, REGIMES
from immune_cells import ImmuneKSolver
from baselines import VALVE_TERMS_30, POZ_ZONES_30
from llm_router import LLMRouter, REGISTRY, TIER_CHAINS


class TestImmuneKSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c30 = load_case30()
        cls.c57 = load_case57()
        cls.c57["bus"][:, 12] = 0.92
        cls.c57["bus"][:, 11] = 1.07

    def test_01_powerflow_physics_and_jacobian_fd(self):
        pf5 = run_pf(case5_stagg())
        self.assertTrue(pf5["converged"])
        self.assertAlmostEqual(pf5["loss_p"], 6.122, places=2)

        pf30 = run_pf(self.c30, return_jacobian=True)
        self.assertAlmostEqual(pf30["Pg"][0], 25.9738, places=3)
        self.assertAlmostEqual(pf30["loss_p"], 2.4438, places=3)
        self.assertAlmostEqual(abs(pf30["flows"]["Pf"][15]), 37.0000, places=2)

        # Verify zero-probe Jacobian vs central finite difference on Line 15 wrt G5 (idx 4)
        sens = compute_ac_sensitivities(self.c30, pf30)
        eps = 1e-2
        pg_p = self.c30["gen"][:, 1].copy(); pg_p[4] += eps
        pg_m = self.c30["gen"][:, 1].copy(); pg_m[4] -= eps
        fd_pf = (run_pf(self.c30, pg=pg_p)["flows"]["Pf"][15] - run_pf(self.c30, pg=pg_m)["flows"]["Pf"][15]) / (2 * eps)
        self.assertAlmostEqual(float(sens["S_pf"][15, 3]), fd_pf, places=3)

    def test_02_thymus_treg_and_poz_clamping(self):
        gate = ThymusGate(self.c30, line_limit=30.0, poz_zones=POZ_ZONES_30)
        # Try placing G2 inside [48, 56] POZ -> snapped strictly outside
        snapped = gate.enforce_treg_tolerance(np.array([51.0, 31.0, 20.0, 15.0, 15.0]))
        self.assertFalse(48.0 < snapped[0] < 56.0)
        self.assertFalse(28.0 < snapped[1] < 34.0)

    def test_03_sqlite_memory_db_persistence_and_poisoning_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = os.path.join(tmp, "test_vault.db")
            ln1 = LymphNodeServer(db_path=db_file, load_existing=False)
            pd0 = self.c30["bus"][:, 2].copy()
            dna = AntigenDNA("S1", (), "MW", (15,), (9,), SQLiteMemoryVault.normalize_pd(pd0), float(pd0.sum()), 7.0, 1.23, 0.96, "MODERATE")
            v_pf = run_pf(self.c30)["V"]
            ln1.vault.store(dna, np.array([45., 30., 35., 20., 15.]), 806.46, v_init=v_pf)
            ln1.vault.close()

            # Reopen in fresh LymphNodeServer instance
            ln2 = LymphNodeServer(db_path=db_file, load_existing=True)
            cell_hit, cos_hit, _ = ln2.vault.recall(dna)
            self.assertIsNotNone(cell_hit)
            self.assertGreaterEqual(cos_hit, 0.999)

            # Non-uniform bus-12 spike must NOT match memorized profile (memory poisoning guard)
            pd_spike = pd0.copy(); pd_spike[11] += 40.0
            dna_spike = AntigenDNA("S_sp", (), "MW", (15,), (9,), SQLiteMemoryVault.normalize_pd(pd_spike), float(pd_spike.sum()), 15.0, 1.4, 0.95, "SEVERE")
            cell_miss, cos_miss, _ = ln2.vault.recall(dna_spike)
            self.assertIsNone(cell_miss)
            self.assertLess(cos_miss, 0.995)
            ln2.vault.close()

    def test_04_kalman_markov_and_consciousness_purpose_charter(self):
        kf = LoadKalmanTracker(n_bus=30)
        pd_base = self.c30["bus"][:, 2].copy()
        rng = np.random.default_rng(7)
        for t in range(5):
            true_pd = pd_base * (1.0 + 0.04 * t)
            noisy_pd = true_pd + rng.normal(0.0, 0.25, size=len(pd_base))
            kf.update(noisy_pd, self.c30["bus"][:, 3])
        pred_pd, _, sigma = kf.predict_ahead(horizon=1)
        self.assertGreater(float(pred_pd.sum()), float(pd_base.sum()) * 1.15)
        self.assertGreater(sigma, 0.0)

        with tempfile.TemporaryDirectory() as tmp:
            db_file = os.path.join(tmp, "mc.db")
            ln = LymphNodeServer(db_path=db_file, load_existing=False)
            mc = RegimeMarkovChain(ln_server=ln)
            for reg in ("NORMAL", "MODERATE", "SEVERE", "SEVERE"):
                mc.observe(reg)
            nxt, dist, esc = mc.predict("SEVERE")
            self.assertIn(nxt, REGIMES)
            self.assertAlmostEqual(float(np.sum(dist)), 1.0, places=5)
            self.assertGreater(esc, 0.30)

            mind = ConsciousnessCore(n_bus=30, ln_server=ln)
            # Simulate grid currently safe (ratio=0.95) yet Kalman predicts overload (pred_ratio=1.06)
            dec = mind.deliberate("Stream_T5", pd_base, self.c30["bus"][:, 3], "MODERATE", 0.95, 1.06, memory_available=True)
            self.assertEqual(dec.intent, "AUTONOMOUS_PREEMPTIVE_REDISPATCH")
            self.assertGreaterEqual(dec.purpose_alignment, 0.95)
            ln.vault.close()

    def test_05_immune_k_fast_s1_s6_s7_s8(self):
        ik = ImmuneKSolver(LymphNodeServer(db_path=":memory:"))
        # S1 fast convergence
        r1 = ik.solve(self.c30, "T_S1", 30.0, "MW", seed=0)
        self.assertTrue(r1.feasible)
        self.assertLessEqual(r1.cost, 807.0)
        self.assertLessEqual(r1.nr_evals, 10)

        # S6 severe virus self-healing via CD8+
        c_vir = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in self.c30.items()}
        c_vir["branch"][14, 10] = 0.0
        r6 = ik.solve(c_vir, "T_S6", 22.0, "MW", load_scale=1.25, seed=0)
        self.assertTrue(r6.feasible)
        self.assertGreater(r6.shed_mw, 0.0)
        self.assertEqual(r6.total_over, 0.0)

        # S7 Valve-Point + POZ
        r7 = ik.solve(self.c30, "T_S7", 30.0, "MW", valve_terms=VALVE_TERMS_30, poz_zones=POZ_ZONES_30, seed=0)
        self.assertTrue(r7.feasible)
        self.assertLess(r7.cost, 835.0)

        # S8 IEEE 57-bus
        r8 = ik.solve(self.c57, "T_S8", 140.0, "MVA", seed=0)
        self.assertTrue(r8.feasible)
        self.assertEqual(r8.total_over, 0.0)
        self.assertLessEqual(r8.nr_evals, 12)

    def test_06_predict_and_act_closed_loop_prevention(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = os.path.join(tmp, "pred.db")
            ln = LymphNodeServer(db_path=db_file, load_existing=False)
            ik = ImmuneKSolver(ln_server=ln)
            pd0 = self.c30["bus"][:, 2].copy()
            qd0 = self.c30["bus"][:, 3].copy()
            # Start from an initially safe dispatch near optimal 0.90x load and ramp up smoothly
            pg_curr = None
            preemptions = 0
            for t, scale in enumerate((0.88, 0.94, 1.00, 1.06, 1.12)):
                dec, rep = ik.predict_and_act(self.c30, pd0 * scale, qd0 * scale, pg_curr, scenario_id=f"T{t}", line_limit=30.0)
                pg_curr = rep.pg_full[np.array([i for i in range(6) if i != 0])]
                self.assertTrue(rep.feasible)
                if dec.intent == "AUTONOMOUS_PREEMPTIVE_REDISPATCH":
                    preemptions += 1
            stats = ln.vault.stats()
            self.assertGreaterEqual(stats["consciousness_events"], 5)
            ln.vault.close()

    def test_07_online_learning_layer_and_ai_levels(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = os.path.join(tmp, "learn.db")
            ln1 = LymphNodeServer(db_path=db_file, load_existing=False)
            ik1 = ImmuneKSolver(ln_server=ln1, use_learning=True)
            pd0 = self.c30["bus"][:, 2].copy()
            qd0 = self.c30["bus"][:, 3].copy()

            maes = []
            # Train across varied unseen scales & regional load shifts (where exact cosine memory misses)
            for ep, sc in enumerate((0.92, 0.98, 1.04, 1.10, 1.16, 1.06, 1.12, 1.18, 1.09, 1.14)):
                pd_v = pd0 * sc
                pd_v[4] += (ep % 3) * 2.5
                rep = ik1.solve(
                    self.c30, scenario_id=f"L_{ep}", line_limit=30.0,
                    limit_mode="MW", pd_override=pd_v, qd_override=qd0 * sc, seed=0,
                )
                self.assertTrue(rep.feasible)
                self.assertIn("ai_layers", rep.extra)
                self.assertIn("learning", rep.extra)
                self.assertEqual(len(rep.extra["ai_layers"]), 5)
                maes.append(rep.extra["learning"].policy_mae_mw)

            # Online RLS generalization error on late episodes must be significantly lower than initial episodes
            self.assertLess(np.mean(maes[-3:]), np.mean(maes[:3]))
            stats1 = ln1.vault.stats()
            self.assertGreaterEqual(stats1["rls_trained_samples"], 10)
            ln1.vault.close()

            # Verify RLS + LinUCB Bandit state persists cleanly into fresh LymphNodeServer session
            ln2 = LymphNodeServer(db_path=db_file, load_existing=True)
            ik2 = ImmuneKSolver(ln_server=ln2, use_learning=True)
            rep_new = ik2.solve(self.c30, scenario_id="L_reloaded", line_limit=30.0, load_scale=1.11, seed=0)
            self.assertTrue(rep_new.feasible)
            self.assertTrue(rep_new.extra["learning"].policy_used)
            self.assertGreaterEqual(rep_new.extra["learning"].rls_samples, 11)
            ln2.vault.close()

    def test_08_tissue_damage_healing_margin(self):
        from congestion import PAPER_COST
        from tissue_damage import heal
        cure, healed, tissue, ver = heal(self.c30, 30.0, coeffs=PAPER_COST, max_margin=0.05)
        # Healed dispatch is feasible against TRUE limits and never sheds load for a margin
        self.assertTrue(ver.feasible)
        self.assertEqual(healed.shed_mw, 0.0)
        # The infected line (12-13, idx 15) is graded as the most stressed tissue
        self.assertEqual(int(np.argmax(tissue.stress)), 15)
        # Healthy lines get no margin; margins never exceed the budget
        self.assertGreater(int(np.sum(tissue.margin < 1e-9)), 20)
        self.assertLessEqual(float(tissue.margin.max()), 0.05 + 1e-12)
        # Healing costs a little more than the pure cure, and survives +5% load growth
        self.assertGreaterEqual(ver.cost, cure.cost - 1e-6)
        grown = ThymusGate(self.c30, line_limit=30.0, coeffs=PAPER_COST, load_scale=1.05)
        self.assertLess(grown.verify(ver.pg_full[grown.ctrl_pos]).total_over, 1e-3)

    def test_09_adaptive_executor_anomaly_and_ai_fallback(self):
        from congestion import PAPER_COST
        from adaptive_executor import AdaptiveImmuneExecutor, RuleAdapter, LLMAdapter, DEFAULT_PARAMS

        class DeadRouter:  # AI offline -> must fall back to rules, never break the fast loop
            def chat_tier(self, *a, **k):
                raise RuntimeError("offline")

        ex = AdaptiveImmuneExecutor(30, LLMAdapter(DeadRouter()), 30.0, PAPER_COST)
        pd0, qd0 = self.c30["bus"][:, 2].copy(), self.c30["bus"][:, 3].copy()
        pg = None
        for t, sc in enumerate((0.90, 0.92, 0.94, 1.06)):  # last step = sudden +12% jump
            s = ex.step(self.c30, pd0 * sc, qd0 * sc, pg)
            pg = s.pg_full[1:]
            self.assertTrue(s.feasible_now)
        self.assertTrue(any(a.startswith("LOAD_JUMP") for a in s.anomalies))
        self.assertIn("rule-based", s.ai_note)
        self.assertGreater(ex.params.margin_budget, DEFAULT_PARAMS.margin_budget)  # adapted for next step
        self.assertGreaterEqual(ex.ai_calls, 1)

    def test_10_multi_provider_router_wiring(self):
        expected_cloud = {
            "openai", "anthropic", "xai_grok", "gemini", "groq", "cohere",
            "mistral", "ollama_cloud", "huggingface", "deepinfra", "featherless",
            "hyperbolic", "friendli", "arcee", "morphllm", "deepseek",
        }
        expected_local_omni = {
            "local_llm", "sfp_router", "omni_fast", "omni_free_web", "omni_coding", "omni_reasoning",
        }
        self.assertTrue(expected_cloud.issubset(REGISTRY.keys()))
        self.assertTrue(expected_local_omni.issubset(REGISTRY.keys()))

        chained = {p for chain in TIER_CHAINS.values() for p in chain}
        for pname in expected_cloud - {"deepseek"}:
            self.assertIn(pname, chained, f"{pname} missing from TIER_CHAINS")

        # Verify local & zero-token OmniRoute strictly precede paid cloud providers in every chain
        paid_cloud = expected_cloud - {"groq", "gemini", "cohere", "deepseek"}
        for tier_name, chain in TIER_CHAINS.items():
            local_end = max(chain.index(p) for p in chain if p in expected_local_omni)
            first_paid = min(chain.index(p) for p in chain if p in paid_cloud)
            self.assertLess(local_end, first_paid, f"{tier_name}: paid cloud precedes local/OmniRoute")

        router = LLMRouter()
        inv = router.configured_inventory()
        self.assertEqual(set(inv.keys()), set(REGISTRY.keys()))
        for pname, meta in inv.items():
            self.assertIn("configured", meta)
            self.assertIn("in_chains", meta)
            # Ensure no raw key secrets leak into inventory fields
            for val in meta.values():
                if isinstance(val, str):
                    self.assertFalse(val.startswith(("sk-", "gsk_", "AIza", "hf_")))

    def test_11_ablation_switches_default_on_and_regression_guard(self):
        import inspect
        from immune_cells import CD4HelperAgent
        from tissue_damage import heal
        from adaptive_executor import AdaptiveImmuneExecutor, RuleAdapter
        from congestion import PAPER_COST

        # 1. Verify every opt-out switch defaults to current ON behavior
        sig_solve = inspect.signature(ImmuneKSolver.solve).parameters
        for k in ("escalate", "use_recall", "use_qp", "use_swarm", "use_shed"):
            self.assertTrue(sig_solve[k].default, f"ImmuneKSolver.solve.{k} must default to True")

        sig_cd4 = inspect.signature(CD4HelperAgent.assemble_seeds).parameters
        self.assertTrue(sig_cd4["use_recall"].default)

        sig_heal = inspect.signature(heal).parameters
        self.assertFalse(sig_heal["uniform"].default)
        self.assertFalse(sig_heal["equal_headroom"].default)
        for k in ("use_recall", "use_qp", "use_swarm", "use_shed"):
            self.assertTrue(sig_heal[k].default, f"tissue_damage.heal.{k} must default to True")

        ex_def = AdaptiveImmuneExecutor(30)
        self.assertIsInstance(ex_def.adapter, RuleAdapter)
        self.assertTrue(ex_def.use_forecast)
        self.assertFalse(ex_def.use_hold)
        self.assertIsNotNone(ex_def.ln_server)
        self.assertTrue(ex_def.use_damage_margins)
        self.assertFalse(ex_def.equal_headroom_uniform)
        self.assertTrue(ex_def.use_recall)
        ex_no_adapt = AdaptiveImmuneExecutor(30, adapter=None)
        self.assertIsNone(ex_no_adapt.adapter)

        # 2. Regression guard (fresh-audit fixed solver):
        #    30-bus ($806.46/hr, 5 flows) and 57-bus ($42,023.28/hr, 13 flows)
        r30 = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            self.c30, "reg30", 30.0, "MW", coeffs=PAPER_COST, seed=0
        )
        self.assertTrue(r30.feasible)
        self.assertAlmostEqual(r30.cost, 806.46, places=2)
        self.assertEqual(r30.nr_evals, 5)

        c57_reg = load_case57()
        c57_reg["bus"][:, 12] = 0.93
        c57_reg["bus"][:, 11] = 1.07
        r57 = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            c57_reg, "reg57", 140.0, "MW", coeffs=c57_reg["coeffs"], seed=0
        )
        self.assertTrue(r57.feasible)
        self.assertAlmostEqual(r57.cost, 42023.28, places=2)
        self.assertEqual(r57.nr_evals, 13)

    def test_12_case118_case300_loaders_match_pandapower(self):
        import pandapower as pp
        import pandapower.networks as pn
        from loadflow_nr import load_case118, load_case300

        for name, loader, fn, ql in (
            ("case118", load_case118, pn.case118, True),
            ("case300", load_case300, pn.case300, False),
        ):
            c = loader()
            r = run_pf(c)
            self.assertTrue(r["converged"], f"{name} NR failed to converge")
            net = fn()
            pp.runpp(net, enforce_q_lims=ql, trafo_model="pi")
            pp_pf = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
            pp_pt = np.concatenate([net.res_line.p_to_mw.values, net.res_trafo.p_lv_mw.values])
            self.assertLess(float(np.max(np.abs(r["flows"]["Pf"] - pp_pf))), 0.1, f"{name} |dPf| >= 0.1 MW")
            self.assertLess(float(np.max(np.abs(r["flows"]["Pt"] - pp_pt))), 0.1, f"{name} |dPt| >= 0.1 MW")

    def test_13_fresh_powerflow_audit_matches_report(self):
        from immune_cells import ThymusGate
        from congestion import PAPER_COST

        r30 = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            self.c30, "audit30", 30.0, "MW", coeffs=PAPER_COST, seed=0
        )
        g30 = ThymusGate(self.c30, 30.0, "MW", coeffs=PAPER_COST)
        fv30 = g30.verify(r30.pg_full[g30.ctrl_pos])  # fresh PF, no v_init
        self.assertTrue(fv30.feasible)
        self.assertAlmostEqual(fv30.cost, r30.cost, places=4)
        self.assertIn(r30.extra.get("fresh_audit"), ("pass", "repaired"))

        c57 = load_case57()
        c57["bus"][:, 12] = 0.93
        c57["bus"][:, 11] = 1.07
        r57 = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
            c57, "audit57", 140.0, "MW", coeffs=c57["coeffs"], seed=0
        )
        g57 = ThymusGate(c57, 140.0, "MW", coeffs=c57["coeffs"])
        fv57 = g57.verify(r57.pg_full[g57.ctrl_pos])  # fresh PF, no v_init
        self.assertTrue(fv57.feasible)
        self.assertAlmostEqual(fv57.cost, r57.cost, places=4)
        self.assertIn(r57.extra.get("fresh_audit"), ("pass", "repaired"))

    def test_14_phase3_recall_persistence_default_no_hold_and_fresh_baseline_gate(self):
        import inspect
        import baseline_acopf
        from adaptive_executor import AdaptiveImmuneExecutor
        from congestion import PAPER_COST
        from immune_cells import ThymusGate

        # (b) Default executor has use_hold=False and creates one persistent vault
        sig_ex = inspect.signature(AdaptiveImmuneExecutor.__init__).parameters
        self.assertFalse(sig_ex["use_hold"].default)
        ex = AdaptiveImmuneExecutor(30, line_limit=30.0, coeffs=PAPER_COST)
        self.assertFalse(ex.use_hold)
        self.assertIsNotNone(ex.ln_server)

        # (a) Recall persists across steps in a trajectory & recalled dispatches are re-verified
        pd0 = self.c30["bus"][:, 2].copy()
        qd0 = self.c30["bus"][:, 3].copy()
        pg_cur = None
        step_hits = []
        for s_scale in (1.00, 1.005, 1.00, 1.00):
            res = ex.step(self.c30, pd0 * s_scale, qd0 * s_scale, pg_cur)
            self.assertTrue(res.feasible_now)
            g_chk = ThymusGate(self.c30, 30.0, "MW", coeffs=PAPER_COST, pd_override=pd0 * s_scale, qd_override=qd0 * s_scale)
            v_chk = g_chk.verify(res.pg_full[g_chk.ctrl_pos])
            self.assertTrue(v_chk.feasible)
            pg_cur = res.pg_full[g_chk.ctrl_pos]
            step_hits.append(res.recall_hits)
        self.assertGreater(ex.ln_server.vault.hits, 0)
        self.assertGreater(sum(step_hits[1:]), 0)

        # Also check direct ImmuneKSolver memory_recall path runs ThymusGate verification (>= 2 NR evals)
        rep_mem = ImmuneKSolver(ex.ln_server, use_learning=False).solve(
            self.c30, "recall_ver", 30.0, "MW", coeffs=PAPER_COST, seed=0
        )
        self.assertTrue(rep_mem.feasible)
        self.assertGreaterEqual(rep_mem.nr_evals, 2)
        g_fin = ThymusGate(self.c30, 30.0, "MW", coeffs=PAPER_COST)
        v_fin = g_fin.verify(rep_mem.pg_full[g_fin.ctrl_pos])
        self.assertTrue(v_fin.feasible)
        self.assertAlmostEqual(v_fin.cost, rep_mem.cost, places=4)

        # (c) baseline_acopf proposed row checks independent fresh ThymusGate
        src = inspect.getsource(baseline_acopf.main)
        self.assertIn("g_ik = ThymusGate(", src)
        self.assertIn("v_ik = g_ik.verify(", src)
        self.assertIn('"gate_feasible": bool(v_ik.feasible)', src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
