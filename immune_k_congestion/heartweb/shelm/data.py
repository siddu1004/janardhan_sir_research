"""SHELM data layer: simulated grid days -> per-line causal features and time-to-event labels.

Dataset changes against body.py (stated in SHELM_V1.md):
  * Per-line thermal ratings instead of one 30 MW limit for every line. With 30 MW only 2-3 of 41
    lines ever congest, so "where" is trivial. Ratings come from a separate reference run
    (seed RATING_SEED, never used for training or testing): 99th-percentile flow x U(0.96, 1.10).
    Lines whose 99th-percentile flow is below 5 MW keep 30 MW. Physics is unchanged; only the limit moves.
  * 35 days per seed; the first WARMUP_DAYS are history for the heart's rhythm fit and are never scored.

Everything at step t uses data up to t only. Labels look ahead and are used only as targets.
"""
from __future__ import annotations

import os
import sys
from multiprocessing import Pool
from typing import Dict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from loadflow_nr import run_pf, PowerFlowError  # noqa: E402
from congestion import PAPER_COST  # noqa: E402
from heartweb.body import BodyConfig, simulate, economic_dispatch, STEPS_PER_DAY  # noqa: E402
from heartweb.heart import HeartForecaster, PulseChecker  # noqa: E402

CACHE = os.path.join(HERE, "cache")
H = 4                    # horizon: 4 x 15 min = 1 h
DAYS = 35
WARMUP_DAYS = 8
RATING_SEED = 999
QUIET = 8                # an episode onset needs 2 h with no overload on that line before it
MIN_LEN = 2              # and the overload must last >= 30 min (1-step blips are not episodes)

# feature channel names (per line, per step); all causal
CHANNELS = ("L_now", "L_heart", "dL", "L_bus_from", "L_bus_to", "sys_load", "vmin", "sigma_min",
            "topo_any", "line_out", "L_heart1", "L_heart2", "L_heart3")
# L_heart = heart forecast for t+H (1 h, the canonical heart); L_heart<h> = forecast for t+h (h x 15 min)


def _flows(sim):
    return np.maximum(np.abs(sim["Pf"]), np.abs(sim["Pt"]))


def cdir(case: str = "case30") -> str:
    return CACHE if case == "case30" else os.path.join(CACHE, case)


def ratings(case: str = "case30") -> np.ndarray:
    path = os.path.join(cdir(case), "ratings.npy")
    if os.path.exists(path):
        return np.load(path)
    os.makedirs(cdir(case), exist_ok=True)
    sim = simulate(BodyConfig(seed=RATING_SEED, days=DAYS, case=case), verbose=False)
    q = np.quantile(_flows(sim), 0.99, axis=0)
    u = np.random.default_rng(12345).uniform(0.96, 1.10, size=q.shape)
    r = np.where(q < 5.0, 30.0, q * u)
    np.save(path, r)
    return r


class LinePulse(PulseChecker):
    """PulseChecker that returns every line's flow (MW), not only the maximum loading."""

    def flows(self, pd, qd, line_out, gen_on):
        c, net = self._net(line_out, gen_on)
        online = c["gen"][:, 7] > 0
        pg = economic_dispatch(pd.sum() * (1 + self.loss_guess), self.coeffs, self.pmin, self.pmax, online)
        try:
            r = run_pf(c, pg=pg, pd_override=pd, qd_override=qd, net=net, V_init=self.V_prev)
        except PowerFlowError:
            return None
        self.V_prev = r["V"]
        on = np.where(c["branch"][:, 10] > 0)[0]
        out = np.zeros(len(line_out))
        out[on] = np.maximum(np.abs(r["flows"]["Pf"]), np.abs(r["flows"]["Pt"]))
        return out


def heart_line_forecast(sim, rating, start) -> np.ndarray:
    """L[t, l, h-1]: loading of line l at t+h (h = 1..H) forecast at t by the canonical heart
    (rhythm + drift, k = 0): one power flow per horizon."""
    Pd, Qd = sim["Pd"], sim["Qd"]
    T, nl = Pd.shape[0], rating.size
    fc = HeartForecaster(sim["areas"])
    pc = LinePulse(line_limit=30.0, loss_guess=sim["_config"].loss_guess, case_name=sim["_config"].case)
    out = np.full((T, nl, H), np.nan)
    for s in range(T):
        fc.observe(s, Pd, Qd)
        if s < start - 2 * STEPS_PER_DAY:
            continue
        rq = np.divide(Qd[s], Pd[s], out=np.zeros_like(Pd[s]), where=Pd[s] > 1e-9)
        for h in range(1, H + 1):
            pd_f = np.maximum(fc.predict(s, Pd, Qd, h), 0.0)
            f = pc.flows(pd_f, pd_f * rq, sim["line_out"][s], sim["gen_on"][s])
            out[s, :, h - 1] = 3.0 if f is None else f / rating   # no power-flow solution: maximum risk
    return out


