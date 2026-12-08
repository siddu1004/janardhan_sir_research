"""
HeartWeb Part 1 evaluation: does the heart warn of congestion at least 1 hour ahead, more often than
simple baselines, at the same false-alarm rate?

Protocol (fixed before looking at test results):
  - Bodies: 30 days, 15-min steps (heartweb.body). Days 0-7 are warm-up; warnings are scored on days 7-30.
  - Every method scores step s with the max line loading predicted for s+4 (1 h) from a power flow at its
    forecast load raised by +1 sigma of its own past 1-h errors (heartweb.heart.run_forecaster).
  - Alarm at s: score[s] > threshold.
  - Episode: a run of >= 2 congested steps (>= 30 min, `congested_persistent`) with no congestion in the
    2 h before its onset e (a re-start after a short dip is not new and would be trivial to "warn").
    Warned 1 h ahead: an alarm at some s in {e-6, e-5, e-4} (1 to 1.5 h before onset).
    Lead time of a warned episode: e minus the first step of the alarm run that covers that hit.
  - False alarm time: alarm steps s with no congestion anywhere in s+1..s+8 (2 h), in hours per day.
    (Counting alarm runs instead would reward alarms that stay on all afternoon.)
  - Threshold per method: the lowest threshold whose pooled false-alarm time on CALIBRATION seeds
    (100-104) is <= 1 h per day. Then measured on TEST seeds (10-29). Seeds 0-1 were used to pick the
    number of harmonics, so they are in neither set.
  - Paired two-sided Wilcoxon over test seeds on the per-seed share of episodes warned 1 h ahead.
  - Run 2 (added after Run 1): each method also picks its band width k on the calibration seeds; it is
    measured on fresh seeds 30-49. Both runs are reported.

Usage: python -m heartweb.run_heart [--workers 6]
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from typing import Dict, List, Tuple

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from heartweb.body import STEPS_PER_DAY, BodyConfig, simulate  # noqa: E402
from heartweb.heart import (HORIZON, HeartForecaster, KalmanForecaster, PersistenceForecaster,  # noqa: E402
                            SeasonalForecaster, run_forecaster, score)

CALIB_SEEDS = list(range(100, 105))
TEST_SEEDS = list(range(10, 30))
WARM_DAYS = 7
FA_PER_DAY = 1.0
HIT_WINDOW = (6, 4)          # alarm at e-6 .. e-4
TRUE_WINDOW = 8              # an alarm at s is justified by congestion in s+1 .. s+8
CLEAR = 8                    # a new episode needs 2 h without any congestion before its onset
METHODS = {
    "Heart (rhythm + drift)": lambda a: HeartForecaster(a),
    "Heart, no drift": lambda a: HeartForecaster(a, use_drift=False),
    "Seasonal naive": lambda a: SeasonalForecaster(a),
    "Kalman (Paper 1)": lambda a: KalmanForecaster(a),
    "Persistence (loading now)": lambda a: PersistenceForecaster(a),
}
DATA = os.path.join(HERE, "data")
RES = os.path.join(HERE, "results")


# --------------------------------------------------------------------------- scoring

def onsets(cp: np.ndarray, congested: np.ndarray, lo: int, hi: int) -> np.ndarray:
    """New episodes only: start of a >= 30 min congestion run with no congestion in the CLEAR steps before.
    A re-start after a short dip is not a new episode: 'loading now' would 'warn' it trivially."""
    e = np.where(cp[1:] & ~cp[:-1])[0] + 1
    e = e[(e >= max(lo, CLEAR)) & (e < hi)]
    return np.array([x for x in e if not congested[x - CLEAR:x].any()], dtype=int)


def alarm_runs(alarm: np.ndarray) -> List[Tuple[int, int]]:
    runs, start = [], None
    for t in range(len(alarm) + 1):
        a = t < len(alarm) and alarm[t]
        if a and start is None:
            start = t
        if not a and start is not None:
            runs.append((start, t))
            start = None
    return runs


def evaluate(sc: np.ndarray, congested: np.ndarray, cp: np.ndarray, start: int, thr: float) -> Dict:
    T = len(sc)
    end = T - HORIZON
    alarm = np.zeros(T, bool)
    alarm[start:end] = np.nan_to_num(sc[start:end], nan=-np.inf) > thr
    eps = onsets(cp, congested, start + HIT_WINDOW[0], end + HORIZON)
    hits, leads = 0, []
    for e in eps:
        win = [s for s in range(e - HIT_WINDOW[0], e - HIT_WINDOW[1] + 1) if alarm[s]]
        if win:
            hits += 1
            s = win[-1]
            while s - 1 >= start and alarm[s - 1]:
                s -= 1
            leads.append((e - s) * 15 / 60)
    justified = np.array([congested[s + 1:min(T, s + 1 + TRUE_WINDOW)].any() for s in range(T)])
    fa_steps = int((alarm & ~justified).sum())
    fa_runs = sum(not justified[a:b].any() for a, b in alarm_runs(alarm))
    days = (end - start) / STEPS_PER_DAY
    return {"episodes": len(eps), "hits": hits, "fa": fa_steps * 15 / 60, "fa_runs": fa_runs,
            "days": days, "leads": leads, "alarm_steps": int(alarm.sum())}


# --------------------------------------------------------------------------- one seed

def run_seed(seed: int) -> str:
    path = os.path.join(DATA, f"heart_s{seed}.npz")
    if os.path.exists(path):
        return path
    t0 = time.perf_counter()
    sim = simulate(BodyConfig(seed=seed), verbose=False)
    start = WARM_DAYS * STEPS_PER_DAY
    out = {"congested": sim["congested"], "cp": sim["congested_persistent"], "start": start}
    for i, (name, make) in enumerate(METHODS.items()):
        res = run_forecaster(sim, make(sim["areas"]), start)
        out[f"m{i}_mean"], out[f"m{i}_up"] = res["mean"], res["up"]
        out[f"m{i}_err"] = res["area_err"]
    os.makedirs(DATA, exist_ok=True)
    np.savez_compressed(path, **out)
    print(f"seed {seed}: {time.perf_counter() - t0:.0f} s", flush=True)
    return path


def load(seed: int) -> Dict:
    d = np.load(os.path.join(DATA, f"heart_s{seed}.npz"))
    return {k: d[k] for k in d.files}


_CACHE: Dict[int, Dict] = {}


def cached(seed: int) -> Dict:
    if seed not in _CACHE:
        _CACHE[seed] = load(seed)
    return _CACHE[seed]


def method_scores(d: Dict, i: int, k: float = 1.0) -> np.ndarray:
    return score({"mean": d[f"m{i}_mean"], "up": d[f"m{i}_up"]}, k)


def pooled(seeds: List[int], i: int, thr: float, k: float = 1.0) -> Dict:
    tot = {"episodes": 0, "hits": 0, "fa": 0.0, "days": 0.0, "leads": [], "per_seed": []}
    for s in seeds:
        d = cached(s)
        r = evaluate(method_scores(d, i, k), d["congested"], d["cp"], int(d["start"]), thr)
        for key in ("episodes", "hits", "fa", "days"):
            tot[key] += r[key]
        tot["leads"] += r["leads"]
        tot["per_seed"].append(r["hits"] / max(r["episodes"], 1))
    return tot


GRID = np.round(np.arange(0.80, 1.40001, 0.0025), 4)


def calibrate(i: int, k: float) -> Tuple[float, float]:
    """Lowest threshold whose pooled false-alarm time on the calibration seeds is within budget."""
    for thr in GRID:
        r = pooled(CALIB_SEEDS, i, thr, k)
        if r["fa"] / r["days"] <= FA_PER_DAY:
            return float(thr), r["hits"] / max(r["episodes"], 1)
    return float(GRID[-1]), 0.0


# --------------------------------------------------------------------------- report

def run_section(title: str, seeds: List[int], k_grid: List[float], note: str, png: str) -> List[str]:
    from scipy.stats import wilcoxon
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = list(METHODS)
    chosen = {}
    for i, n in enumerate(names):
        best = max(((k,) + calibrate(i, k) for k in k_grid), key=lambda x: x[2])   # (k, thr, calib share)
        chosen[n] = best
    res = {n: pooled(seeds, i, chosen[n][1], chosen[n][0]) for i, n in enumerate(names)}
    heart = names[0]
    lines = [f"## {title}", "", note, "",
             "| Method | k | Threshold | Episodes warned 1 h ahead | Share | False-alarm h / day | Median lead (h) | "
             "1-h area load error, RMSE % (res / ind / com) | Heart better / worse (seeds) | p |",
             "|---|---:|---:|---:|---:|---:|---:|---|---:|---:|"]
    for i, n in enumerate(names):
        k, thr, _ = chosen[n]
        tot = res[n]
        err = np.concatenate([cached(s)[f"m{i}_err"][int(cached(s)["start"]) + HORIZON:] for s in seeds])
        err = err[~np.isnan(err).any(axis=1)]
        rmse = 100 * np.sqrt((err ** 2).mean(axis=0))
        lead = np.median(tot["leads"]) if tot["leads"] else float("nan")
        if n == heart:
            cmp_, p = "-", "-"
        else:
            a, b = np.array(res[heart]["per_seed"]), np.array(tot["per_seed"])
            cmp_ = f"{int((a > b + 1e-12).sum())} / {int((a < b - 1e-12).sum())}"
            try:
                p = f"{wilcoxon(a, b).pvalue:.3g}"
            except ValueError:
                p = "all tied"
        lines.append(f"| {n} | {k:g} | {thr:.4f} | {tot['hits']}/{tot['episodes']} | "
                     f"{tot['hits'] / max(tot['episodes'], 1):.1%} | {tot['fa'] / tot['days']:.2f} | {lead:.2f} | "
                     f"{rmse[0]:.2f} / {rmse[1]:.2f} / {rmse[2]:.2f} | {cmp_} | {p} |")
    lines += ["", "Per-seed share warned:", "",
              "| Method | " + " | ".join(str(s) for s in seeds) + " |", "|---|" + "---:|" * len(seeds)]
    for n in names:
        lines.append(f"| {n} | " + " | ".join(f"{v:.2f}" for v in res[n]["per_seed"]) + " |")

    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for i, n in enumerate(names):
        xs, ys = [], []
        for t in np.round(np.arange(0.85, 1.30001, 0.01), 3):
            r = pooled(seeds, i, t, chosen[n][0])
            xs.append(r["fa"] / r["days"])
            ys.append(r["hits"] / max(r["episodes"], 1))
        ax.plot(xs, ys, marker=".", label=f"{n} (k={chosen[n][0]:g})", lw=2.2 if i == 0 else 1.2)
    ax.axvline(FA_PER_DAY, color="0.6", ls="--", lw=1)
    ax.set_xlabel("False-alarm hours per day")
    ax.set_ylabel("Share of episodes warned 1 h ahead")
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 1)
    ax.legend(fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(RES, png), dpi=150)
    plt.close(fig)
    lines += ["", f"![{title}]({png})", ""]
    return lines


def report() -> str:
    head = [
        "# HeartWeb Part 1 — the heart: 1-hour congestion warning (IEEE 30-bus, synthetic load rhythms)",
        "",
        "Score = max line loading 1 h ahead, from a power flow at the method's forecast load raised by k standard "
        "deviations of its own past 1-h errors. Thresholds (and in Run 2 also k) are chosen on calibration seeds "
        f"{CALIB_SEEDS[0]}-{CALIB_SEEDS[-1]} at <= {FA_PER_DAY:g} h of false alarm per day. Episode = >= 30 min of "
        "congestion after >= 2 h without any; warned = alarm 1 to 1.5 h before onset. 23 scored days per body. "
        "Paired two-sided Wilcoxon over seeds on the share of episodes warned.",
        "",
    ]
    run1 = run_section(
        "Run 1 (pre-declared): k = 1 for every method, test seeds 10-29", TEST_SEEDS, [1.0],
        "This was the protocol fixed before any test result was seen.", "heart_part1_run1.png")
    run2 = run_section(
        "Run 2 (after Run 1): k chosen per method on calibration seeds, fresh test seeds 30-49", CONFIRM_SEEDS,
        K_GRID,
        "Run 1 showed that the +1 sigma band hurts the heart (its error sigma is small except around events, "
        "so the band mostly adds noise). Each method now picks its own k from "
        f"{K_GRID} and its threshold on the calibration seeds only; the result is measured on seeds never "
        "used before.", "heart_part1_run2.png")
    text = "\n".join(head + run1 + run2) + "\n"
    with open(os.path.join(RES, "heart_part1.md"), "w", encoding="utf-8") as f:
        f.write(text)
    return text


CONFIRM_SEEDS = list(range(30, 50))
K_GRID = [0.0, 1.0, 2.0, 3.0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    if not a.report_only:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            list(pool.map(run_seed, CALIB_SEEDS + TEST_SEEDS + CONFIRM_SEEDS))
    print(report())


if __name__ == "__main__":
    main()
