"""
HeartWeb Part 1 — the heart: says WHEN to worry, one hour ahead.

Biology -> grid
  heartbeat               -> each area's daily load rhythm, learned as Fourier harmonics (24 h, 12 h, 8 h ...)
  weekday / weekend beat  -> two rhythm sets per area, chosen by the calendar
  arrhythmia              -> the residual: how far the area sits off its own rhythm right now
  recovery to rhythm      -> the residual decays (factor phi per step) toward its last-24 h mean (weather, heat)
  pulse check             -> a power flow on the forecast load: will any line exceed its limit in 1 h?

The heart only observes (SPEC rule: observer first). It sees the condition database up to step s
(bus loads, which lines are out, which generators are on) and outputs a risk score for step s + H.

Forecasters (same interface, so the comparison is fair):
  HeartForecaster        rhythm + drift, per area, then split to buses by recent bus shares
  PersistenceForecaster  load at s+H = load at s   (equals a plain "loading now" threshold alarm)
  SeasonalForecaster     load at s+H = load at the same time on the last day of the same type
  KalmanForecaster       Paper 1's per-bus level+trend Kalman tracker (predictive_cortex.LoadKalmanTracker)

Every forecaster gets the same uncertainty band: the per-area standard deviation of its own past
H-step log errors (only errors already observed at s are used). The score is the max line loading
from a power flow at the forecast load raised by k standard deviations.
"""
from __future__ import annotations

import os
import sys
from typing import Dict, Optional

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from loadflow_nr import load_case30, prepare_network, run_pf, PowerFlowError  # noqa: E402
from congestion import PAPER_COST, make_outage_case  # noqa: E402
from predictive_cortex import LoadKalmanTracker  # noqa: E402
from heartweb.body import STEPS_PER_DAY, economic_dispatch  # noqa: E402

HORIZON = 4                 # 4 x 15 min = 1 hour
N_HARM = 16                 # periods 24 h down to 1.5 h; chosen on seeds 0-1 (6 harmonics could not follow
                            # the plateau edges of industrial/commercial load), so tests use other seeds
FIT_DAYS = 14               # sliding window for the rhythm fit
MIN_FIT_DAYS = 7
RIDGE = 1e-3
NB = 1 + 2 * N_HARM         # columns per day-type block


# --------------------------------------------------------------------------- helpers

def area_totals(Pd: np.ndarray, areas: np.ndarray, n_areas: int = 3) -> np.ndarray:
    return np.stack([Pd[:, areas == a].sum(axis=1) for a in range(n_areas)], axis=1)


