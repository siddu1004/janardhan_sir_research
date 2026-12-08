"""Tests for HeartWeb Part 2 (Web: holographic memory & antigen packets)."""
import os
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from heartweb.body import BodyConfig, simulate  # noqa: E402
from heartweb.web import (  # noqa: E402
    DIM,
    HolographicWeb,
    _cosine,
    bind,
    build_graph_basis,
    build_step_packet,
    evaluate_seed,
    make_unitary_key,
    unbind,
)


class TestWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.basis = build_graph_basis(dim=DIM)
        cls.sim = simulate(BodyConfig(seed=0, days=30), verbose=False)

    def test_unitary_bind_unbind_accuracy(self):
        rng = np.random.default_rng(42)
        for _ in range(10):
            a = rng.standard_normal(DIM)
            a /= np.linalg.norm(a)
            k = make_unitary_key(rng.standard_normal(8), dim=DIM, proj=self.basis.proj_ctx)
            rec = unbind(bind(a, k), k)
            self.assertGreater(_cosine(rec, a), 0.95)

    def test_persistence_weighted_write_suppresses_wind(self):
        web_pw = HolographicWeb(dim=DIM, use_persistence_weight=True)
        web_unw = HolographicWeb(dim=DIM, use_persistence_weight=False)
        self.assertLess(web_pw.compute_write_weight(1), 0.25 * web_pw.compute_write_weight(6))
        for ev in self.sim["_events"]:
            dur = max(1, ev.end - ev.start)
            obs_t = min(ev.end - 1, ev.start + min(dur - 1, 2))
            pkt = build_step_packet(self.sim, obs_t, self.basis, persist_steps=min(dur, 4))
            web_pw.write(pkt, ev.kind, duration_steps=dur, is_real=ev.real)
            web_unw.write(pkt, ev.kind, duration_steps=dur, is_real=ev.real)
        self.assertGreater(web_pw.real_energy_fraction(), web_unw.real_energy_fraction())
        self.assertGreater(web_pw.real_energy_fraction(), 0.70)

    def test_repeat_event_recall_accuracy(self):
        res = evaluate_seed(seed=0, days=30, use_persistence_weight=True, basis=self.basis)
        self.assertGreaterEqual(res["acc_all"], 0.75)
        self.assertGreaterEqual(res["auroc_real_vs_wind"], 0.90)
        self.assertGreaterEqual(res["real_trace_energy_frac"], 0.85)

        # Cross-seed held-out check across full 30-day trajectories (all real classes covered)
        from heartweb.web import _eval_packets
        web = HolographicWeb(dim=DIM, use_persistence_weight=True)
        for tr_sd in (1, 2, 3):
            s_tr = simulate(BodyConfig(seed=tr_sd, days=30), verbose=False)
            for ev, pkt in _eval_packets(s_tr, s_tr["_events"], self.basis):
                web.write(pkt, ev.kind, duration_steps=max(1, ev.end - ev.start), is_real=ev.real)
        hits, total = 0, 0
        for te_sd in (0, 4):
            s_te = self.sim if te_sd == 0 else simulate(BodyConfig(seed=te_sd, days=30), verbose=False)
            for ev, pkt in _eval_packets(s_te, s_te["_events"], self.basis):
                if ev.real:
                    total += 1
                    hits += int(web.query(pkt).kind == ev.kind)
        self.assertGreaterEqual(hits / total, 0.70)

    def test_zero_extra_power_flows(self):
        with patch("loadflow_nr.run_pf", side_effect=AssertionError("web must not call run_pf")):
            pkt = build_step_packet(self.sim, 200, self.basis)
            self.assertEqual(pkt.pep_vec.shape, (DIM,))
            self.assertEqual(pkt.ctx_key.shape, (DIM,))
            self.assertTrue(np.all(np.isfinite(pkt.pep_vec)))


if __name__ == "__main__":
    unittest.main()
