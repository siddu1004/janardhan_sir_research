"""Tests for closed-loop Run 3 (heartweb/shelm/closed_loop3.py): ramp limits and early-dispatch rules.

`ready` and `ed_at` are closures inside `run_seed`, so the rules they implement are restated here and
tested as stated in the code; the smoke test runs `run_seed` itself when the cached scores exist.
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from heartweb.shelm import closed_loop3 as C  # noqa: E402

RNG = np.random.default_rng(0)


def ramp_step(delta, want, R, on):
    """One 15-min step of the offset, as in run_seed: move toward the target by at most R."""
    step = np.clip((0.0 if want is None else want) - delta, -R, R)
    return np.where(on, delta + step, 0.0)


def dispatch(ped, delta, pmin, pmax, on):
    """Set-points actually sent, as in run_seed."""
    return np.clip(ped + delta, np.where(on, pmin, 0), np.where(on, pmax, 0))


def ready(offs, R):
    """Early-dispatch target, same rule as the closure in run_seed."""
    if all(o is None for o in offs):
        return None
    d = np.zeros_like(R) if offs[0] is None else offs[0].copy()
    for h in range(len(offs), 1, -1):
        o = offs[h - 1]
        if o is not None:
            d = np.clip(d, o - (h - 1) * R, o + (h - 1) * R)
    return d


class TestRamp(unittest.TestCase):
    def setUp(self):
        self.ng = 6
        self.pmax = RNG.uniform(50, 400, self.ng)
        self.R = C.RAMP * self.pmax

    def test_step_never_exceeds_ramp(self):
        delta = np.zeros(self.ng)
        on = np.ones(self.ng, bool)
        for _ in range(500):
            want = RNG.normal(0, 100, self.ng)
            new = ramp_step(delta, want, self.R, on)
            self.assertTrue(np.all(np.abs(new - delta) <= self.R + 1e-9))
            delta = new

    def test_no_target_returns_to_zero(self):
        delta = RNG.normal(0, 80, self.ng)
        on = np.ones(self.ng, bool)
        for _ in range(200):
            new = ramp_step(delta, None, self.R, on)
            self.assertTrue(np.all(np.abs(new) <= np.abs(delta) + 1e-9))
            self.assertTrue(np.all(np.abs(new - delta) <= self.R + 1e-9))
            delta = new
        np.testing.assert_allclose(delta, 0.0, atol=1e-9)

    def test_offline_units_carry_no_offset(self):
        on = np.array([True, False] * (self.ng // 2))
        new = ramp_step(np.full(self.ng, 10.0), np.full(self.ng, 50.0), self.R, on)
        self.assertTrue(np.all(new[~on] == 0.0))

    def test_dispatch_bounds(self):
        pmin = 0.2 * self.pmax
        for _ in range(200):
            on = RNG.random(self.ng) > 0.3
            pg = dispatch(RNG.uniform(0, 1.2, self.ng) * self.pmax, RNG.normal(0, 200, self.ng),
                          pmin, self.pmax, on)
            self.assertTrue(np.all(pg[on] >= pmin[on] - 1e-9) and np.all(pg[on] <= self.pmax[on] + 1e-9))
            self.assertTrue(np.all(pg[~on] == 0.0))


class TestReady(unittest.TestCase):
    def setUp(self):
        self.R = np.full(4, 10.0)

    def test_no_remedy_gives_none(self):
        self.assertIsNone(ready([None] * C.H, self.R))

    def test_next_step_remedy_kept_when_nothing_later(self):
        o1 = np.array([5.0, -5.0, 0.0, 3.0])
        np.testing.assert_allclose(ready([o1] + [None] * (C.H - 1), self.R), o1)

    def test_nearest_later_remedy_always_reachable(self):
        for _ in range(300):
            offs = [None if RNG.random() < 0.3 else RNG.normal(0, 40, 4) for _ in range(C.H)]
            d = ready(offs, self.R)
            if d is None or offs[1] is None:
                continue
            self.assertTrue(np.all(np.abs(d - offs[1]) <= self.R + 1e-9))

    def test_all_later_remedies_reachable_when_compatible(self):
        # remedies close enough that their reachability intervals overlap: all must stay reachable
        for _ in range(300):
            base = RNG.normal(0, 40, 4)
            offs = [base + RNG.uniform(-1, 1, 4) * 0.5 * self.R for _ in range(C.H)]
            d = ready(offs, self.R)
            for h in range(2, C.H + 1):
                self.assertTrue(np.all(np.abs(d - offs[h - 1]) <= (h - 1) * self.R + 1e-9))

    def test_far_remedy_pulls_start_by_minimum_needed(self):
        far = np.full(4, 100.0)
        d = ready([None] * (C.H - 1) + [far], self.R)
        np.testing.assert_allclose(d, far - (C.H - 1) * self.R)


class TestRunSeedSmoke(unittest.TestCase):
    def test_ed_only_case30(self):
        f = os.path.join(C.cdir("case30"), "v3_scores_seed410.npz")
        if not os.path.exists(f):
            self.skipTest("cached scores missing (gitignored); generate them first")
        r = C.run_seed(("case30", 410, "ED only", C.RAMP))
        self.assertGreaterEqual(r["overload_MWh"], 0.0)
        self.assertEqual(r["presentations_per_day"], 0.0)
        self.assertEqual(r["ramp_MW_per_day"], 0.0)


if __name__ == "__main__":
    unittest.main()
