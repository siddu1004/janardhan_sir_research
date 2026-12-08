"""Tests for HeartWeb Part 1 (Heart): causality, Graph-Fourier basis, convergence, and stress spikes."""
import ast
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from heartweb.body import BodyConfig, STEPS_PER_DAY, grid_laplacian, simulate  # noqa: E402
from heartweb.heart_modes import (  # noqa: E402
    HeartConfig,
    HeartMonitor,
    build_graph_fourier_basis,
    compute_tau,
)
from loadflow_nr import load_case30  # noqa: E402


class TestHeart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = load_case30()
        cls.basis = build_graph_fourier_basis(cls.case)
        cls.nl = len(cls.case["branch"])
        cls.sim10 = simulate(BodyConfig(seed=0, days=10), verbose=False)
        cls.res10 = HeartMonitor(cls.basis, cls.nl).run_simulation(cls.sim10)

    def test_observer_only_no_immune_solver_reference(self):
        heart_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heart_modes.py")
        with open(heart_path, encoding="utf-8") as fh:
            src = fh.read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn("congestion", alias.name)
            elif isinstance(node, ast.ImportFrom):
                self.assertNotIn("congestion", node.module or "")
                for alias in node.names:
                    self.assertNotEqual(alias.name, "ImmuneKSolver")
            elif isinstance(node, ast.Name):
                self.assertNotEqual(node.id, "ImmuneKSolver")
            elif isinstance(node, ast.Attribute):
                self.assertNotEqual(node.attr, "ImmuneKSolver")

    def test_graph_fourier_basis_and_reconstruction(self):
        L = grid_laplacian(self.case)
        U = self.basis.U
        lam = self.basis.eigenvalues
        nb = len(self.case["bus"])

        self.assertEqual(U.shape, (nb, nb))
        self.assertEqual(lam.shape, (nb,))
        self.assertTrue(np.all(np.diff(lam) >= -1e-10))
        np.testing.assert_allclose(U.T @ U, np.eye(nb), atol=1e-11)
        np.testing.assert_allclose(U @ np.diag(lam) @ U.T, L, atol=1e-10)

        pd_vec = self.sim10["Pd"][42]
        modes_1d = self.basis.project(pd_vec)
        self.assertEqual(modes_1d.shape, (nb,))
        np.testing.assert_allclose(self.basis.reconstruct(modes_1d), pd_vec, atol=1e-11)

        pd_mat = self.sim10["Pd"][:50]
        modes_2d = self.basis.project(pd_mat)
        self.assertEqual(modes_2d.shape, (50, nb))
        np.testing.assert_allclose(self.basis.reconstruct(modes_2d), pd_mat, atol=1e-11)

    def test_strict_causality(self):
        T = 6 * STEPS_PER_DAY
        base_sim = {
            k: (v[:T].copy() if isinstance(v, np.ndarray) else v)
            for k, v in self.sim10.items()
        }
        base_res = HeartMonitor(self.basis, self.nl).run_simulation(base_sim)

        rng = np.random.default_rng(123)
        for cutoff in (0, 120, 450):
            pert_sim = {
                k: (v.copy() if isinstance(v, np.ndarray) else v)
                for k, v in base_sim.items()
            }
            pert_sim["Pd"][cutoff + 1 :] += rng.normal(25.0, 5.0, size=pert_sim["Pd"][cutoff + 1 :].shape)
            pert_sim["loading"][cutoff + 1 :] += rng.uniform(0.2, 0.8, size=pert_sim["loading"][cutoff + 1 :].shape)
            pert_sim["sigma_min"][cutoff + 1 :] = 0.05
            pert_sim["Va"][cutoff + 1 :] += 15.0

            pert_res = HeartMonitor(self.basis, self.nl).run_simulation(pert_sim)

            np.testing.assert_array_equal(pert_res.loading_hat[: cutoff + 1], base_res.loading_hat[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.loading_upper[: cutoff + 1], base_res.loading_upper[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.loading_band[: cutoff + 1], base_res.loading_band[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.risk[: cutoff + 1], base_res.risk[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.tau[: cutoff + 1], base_res.tau[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.confidence[: cutoff + 1], base_res.confidence[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.arrhythmia[: cutoff + 1], base_res.arrhythmia[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.voltage_stress[: cutoff + 1], base_res.voltage_stress[: cutoff + 1])
            np.testing.assert_array_equal(pert_res.angle_spread[: cutoff + 1], base_res.angle_spread[: cutoff + 1])
            np.testing.assert_array_equal(
                pert_res.pd_rhythm_prior[: cutoff + 1], base_res.pd_rhythm_prior[: cutoff + 1]
            )

    def test_shapes_finiteness_and_nan_resilience(self):
        T = 10 * STEPS_PER_DAY
        H = HeartConfig().horizon
        res = self.res10
        self.assertEqual(res.loading_hat.shape, (T, H, self.nl))
        self.assertEqual(res.loading_upper.shape, (T, H, self.nl))
        self.assertEqual(res.loading_band.shape, (T, H, self.nl))
        self.assertEqual(res.pd_rhythm_prior.shape, (T, self.basis.n_bus))
        for arr in (
            res.loading_hat,
            res.loading_upper,
            res.loading_band,
            res.risk,
            res.confidence,
            res.arrhythmia,
            res.voltage_stress,
            res.angle_spread,
            res.pd_rhythm_prior,
        ):
            self.assertTrue(np.all(np.isfinite(arr)))

        self.assertTrue(np.all((res.confidence >= 0.0) & (res.confidence <= 1.0)))
        self.assertTrue(np.all((res.tau >= 0) & (res.tau <= H)))
        self.assertTrue(np.all(res.loading_upper >= res.loading_hat - 1e-12))
        expected_spread = np.max(self.sim10["Va"], axis=1) - np.min(self.sim10["Va"], axis=1)
        np.testing.assert_allclose(res.angle_spread, expected_spread, atol=1e-12)

        # Verify tau helper convention
        u = np.full((H, self.nl), 0.7)
        self.assertEqual(compute_tau(u, 1.0), 0)
        u[3, 5] = 1.02
        u[6, 5] = 1.05
        self.assertEqual(compute_tau(u, 1.0), 4)

        # Non-converged step (NaN sigma_min / loading) stays finite
        mon = HeartMonitor(self.basis, self.nl)
        mon.step(0.0, self.sim10["Pd"][0], self.sim10["loading"][0], float(self.sim10["sigma_min"][0]), self.sim10["Va"][0])
        st_nan = mon.step(0.25, self.sim10["Pd"][1], np.full(self.nl, np.nan), np.nan, self.sim10["Va"][1])
        self.assertTrue(np.isfinite(st_nan.voltage_stress))
        self.assertGreater(st_nan.voltage_stress, 10.0)
        self.assertTrue(np.all(np.isfinite(st_nan.loading_hat)))

    def test_rhythm_learning_convergence_and_event_spikes(self):
        # 1. Pd rhythm prior RMSE drops from initial days (0..1) to days 7..9, and 2h loading RMSE drops below day 1
        pd_err = self.sim10["Pd"] - self.res10.pd_rhythm_prior
        rmse_day0 = float(np.sqrt(np.mean(pd_err[:STEPS_PER_DAY] ** 2)))
        rmse_d01 = float(np.sqrt(np.mean(pd_err[: 2 * STEPS_PER_DAY] ** 2)))
        rmse_late = float(np.sqrt(np.mean(pd_err[7 * STEPS_PER_DAY :] ** 2)))
        self.assertLess(rmse_late, rmse_day0)
        self.assertLess(rmse_late, rmse_d01)

        # Clean rhythm (no heatwave/spike): days 7..9 Pd rhythm prior RMSE beats day 1
        sim_clean = simulate(BodyConfig(seed=0, days=10, n_heatwave=0, n_spike=0), verbose=False)
        res_clean = HeartMonitor(self.basis, self.nl).run_simulation(sim_clean)
        err_clean = sim_clean["Pd"] - res_clean.pd_rhythm_prior
        self.assertLess(
            float(np.sqrt(np.mean(err_clean[7 * STEPS_PER_DAY :] ** 2))),
            float(np.sqrt(np.mean(err_clean[STEPS_PER_DAY : 2 * STEPS_PER_DAY] ** 2))),
        )

        # Multi-step loading forecast RMSE (h=8) improves from day 1 to days 7..9 even with events
        h_idx = 7
        h = 8
        pred_d1 = self.res10.loading_hat[STEPS_PER_DAY : 2 * STEPS_PER_DAY - h, h_idx]
        true_d1 = self.sim10["loading"][STEPS_PER_DAY + h : 2 * STEPS_PER_DAY]
        pred_late = self.res10.loading_hat[7 * STEPS_PER_DAY : -h, h_idx]
        true_late = self.sim10["loading"][7 * STEPS_PER_DAY + h :]
        self.assertLess(
            float(np.sqrt(np.mean((true_late - pred_late) ** 2))),
            float(np.sqrt(np.mean((true_d1 - pred_d1) ** 2))),
        )

        # 2. Voltage stress spikes during line_outage events relative to normal baseline
        outage_mask = self.sim10["line_out"].any(axis=1) & (np.arange(len(self.sim10["t_hours"])) >= 2 * STEPS_PER_DAY)
        normal_mask = (~self.sim10["congested"]) & (~self.sim10["line_out"].any(axis=1)) & (
            np.arange(len(self.sim10["t_hours"])) >= 2 * STEPS_PER_DAY
        )
        self.assertTrue(outage_mask.any())
        self.assertGreater(
            float(np.mean(self.res10.voltage_stress[outage_mask])),
            3.0 * max(float(np.median(self.res10.voltage_stress[normal_mask])), 0.1),
        )

        # 3. Arrhythmia spikes cleanly when an unexpected load spike hits after warmup
        mon = HeartMonitor(self.basis, self.nl)
        t_spike = 7 * STEPS_PER_DAY + 20
        normal_arr = []
        for t in range(t_spike):
            st = mon.step(
                float(self.sim10["t_hours"][t]),
                self.sim10["Pd"][t],
                self.sim10["loading"][t],
                float(self.sim10["sigma_min"][t]),
                self.sim10["Va"][t],
            )
            if t >= 6 * STEPS_PER_DAY:
                normal_arr.append(st.arrhythmia)
        pd_shock = self.sim10["Pd"][t_spike].copy()
        pd_shock[0] += 15.0  # +15 MW unexpected load shock
        st_shock = mon.step(
            float(self.sim10["t_hours"][t_spike]),
            pd_shock,
            self.sim10["loading"][t_spike],
            float(self.sim10["sigma_min"][t_spike]),
            self.sim10["Va"][t_spike],
        )
        self.assertGreater(st_shock.arrhythmia, 4.0 * float(np.median(normal_arr)))


if __name__ == "__main__":
    unittest.main()