def day_type(step) -> np.ndarray:
    """1 = weekend (days 5, 6 of each week), 0 = weekday; calendar only."""
    return ((np.asarray(step) // STEPS_PER_DAY) % 7 >= 5).astype(int)


def rhythm_design(step) -> np.ndarray:
    """Columns: [weekday block | weekend block | trend]; each block = 1 + N_HARM cos/sin pairs."""
    step = np.atleast_1d(step)
    h = (step % STEPS_PER_DAY) / STEPS_PER_DAY * 2 * np.pi
    basis = [np.ones_like(h, dtype=float)]
    for k in range(1, N_HARM + 1):
        basis += [np.cos(k * h), np.sin(k * h)]
    B = np.stack(basis, axis=1)
    we = day_type(step)[:, None]
    trend = (step / STEPS_PER_DAY)[:, None]
    return np.hstack([B * (1 - we), B * we, trend])


# --------------------------------------------------------------------------- forecasters

class Forecaster:
    name = "base"

    def __init__(self, areas: np.ndarray):
        self.areas = areas

    def observe(self, s: int, Pd: np.ndarray, Qd: np.ndarray) -> None:
        """Called once per step with the data of step s."""

    def predict(self, s: int, Pd: np.ndarray, Qd: np.ndarray, h: int = HORIZON) -> np.ndarray:
        raise NotImplementedError


class PersistenceForecaster(Forecaster):
    name = "Persistence (loading now)"

    def predict(self, s, Pd, Qd, h=HORIZON):
        return Pd[s].copy()


class SeasonalForecaster(Forecaster):
    name = "Seasonal naive"

    def predict(self, s, Pd, Qd, h=HORIZON):
        tau = s + h
        typ = day_type(tau)
        m = 1
        while tau - m * STEPS_PER_DAY >= 0:
            if day_type(tau - m * STEPS_PER_DAY) == typ:
                return Pd[tau - m * STEPS_PER_DAY].copy()
            m += 1
        return Pd[s].copy()


class KalmanForecaster(Forecaster):
    name = "Kalman (Paper 1)"

    def __init__(self, areas):
        super().__init__(areas)
        self.kf = LoadKalmanTracker(n_bus=len(areas))

    def observe(self, s, Pd, Qd):
        self.kf.update(Pd[s], Qd[s])

    def predict(self, s, Pd, Qd, h=HORIZON):
        pd_f, _, _ = self.kf.predict_ahead(horizon=h, sigma_mult=0.0)
        return pd_f


class HeartForecaster(Forecaster):
    """Per-area Fourier rhythm (weekday + weekend) + trend, refit daily; residual drift correction."""
    name = "Heart (rhythm + drift)"

    def __init__(self, areas, n_areas: int = 3, use_drift: bool = True):
        super().__init__(areas)
        self.n_areas = n_areas
        self.use_drift = use_drift
        self.coef: Optional[np.ndarray] = None      # (2*NB + 1, n_areas)
        self.phi = np.full(n_areas, 0.9)
        self.fit_day = -1

    def _fit(self, s: int, logA: np.ndarray) -> None:
        idx = np.arange(max(0, s + 1 - FIT_DAYS * STEPS_PER_DAY), s + 1)
        X, Y = rhythm_design(idx), logA[idx]
        if day_type(idx).min() == day_type(idx).max():
            # only one day type seen: fit one shared rhythm, used for both
            Xs = np.hstack([X[:, :NB] + X[:, NB:2 * NB], X[:, -1:]])
            c = np.linalg.solve(Xs.T @ Xs + RIDGE * np.eye(Xs.shape[1]), Xs.T @ Y)
            self.coef = np.vstack([c[:NB], c[:NB], c[-1:]])
        else:
            self.coef = np.linalg.solve(X.T @ X + RIDGE * np.eye(X.shape[1]), X.T @ Y)
        r = Y - X @ self.coef
        a, b = r[:-1], r[1:]
        self.phi = np.clip((a * b).sum(0) / np.maximum((a * a).sum(0), 1e-12), 0.0, 0.995)

    def predict(self, s, Pd, Qd, h=HORIZON):
        A = area_totals(Pd[:s + 1], self.areas, self.n_areas)
        logA = np.log(np.maximum(A, 1e-6))
        day = s // STEPS_PER_DAY
        if day != self.fit_day and s + 1 >= MIN_FIT_DAYS * STEPS_PER_DAY:
            self._fit(s, logA)
            self.fit_day = day
        if self.coef is None:
            return Pd[s].copy()
        log_f = (rhythm_design(s + h) @ self.coef)[0]
        if self.use_drift:
            lo = max(0, s + 1 - STEPS_PER_DAY)
            r_hist = logA[lo:s + 1] - rhythm_design(np.arange(lo, s + 1)) @ self.coef
            m24 = r_hist.mean(0)
            log_f = log_f + m24 + self.phi ** h * (r_hist[-1] - m24)
        A_f = np.exp(log_f)
        # split to buses by the mean bus share over the last 4 steps
        lo = max(0, s - 3)
        share = np.zeros(Pd.shape[1])
        for a in range(self.n_areas):
            m = self.areas == a
            blk = Pd[lo:s + 1][:, m]
            share[m] = (blk / np.maximum(blk.sum(axis=1, keepdims=True), 1e-9)).mean(axis=0)
        return share * A_f[self.areas]


# --------------------------------------------------------------------------- pulse check (power flow)

class PulseChecker:
    """Economic dispatch + AC power flow on a forecast load, with the topology known at step s."""

    def __init__(self, line_limit: float = 30.0, loss_guess: float = 0.03, case_name: str = "case30"):
        from heartweb.body import grid_case
        self.case, self.coeffs, _ = grid_case(case_name)
        self.line_limit = line_limit
        self.loss_guess = loss_guess
        self.nets: Dict[tuple, tuple] = {}
        self.V_prev = None
        self.pmin, self.pmax = self.case["gen"][:, 9], self.case["gen"][:, 8]

    def _net(self, line_out: np.ndarray, gen_on: np.ndarray):
        key = (tuple(np.where(line_out)[0]), tuple(np.where(~gen_on)[0]))
        if key not in self.nets:
            c = make_outage_case(self.case, list(key[0])) if key[0] else self.case
            if key[1]:
                c = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in c.items()}
                c["gen"][list(key[1]), 7] = 0.0
            self.nets[key] = (c, prepare_network(c))
        return self.nets[key]

    def max_loading(self, pd, qd, line_out, gen_on) -> float:
        c, net = self._net(line_out, gen_on)
        online = c["gen"][:, 7] > 0
        pg = economic_dispatch(pd.sum() * (1 + self.loss_guess), self.coeffs, self.pmin, self.pmax, online)
        try:
            r = run_pf(c, pg=pg, pd_override=pd, qd_override=qd, net=net, V_init=self.V_prev)
        except PowerFlowError:
            return np.inf      # no solution at the forecast load: maximum risk
        self.V_prev = r["V"]
        fl = r["flows"]
        return float(np.maximum(np.abs(fl["Pf"]), np.abs(fl["Pt"])).max() / self.line_limit)


# --------------------------------------------------------------------------- run one forecaster over a body

def run_forecaster(sim: Dict, fc: Forecaster, start: int, k_sigma: float = 1.0,
                   h: int = HORIZON, err_window_days: int = 7) -> Dict[str, np.ndarray]:
    """Loadings predicted for step s+h, stored at index s (steps start..T-h-1); NaN elsewhere."""
    Pd, Qd, areas = sim["Pd"], sim["Qd"], sim["areas"]
    T = Pd.shape[0]
    n_areas = int(areas.max()) + 1
    A_true = area_totals(Pd, areas, n_areas)
    cfg = sim["_config"]
    pc = PulseChecker(line_limit=cfg.line_limit, loss_guess=cfg.loss_guess)
    logA_fc = np.full((T, n_areas), np.nan)          # forecast made at s for s+h, stored at s+h
    mean_l = np.full(T, np.nan)
    up_l = np.full(T, np.nan)
    sig_hist = np.full((T, n_areas), np.nan)
    win = err_window_days * STEPS_PER_DAY
    for s in range(T - h):
        fc.observe(s, Pd, Qd)
        if s < start - win - h:
            continue
        pd_f = np.maximum(fc.predict(s, Pd, Qd, h), 0.0)
        logA_fc[s + h] = np.log(np.maximum(area_totals(pd_f[None, :], areas, n_areas)[0], 1e-6))
        if s < start:
            continue
        lo = max(0, s + 1 - win)                     # only errors whose target time <= s
        err = np.log(np.maximum(A_true[lo:s + 1], 1e-6)) - logA_fc[lo:s + 1]
        err = err[~np.isnan(err).any(axis=1)]
        sig = err.std(axis=0) if len(err) > 10 else np.full(n_areas, 0.05)
        sig_hist[s] = sig
        ratio_q = np.divide(Qd[s], Pd[s], out=np.zeros_like(Pd[s]), where=Pd[s] > 1e-9)
        lo_, go_ = sim["line_out"][s], sim["gen_on"][s]
        mean_l[s] = pc.max_loading(pd_f, pd_f * ratio_q, lo_, go_)
        pd_up = pd_f * np.exp(k_sigma * sig[areas])
        up_l[s] = pc.max_loading(pd_up, pd_up * ratio_q, lo_, go_)
    return {"mean": mean_l, "up": up_l, "sigma": sig_hist,
            "area_err": np.log(np.maximum(A_true, 1e-6)) - logA_fc}


def score(res: Dict[str, np.ndarray], k: float = 1.0) -> np.ndarray:
    """L_mean + k (L_up - L_mean); k = 1 is the loading at +1 sigma of the method's own error."""
    return res["mean"] + k * (res["up"] - res["mean"])
