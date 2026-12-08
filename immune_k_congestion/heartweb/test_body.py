"""Tests for HeartWeb Part 0 (the body simulator)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from heartweb.body import (AREA_TYPES, STEPS_PER_DAY, BodyConfig, area_shape, economic_dispatch,  # noqa: E402
                           find_areas, simulate)
from congestion import PAPER_COST  # noqa: E402
from loadflow_nr import load_case30  # noqa: E402


class TestBody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = simulate(BodyConfig(seed=0, days=7), verbose=False)

    def test_reproducible(self):
        again = simulate(BodyConfig(seed=0, days=7), verbose=False)
        np.testing.assert_array_equal(self.sim["Pd"], again["Pd"])
        np.testing.assert_array_equal(self.sim["loading"], again["loading"])

    def test_three_areas_cover_all_buses(self):
        areas = find_areas(load_case30(), 3)
        self.assertEqual(sorted(set(areas.tolist())), [0, 1, 2])
        self.assertEqual(len(areas), 30)

    def test_area_shapes_peak_at_one_and_differ(self):
        h = np.arange(0, 24, 0.25)
        wd = np.zeros_like(h, bool)
        shapes = {k: area_shape(k, h, wd) for k in AREA_TYPES}
        for k, s in shapes.items():
            self.assertAlmostEqual(s.max(), 1.0, places=2, msg=k)
        self.assertGreater(h[np.argmax(shapes["residential"])], 17)          # evening peak
        self.assertTrue(9 <= h[np.argmax(shapes["commercial"])] <= 18)       # daytime peak

    def test_economic_dispatch_balances_and_respects_limits(self):
        c = load_case30()
        pmin, pmax = c["gen"][:, 9], c["gen"][:, 8]
        pg = economic_dispatch(200.0, PAPER_COST, pmin, pmax, np.ones(6, bool))
        self.assertAlmostEqual(pg.sum(), 200.0, places=3)
        self.assertTrue(np.all(pg <= pmax + 1e-9) and np.all(pg >= pmin - 1e-9))
        off = np.ones(6, bool)
        off[1] = False
        self.assertEqual(economic_dispatch(150.0, PAPER_COST, pmin, pmax, off)[1], 0.0)

    def test_every_power_flow_converged(self):
        self.assertEqual(int(self.sim["converged"].sum()), 7 * STEPS_PER_DAY)

    def test_labels_consistent(self):
        s = self.sim
        np.testing.assert_array_equal(s["congested"], s["max_loading"] > 1.0)
        self.assertTrue(np.all(s["congested"][s["congested_persistent"]]))

    def test_wind_is_one_step_and_not_real(self):
        for e in self.sim["_events"]:
            if e.kind == "wind":
                self.assertEqual(e.end - e.start, 1)
                self.assertFalse(e.real)
            else:
                self.assertTrue(e.real)

    def test_no_midnight_jump(self):
        m = self.sim["area_mult"]
        step = np.abs(np.diff(m, axis=1))
        hr = self.sim["hour"][1:]
        midnight = np.where(hr == 0)[0]
        night = np.where((hr > 0) & (hr < 4))[0]
        self.assertLessEqual(step[:, midnight].max(), step[:, night].max() + 0.02)


if __name__ == "__main__":
    unittest.main()
