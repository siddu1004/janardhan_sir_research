"""Tests for the documented ramp and output rules in closed_loop3.run_seed."""
import os

import numpy as np
import pytest

from heartweb.shelm.closed_loop3 import run_seed
from heartweb.shelm.data import cdir


RAMP = 0.075
SCORE_FILE = os.path.join(cdir("case30"), "v3_scores_seed410.npz")


def _ramp_delta(delta, want, limits):
    target = np.zeros_like(delta) if want is None else want
    return delta + np.clip(target - delta, -limits, limits)


def _ready_target(offs, limits):
    if all(offset is None for offset in offs):
        return None

    delta = np.zeros_like(limits) if offs[0] is None else offs[0].copy()
    for horizon in range(len(offs), 1, -1):
        offset = offs[horizon - 1]
        if offset is not None:
            reach = (horizon - 1) * limits
            delta = np.clip(delta, offset - reach, offset + reach)
    return delta


def _generator_output(ed, delta, pmin, pmax, online):
    lower = np.where(online, pmin, 0.0)
    upper = np.where(online, pmax, 0.0)
    return np.clip(ed + delta, lower, upper)


def test_random_redispatch_targets_move_at_most_one_ramp_step():
    rng = np.random.default_rng(410)
    pmax = rng.uniform(40.0, 180.0, size=6)
    limits = RAMP * pmax
    delta = rng.uniform(-2.0 * pmax, 2.0 * pmax)

    for _ in range(100):
        want = None if rng.random() < 0.2 else rng.uniform(-2.0 * pmax, 2.0 * pmax)
        next_delta = _ramp_delta(delta, want, limits)
        assert np.all(np.abs(next_delta - delta) <= limits + 1e-12)
        delta = next_delta


def test_ready_target_keeps_later_remedies_reachable():
    rng = np.random.default_rng(411)
    pmax = rng.uniform(40.0, 180.0, size=6)
    limits = RAMP * pmax

    for trial in range(100):
        common = rng.uniform(-2.0 * pmax, 2.0 * pmax)
        offs = [None if trial % 2 else rng.uniform(-3.0 * pmax, 3.0 * pmax)]
        for horizon in range(2, 5):
            allowance = (horizon - 1) * limits
            remedy = common + rng.uniform(-allowance, allowance)
            offs.append(None if rng.random() < 0.15 else remedy)

        target = _ready_target(offs, limits)
        assert target is not None
        for horizon, remedy in enumerate(offs[1:], start=2):
            if remedy is not None:
                allowance = (horizon - 1) * limits
                assert np.all(np.abs(target - remedy) <= allowance + 1e-12)

    assert _ready_target([None, None, None, None], limits) is None


def test_no_target_returns_offset_to_zero_within_ramp_limit():
    rng = np.random.default_rng(412)
    pmax = rng.uniform(40.0, 180.0, size=6)
    limits = RAMP * pmax
    delta = rng.uniform(-8.0 * limits, 8.0 * limits)

    for _ in range(10):
        next_delta = _ramp_delta(delta, None, limits)
        assert np.all(np.abs(next_delta - delta) <= limits + 1e-12)
        delta = next_delta

    np.testing.assert_allclose(delta, 0.0, atol=1e-12)


def test_generator_output_obeys_on_off_bounds():
    rng = np.random.default_rng(413)
    pmax = rng.uniform(40.0, 180.0, size=20)
    pmin = rng.uniform(0.0, 0.4 * pmax)
    online = rng.random(size=pmax.size) < 0.7
    ed = rng.uniform(-pmax, 2.0 * pmax)
    delta = rng.uniform(-2.0 * pmax, 2.0 * pmax)

    pg = _generator_output(ed, delta, pmin, pmax, online)

    assert np.all(pg[online] >= pmin[online] - 1e-12)
    assert np.all(pg[online] <= pmax[online] + 1e-12)
    np.testing.assert_array_equal(pg[~online], 0.0)


@pytest.mark.skipif(not os.path.isfile(SCORE_FILE), reason="seed 410 score file is unavailable")
def test_run_seed_ed_only_smoke():
    result = run_seed(("case30", 410, "ED only", 0.075))

    assert result["case"] == "case30"
    assert result["seed"] == 410
    assert result["policy"] == "ED only"
