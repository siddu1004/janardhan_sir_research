"""Tests for HeartWeb Part 1 (the heart) and its warning scorer."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from heartweb.body import STEPS_PER_DAY, BodyConfig, simulate  # noqa: E402
from heartweb.heart import (HORIZON, NB, HeartForecaster, PulseChecker, SeasonalForecaster,  # noqa: E402
                            area_totals, day_type, rhythm_design)
from heartweb.run_heart import evaluate, onsets  # noqa: E402

D = STEPS_PER_DAY


class TestHeart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = simulate(BodyConfig(seed=0, days=9), verbose=False)

    def test_design_blocks_follow_calendar(self):
        X = rhythm_design(np.array([0, 5 * D]))          # day 0 weekday, day 5 weekend
        self.assertEqual(day_type(0), 0)
        self.assertEqual(day_type(5 * D), 1)
        self.assertTrue(np.all(X[0, NB:2 * NB] == 0) and X[0, 0] == 1)
        self.assertTrue(np.all(X[1, :NB] == 0) and X[1, NB] == 1)

    def test_learns_a_pure_rhythm(self):
        T = 10 * D
        t = np.arange(T)
        load = 10 * (1 + 0.3 * np.sin(2 * np.pi * t / D) + 0.1 * np.cos(4 * np.pi * t / D))
        Pd = np.stack([load, 2 * load], axis=1)
        areas = np.array([0, 0])
        fc = HeartForecaster(areas, n_areas=1)
        s = 9 * D + 17
        pred = fc.predict(s, Pd, Pd, HORIZON)
        np.testing.assert_allclose(pred, Pd[s + HORIZON], rtol=1e-3)

    def test_never_uses_the_future(self):
        Pd, Qd, ar = self.sim["Pd"], self.sim["Qd"], self.sim["areas"]
        s = 8 * D + 30
        a = HeartForecaster(ar).predict(s, Pd, Qd)
        Pd2 = Pd.copy()
        Pd2[s + 1:] *= 3.0                                  # change everything after s
        b = HeartForecaster(ar).predict(s, Pd2, Qd)
        np.testing.assert_array_equal(a, b)
        np.testing.assert_array_equal(SeasonalForecaster(ar).predict(s, Pd, Qd),
                                      SeasonalForecaster(ar).predict(s, Pd2, Qd))

    def test_pulse_check_reproduces_the_body(self):
        pc = PulseChecker()
        for s in (3 * D + 70, 8 * D + 72):
            pd, qd = self.sim["Pd"][s], self.sim["Qd"][s]
            got = pc.max_loading(pd, qd, self.sim["line_out"][s], self.sim["gen_on"][s])
            self.assertAlmostEqual(got, self.sim["max_loading"][s], places=6)

    def test_area_totals(self):
        A = area_totals(self.sim["Pd"][:5], self.sim["areas"])
        np.testing.assert_allclose(A.sum(axis=1), self.sim["Pd"][:5].sum(axis=1))


class TestScorer(unittest.TestCase):
    def setUp(self):
        T = 200
        self.cong = np.zeros(T, bool)
        self.cong[100:104] = True            # new episode at 100
        self.cong[110:113] = True            # re-start after a short dip: not new
        self.cp = self.cong.copy()

    def test_only_new_episodes_count(self):
        np.testing.assert_array_equal(onsets(self.cp, self.cong, 0, 200), [100])

    def test_hit_window_and_false_alarm_hours(self):
        sc = np.zeros(200)
        sc[95] = 2.0                         # e-5: inside the 1 to 1.5 h window
        sc[20:24] = 2.0                      # 4 steps with nothing in the next 2 h: 1 false-alarm hour
        r = evaluate(sc, self.cong, self.cp, 10, 1.0)
        self.assertEqual((r["hits"], r["episodes"]), (1, 1))
        self.assertAlmostEqual(r["fa"], 1.0)
        sc2 = np.zeros(200)
        sc2[98] = 2.0                        # e-2: too late for a 1 h warning
        self.assertEqual(evaluate(sc2, self.cong, self.cp, 10, 1.0)["hits"], 0)


if __name__ == "__main__":
    unittest.main()
