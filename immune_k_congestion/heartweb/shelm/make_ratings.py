"""Rebuild the committed per-line thermal ratings (heartweb/shelm/cache[/<case>]/ratings.npy).

The ratings were generated on 2026-12-08 (code of commit d51fa8c) from the reference run seed
RATING_SEED = 999 with synthetic load rhythms. Commit 13109db made every seed >= body.REAL_SEED0 (500)
use recorded England & Wales demand, which also catches seed 999, so data.ratings() run without the
cache would now give different ratings. make_ratings() switches that off for the reference run only
(BodyConfig.synthetic_only=True) and so reproduces the committed files exactly.

    python -m heartweb.shelm.make_ratings --out /tmp/ratings_check     # writes <out>/<case>/ratings.npy
    python -m heartweb.shelm.make_ratings --check                       # compare against the committed files

Never writes into the cache unless --out points there.

Verified bit-for-bit for case30, case57 and case118 with numpy 2.4.6 (requirements.txt) and default
OpenBLAS threading. The power flow uses dense np.linalg.solve, so another numpy/OpenBLAS build or
thread count can move the last bits (seen: max relative difference up to 1.8e-13, case57/case118);
d51fa8c's own code shows the same differences in those environments.
"""
from __future__ import annotations

import argparse
import os

import numpy as np

from heartweb.body import BodyConfig, simulate
from .data import RATING_SEED, DAYS, _flows, cdir


def make_ratings(case: str = "case30") -> np.ndarray:
    """99th-percentile line flow of the synthetic reference run x U(0.96, 1.10); 30 MW below 5 MW."""
    sim = simulate(BodyConfig(seed=RATING_SEED, days=DAYS, case=case, synthetic_only=True), verbose=False)
    q = np.quantile(_flows(sim), 0.99, axis=0)
    u = np.random.default_rng(12345).uniform(0.96, 1.10, size=q.shape)
    return np.where(q < 5.0, 30.0, q * u)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="case30,case57,case118")
    ap.add_argument("--out", help="directory for <case>/ratings.npy")
    ap.add_argument("--check", action="store_true", help="compare with the committed files")
    a = ap.parse_args()
    for case in a.cases.split(","):
        r = make_ratings(case)
        if a.out:
            d = os.path.join(a.out, case)
            os.makedirs(d, exist_ok=True)
            np.save(os.path.join(d, "ratings.npy"), r)
        if a.check:
            ref = np.load(os.path.join(cdir(case), "ratings.npy"))
            rel = float(np.max(np.abs(r - ref) / np.abs(ref)))
            print(f"{case}: bitwise={np.array_equal(r, ref)} max_rel_diff={rel:.3g}")


if __name__ == "__main__":
    main()