def episodes(over: np.ndarray):
    """Qualifying onsets per line: (line, onset step, length)."""
    ev = []
    T, nl = over.shape
    for l in range(nl):
        x = over[:, l]
        t = 1
        while t < T:
            if x[t] and not x[t - 1]:
                n = 1
                while t + n < T and x[t + n]:
                    n += 1
                if t >= QUIET and not x[t - QUIET:t].any() and n >= MIN_LEN:
                    ev.append((l, t, n))
                t += n
            else:
                t += 1
    return np.array(ev, dtype=int).reshape(-1, 3)


def build(seed: int, case: str = "case30") -> Dict[str, np.ndarray]:
    path = os.path.join(cdir(case), f"seed{seed}.npz")
    if os.path.exists(path):
        return dict(np.load(path, allow_pickle=True))
    rating = ratings(case)
    sim = simulate(BodyConfig(seed=seed, days=DAYS, case=case), verbose=False)
    T = sim["Pd"].shape[0]
    start = WARMUP_DAYS * STEPS_PER_DAY
    L = _flows(sim) / rating
    L[sim["line_out"]] = 0.0
    over = L > 1.0
    Lh = heart_line_forecast(sim, rating, start)
    # bus-side context for each line: load at its end buses relative to that bus's mean so far
    Pd = sim["Pd"]
    cm = np.cumsum(Pd, 0) / np.arange(1, T + 1)[:, None]
    rel = Pd / np.maximum(cm, 1e-3)
    bf = np.searchsorted(sim["bus_ids"], sim["branch_from"])
    bt = np.searchsorted(sim["bus_ids"], sim["branch_to"])
    tot = Pd.sum(1)
    sys_load = tot / (np.cumsum(tot) / np.arange(1, T + 1))
    nl = L.shape[1]
    dL = np.vstack([np.zeros((1, nl)), np.diff(L, axis=0)])
    topo = (sim["line_out"].any(1) | (~sim["gen_on"]).any(1)).astype(float)
    Lh = np.nan_to_num(Lh, nan=0.0)
    X = np.stack([L, Lh[..., H - 1], dL, rel[:, bf], rel[:, bt],
                  np.repeat(sys_load[:, None], nl, 1), np.repeat(np.nan_to_num(sim["vmin"], nan=0.8)[:, None], nl, 1),
                  np.repeat(np.nan_to_num(sim["sigma_min"], nan=0.0)[:, None], nl, 1), np.repeat(topo[:, None], nl, 1),
                  sim["line_out"].astype(float), Lh[..., 0], Lh[..., 1], Lh[..., 2]], axis=-1).astype(np.float32)        # (T, nl, C)
    ev = episodes(over)
    y = np.zeros((T, nl), np.float32)          # onset in (t, t+H]
    tte = np.full((T, nl), -1, np.int16)       # steps to that onset (1..H), -1 otherwise
    for l, t0, _ in ev:
        for k in range(1, H + 1):
            if t0 - k >= 0:
                y[t0 - k, l] = 1.0
                tte[t0 - k, l] = k
    wind = np.zeros(T, bool)
    for e in sim["_events"]:
        if e.kind == "wind":
            wind[e.start:e.end + 1] = True
    d = dict(X=X, y=y, tte=tte, over=over, ev=ev, wind=wind, start=np.int64(start),
             line_out=sim["line_out"], seed=np.int64(seed))
    os.makedirs(cdir(case), exist_ok=True)
    np.savez_compressed(path, **d)
    return d


def build_many(seeds, procs: int = 4, case: str = "case30"):
    ratings(case)
    todo = [s for s in seeds if not os.path.exists(os.path.join(cdir(case), f"seed{s}.npz"))]
    if todo:
        with Pool(procs) as p:
            p.starmap(build, [(s, case) for s in todo])
    return {s: build(s, case) for s in seeds}


if __name__ == "__main__":
    import time
    t = time.time()
    d = build(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
    print("s", time.time() - t, d["X"].shape, "episodes", len(d["ev"]), "lines", np.unique(d["ev"][:, 0]).size,
          "pos steps", d["y"].sum())
