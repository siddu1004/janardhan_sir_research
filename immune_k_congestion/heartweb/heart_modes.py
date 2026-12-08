"""
HeartWeb Part 1 — the heart: causal Graph-Fourier rhythm learner & line-loading forecaster.

Observer-only monitor over ``heartweb.body`` simulation data (never calls or modifies
``ImmuneKSolver``). Decomposes bus loads into the grid's Laplacian eigenbasis
(``M_t = U^T Pd_t``), learns daily/weekly Fourier harmonics (24h, 12h, 8h, 6h, 4h plus
weekday/weekend interaction, weekly cycle, and linear trend) via causal outlier-robust
RLS, forecasts mode deviations and per-line loadings over horizon ``H = 8`` steps (2 hours)
with a causal residual uncertainty band, and tracks arrhythmia, voltage stress
(from ``sigma_min(J)``), and bus angle spread.

Usage:
    python -m heartweb.heart_modes --seeds 5 --days 30
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.stats import rankdata, wilcoxon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from heartweb.body import STEP_MIN, STEPS_PER_DAY, BodyConfig, grid_laplacian, simulate  # noqa: E402
from loadflow_nr import load_case30  # noqa: E402
from predictive_cortex import LoadKalmanTracker  # noqa: E402


# --------------------------------------------------------------------------- Graph-Fourier basis

@dataclass
class GraphFourierBasis:
    """Orthonormal Laplacian eigenbasis ``L = U diag(eigenvalues) U^T``."""

    eigenvalues: np.ndarray  # (nb,) ascending
    U: np.ndarray            # (nb, nb), columns are eigenvectors

    @property
    def n_bus(self) -> int:
        return int(self.U.shape[0])

    def project(self, pd: np.ndarray) -> np.ndarray:
        """Project bus loads ``Pd`` (nb,) or (T, nb) onto graph modes ``M = U^T Pd``."""
        arr = np.asarray(pd, dtype=float)
        if arr.ndim == 1:
            return self.U.T @ arr
        return arr @ self.U

    def reconstruct(self, modes: np.ndarray) -> np.ndarray:
        """Reconstruct bus loads ``Pd = U M`` from graph modes (nb,) or (T, nb)."""
        arr = np.asarray(modes, dtype=float)
        if arr.ndim == 1:
            return self.U @ arr
        return arr @ self.U.T


def build_graph_fourier_basis(case: Optional[Dict] = None) -> GraphFourierBasis:
    """Compute the symmetric Laplacian eigenbasis from ``grid_laplacian(case)``."""
    if case is None:
        case = load_case30()
    L = grid_laplacian(case)
    lam, U = np.linalg.eigh(L)
    return GraphFourierBasis(eigenvalues=lam, U=U)


# --------------------------------------------------------------------------- rhythm features

DAILY_HARMONICS_H: Tuple[int, ...] = (24, 12, 8, 6, 4)


def rhythm_features(t_hours: float) -> np.ndarray:
    """Deterministic causal calendar/Fourier feature vector at time ``t_hours``.

    Includes bias, scaled linear trend, smooth weekday/weekend indicator, weekly
    (168h) harmonic pair, daily harmonics (24h, 12h, 8h, 6h, 4h), and weekend
    interactions with each daily harmonic. Uses only ``t_hours`` (zero look-ahead).
    """
    day = int(np.floor(t_hours / 24.0))
    w = 1.0 if (day % 7) >= 5 else 0.0
    hr = t_hours - day * 24.0
    if hr < 1.0:
        w_prev = 1.0 if ((day - 1) % 7) >= 5 else 0.0
        alpha = 0.5 * (hr + 1.0)
        w = (1.0 - alpha) * w_prev + alpha * w
    elif hr > 23.0:
        w_next = 1.0 if ((day + 1) % 7) >= 5 else 0.0
        alpha = 0.5 * (hr - 23.0)
        w = (1.0 - alpha) * w + alpha * w_next

    harms = np.empty(2 * len(DAILY_HARMONICS_H), dtype=float)
    for i, period_h in enumerate(DAILY_HARMONICS_H):
        ang = 2.0 * np.pi * t_hours / float(period_h)
        harms[2 * i] = np.cos(ang)
        harms[2 * i + 1] = np.sin(ang)

    wk_ang = 2.0 * np.pi * t_hours / 168.0
    trend = t_hours / (24.0 * 14.0)
    return np.concatenate((
        np.array([1.0, trend, w, np.cos(wk_ang), np.sin(wk_ang)], dtype=float),
        harms,
        w * harms,
    ))


# --------------------------------------------------------------------------- Heart monitor

@dataclass
class HeartConfig:
    horizon: int = 8
    step_min: int = STEP_MIN
    trigger_threshold: float = 1.0
    z_band: float = 0.50
    warmup_days: int = 7
    rhythm_lambda: float = 0.9997
    rhythm_prior: float = 2.0
    loading_lambda: float = 0.9995
    loading_prior: float = 1.0
    mode_ar_lambda: float = 0.997
    residual_ar_lambda: float = 0.995
    dM_ema_alpha: float = 0.45
    e_load_ema_alpha: float = 0.50
    band_ema_alpha: float = 0.02
    initial_band_sd: float = 0.015


@dataclass
class HeartStep:
    step_idx: int
    loading_hat: np.ndarray     # (H, nl)
    loading_upper: np.ndarray   # (H, nl)
    loading_band: np.ndarray    # (H, nl)
    risk: float                 # max over (H, nl) of loading_upper
    tau: int                    # earliest h in 1..H with max(loading_upper[h-1]) >= trigger_threshold, else 0
    confidence: float           # in [0, 1]
    arrhythmia: float           # standardized deviation from learned rhythm
    voltage_stress: float       # drop in sigma_min(J) relative to causal rolling baseline
    angle_spread: float         # max(Va) - min(Va) in degrees
    pd_rhythm_prior: np.ndarray # (nb,) prior bus load prediction from learned rhythm


@dataclass
class HeartResult:
    loading_hat: np.ndarray     # (T, H, nl)
    loading_upper: np.ndarray   # (T, H, nl)
    loading_band: np.ndarray    # (T, H, nl)
    risk: np.ndarray            # (T,)
    tau: np.ndarray             # (T,) int
    confidence: np.ndarray      # (T,)
    arrhythmia: np.ndarray      # (T,)
    voltage_stress: np.ndarray  # (T,)
    angle_spread: np.ndarray    # (T,)
    pd_rhythm_prior: np.ndarray # (T, nb)


def compute_tau(loading_upper: np.ndarray, trigger_threshold: float) -> int:
    """Earliest horizon step ``1..H`` whose upper-band max loading hits ``trigger_threshold``, else ``0``."""
    max_per_h = np.max(loading_upper, axis=1)
    hits = np.where(max_per_h >= trigger_threshold)[0]
    return int(hits[0] + 1) if len(hits) > 0 else 0


class HeartMonitor:
    """Strictly causal online Heart monitor (zero look-ahead)."""

    def __init__(self, basis: GraphFourierBasis, n_lines: int, cfg: Optional[HeartConfig] = None):
        self.basis = basis
        self.nb = basis.n_bus
        self.nl = int(n_lines)
        self.cfg = cfg or HeartConfig()
        self.H = self.cfg.horizon
        self.dt_h = self.cfg.step_min / 60.0

        d_phi = len(rhythm_features(0.0))
        self.P_r = np.eye(d_phi, dtype=float) * self.cfg.rhythm_prior
        self.W_r = np.zeros((d_phi, self.nb), dtype=float)

        # Mode-to-line-loading model features: [1, M_t, (M_t[0] / 100)^2]
        d_l = 2 + self.nb
        self.P_l = np.eye(d_l, dtype=float) * self.cfg.loading_prior
        self.W_l = np.zeros((d_l, self.nl), dtype=float)

        # Causal per-mode deviation AR(2): [dM_post, dM_ema] -> dM(t+h)
        # Prior-anchored 2x2 precision A_ar and RHS b_ar (prevents covariance windup)
        self.ar_prior_alpha = 2.0
        self.W_ar_prior = np.zeros((self.H, self.nb, 2), dtype=float)
        for h_idx in range(self.H):
            self.W_ar_prior[h_idx, :, 0] = 0.78 ** (h_idx + 1)
            self.W_ar_prior[h_idx, :, 1] = 0.20
        self.W_ar = self.W_ar_prior.copy()
        self.A_ar = np.broadcast_to(
            np.eye(2, dtype=float) * self.ar_prior_alpha, (self.H, self.nb, 2, 2)
        ).copy()
        self.b_ar = self.ar_prior_alpha * self.W_ar_prior.copy()

        # Causal per-line residual AR(2): [e_load_post, e_load_ema] -> e_load(t+h)
        self.er_prior_alpha = 4.0
        self.W_er_prior = np.zeros((self.H, self.nl, 2), dtype=float)
        for h_idx in range(self.H):
            self.W_er_prior[h_idx, :, 0] = 0.85 ** (h_idx + 1)
            self.W_er_prior[h_idx, :, 1] = 0.10
        self.W_er = self.W_er_prior.copy()
        self.A_er = np.broadcast_to(
            np.eye(2, dtype=float) * self.er_prior_alpha, (self.H, self.nl, 2, 2)
        ).copy()
        self.b_er = self.er_prior_alpha * self.W_er_prior.copy()

        self.sigma_m_sq = np.ones(self.nb, dtype=float)
        self.dM_ema = np.zeros(self.nb, dtype=float)
        self.e_load_ema = np.zeros(self.nl, dtype=float)
        self.err_sq_ema = np.full((self.H, self.nl), self.cfg.initial_band_sd ** 2, dtype=float)

        # Causal rolling baseline for Jacobian sigma_min(J)
        self.sig_mean: Optional[float] = None
        self.sig_var: float = 1e-6

        # History ring/list for delayed horizon updates (only indices <= t)
        self.t: int = 0
        self._feat_m_hist: List[np.ndarray] = []
        self._feat_e_hist: List[np.ndarray] = []
        self._pred_hist: List[np.ndarray] = []

    def step(
        self,
        t_hours: float,
        pd_t: np.ndarray,
        loading_t: np.ndarray,
        sigma_min_t: float,
        va_t: np.ndarray,
    ) -> HeartStep:
        """Ingest one causal observation at step ``t`` and emit horizon forecasts & stress scores."""
        t = self.t
        pd_vec = np.asarray(pd_t, dtype=float)
        load_vec = np.nan_to_num(np.asarray(loading_t, dtype=float), nan=0.0)
        va_vec = np.nan_to_num(np.asarray(va_t, dtype=float), nan=0.0)

        # 1. Graph-Fourier projection & pre-update rhythm innovation (arrhythmia)
        M_t = self.basis.project(pd_vec)
        phi_t = rhythm_features(float(t_hours))
        M_prior = phi_t @ self.W_r
        pd_rhythm_prior = self.basis.reconstruct(M_prior)
        dM_prior = M_t - M_prior

        z_m = dM_prior / np.sqrt(np.maximum(self.sigma_m_sq, 1e-4))
        arr_t = float(np.sqrt(np.mean(z_m ** 2)))

        # Outlier-robust causal RLS update for Fourier rhythm weights
        wt = 1.0 if t < STEPS_PER_DAY else min(1.0, (3.0 / max(arr_t, 1e-6)) ** 2)
        if wt > 0.05:
            Px = self.P_r @ phi_t
            k_r = Px / (self.cfg.rhythm_lambda / wt + float(phi_t @ Px))
            self.W_r += np.outer(k_r, dM_prior)
            self.P_r = (self.P_r - np.outer(k_r, Px)) / self.cfg.rhythm_lambda

        if t < STEPS_PER_DAY or arr_t < 4.0:
            a_s = 0.02 if t >= STEPS_PER_DAY else 1.0 / (t + 1)
            self.sigma_m_sq = (1.0 - a_s) * self.sigma_m_sq + a_s * (dM_prior ** 2)

        M_post = phi_t @ self.W_r
        dM_post = M_t - M_post
        a_m = self.cfg.dM_ema_alpha
        self.dM_ema = a_m * dM_post + (1.0 - a_m) * self.dM_ema
        feat_m_t = np.column_stack((dM_post, self.dM_ema))  # (nb, 2)
        self._feat_m_hist.append(feat_m_t)

        # 2. Causal mode-to-line-loading RLS update (downweight severe topology shifts)
        x_l = np.concatenate(([1.0], M_t, [(M_t[0] / 100.0) ** 2]))
        e_load = load_vec - (x_l @ self.W_l)
        wt_l = 1.0 if (t < STEPS_PER_DAY or np.max(np.abs(e_load)) < 0.12) else 0.02
        Px_l = self.P_l @ x_l
        k_l = Px_l / (self.cfg.loading_lambda / wt_l + float(x_l @ Px_l))
        self.W_l += np.outer(k_l, e_load)
        self.P_l = (self.P_l - np.outer(k_l, Px_l)) / self.cfg.loading_lambda

        e_load_post = load_vec - (x_l @ self.W_l)
        a_e = self.cfg.e_load_ema_alpha
        self.e_load_ema = a_e * e_load_post + (1.0 - a_e) * self.e_load_ema
        feat_e_t = np.column_stack((e_load_post, self.e_load_ema))  # (nl, 2)
        self._feat_e_hist.append(feat_e_t)

        # 3. Delayed causal updates for each horizon h = 1..H using (s = t - h) -> target at t
        for h_idx in range(self.H):
            s = t - (h_idx + 1)
            if s < 0:
                continue
            err = load_vec - self._pred_hist[s][h_idx]
            ae = self.cfg.band_ema_alpha if t >= STEPS_PER_DAY else 1.0 / (t + 1)
            scale = np.maximum(np.sqrt(self.err_sq_ema[h_idx]), self.cfg.initial_band_sd)
            err_clipped = np.clip(err, -2.5 * scale, 2.5 * scale)
            self.err_sq_ema[h_idx] = (1.0 - ae) * self.err_sq_ema[h_idx] + ae * (err_clipped ** 2)

            xm = self._feat_m_hist[s]
            lam_m = self.cfg.mode_ar_lambda
            self.A_ar[h_idx] = (
                lam_m * self.A_ar[h_idx]
                + (1.0 - lam_m) * self.ar_prior_alpha * np.eye(2, dtype=float)[None, :, :]
                + np.einsum("ni,nj->nij", xm, xm)
            )
            self.b_ar[h_idx] = (
                lam_m * self.b_ar[h_idx]
                + (1.0 - lam_m) * self.ar_prior_alpha * self.W_ar_prior[h_idx]
                + xm * dM_post[:, None]
            )
            self.W_ar[h_idx] = np.linalg.solve(self.A_ar[h_idx], self.b_ar[h_idx][..., None])[..., 0]

            xe = self._feat_e_hist[s]
            lam_e = self.cfg.residual_ar_lambda
            # Downweight extreme outage/trip jumps so normal residual decay weights stay stable
            wt_e = np.where(np.abs(e_load_post) < 0.15, 1.0, 0.05)
            self.A_er[h_idx] = (
                lam_e * self.A_er[h_idx]
                + (1.0 - lam_e) * self.er_prior_alpha * np.eye(2, dtype=float)[None, :, :]
                + wt_e[:, None, None] * np.einsum("ni,nj->nij", xe, xe)
            )
            self.b_er[h_idx] = (
                lam_e * self.b_er[h_idx]
                + (1.0 - lam_e) * self.er_prior_alpha * self.W_er_prior[h_idx]
                + (wt_e * e_load_post)[:, None] * xe
            )
            self.W_er[h_idx] = np.linalg.solve(self.A_er[h_idx], self.b_er[h_idx][..., None])[..., 0]

        # 4. Multi-horizon forecast (h = 1..H)
        loading_hat = np.empty((self.H, self.nl), dtype=float)
        loading_band = np.sqrt(np.maximum(self.err_sq_ema, 1e-8))
        for h_idx in range(self.H):
            h = h_idx + 1
            phi_f = rhythm_features(float(t_hours) + h * self.dt_h)
            M_f = (phi_f @ self.W_r) + np.einsum("nj,nj->n", feat_m_t, self.W_ar[h_idx])
            x_f = np.concatenate(([1.0], M_f, [(M_f[0] / 100.0) ** 2]))
            load_f = x_f @ self.W_l + np.einsum("nj,nj->n", feat_e_t, self.W_er[h_idx])
            loading_hat[h_idx] = np.maximum(0.0, load_f)

        loading_upper = loading_hat + self.cfg.z_band * loading_band
        self._pred_hist.append(loading_hat.copy())

        # 5. Voltage stress from sigma_min(J) relative to causal rolling baseline
        if not np.isfinite(sigma_min_t):
            voltage_stress = 20.0
        elif self.sig_mean is None:
            self.sig_mean = float(sigma_min_t)
            self.sig_var = (0.002) ** 2
            voltage_stress = 0.0
        else:
            sig_sd = float(np.sqrt(max(self.sig_var, 1e-8)))
            voltage_stress = float(max(0.0, (self.sig_mean - float(sigma_min_t)) / max(sig_sd, 1e-4)))
            # Update baseline conservatively when not in extreme collapse
            a_v = 0.01 if t >= STEPS_PER_DAY else 1.0 / (t + 1)
            wt_v = 1.0 if voltage_stress < 4.0 else 0.05
            diff = float(sigma_min_t) - self.sig_mean
            self.sig_mean += a_v * wt_v * diff
            if voltage_stress < 4.0:
                self.sig_var = (1.0 - a_v) * self.sig_var + a_v * (diff ** 2)

        angle_spread = float(np.max(va_vec) - np.min(va_vec)) if va_vec.size > 0 else 0.0
        risk = float(np.max(loading_upper))
        tau = compute_tau(loading_upper, self.cfg.trigger_threshold)
        warmup_factor = min(1.0, (t + 1) / float(STEPS_PER_DAY))
        mean_band = float(np.mean(loading_band))
        confidence = float(np.clip(warmup_factor / (1.0 + mean_band / 0.05), 0.0, 1.0))

        self.t += 1
        return HeartStep(
            step_idx=t,
            loading_hat=loading_hat,
            loading_upper=loading_upper,
            loading_band=loading_band,
            risk=risk,
            tau=tau,
            confidence=confidence,
            arrhythmia=arr_t,
            voltage_stress=voltage_stress,
            angle_spread=angle_spread,
            pd_rhythm_prior=pd_rhythm_prior,
        )

    def run_simulation(self, sim: Dict) -> HeartResult:
        """Run the causal Heart monitor step-by-step over a ``body.py`` simulation dict."""
        T = len(sim["t_hours"])
        H, nl, nb = self.H, self.nl, self.nb
        loading_hat = np.zeros((T, H, nl), dtype=float)
        loading_upper = np.zeros((T, H, nl), dtype=float)
        loading_band = np.zeros((T, H, nl), dtype=float)
        risk = np.zeros(T, dtype=float)
        tau = np.zeros(T, dtype=int)
        confidence = np.zeros(T, dtype=float)
        arrhythmia = np.zeros(T, dtype=float)
        voltage_stress = np.zeros(T, dtype=float)
        angle_spread = np.zeros(T, dtype=float)
        pd_rhythm_prior = np.zeros((T, nb), dtype=float)

        for t in range(T):
            st = self.step(
                float(sim["t_hours"][t]),
                sim["Pd"][t],
                sim["loading"][t],
                float(sim["sigma_min"][t]),
                sim["Va"][t],
            )
            loading_hat[t] = st.loading_hat
            loading_upper[t] = st.loading_upper
            loading_band[t] = st.loading_band
            risk[t] = st.risk
            tau[t] = st.tau
            confidence[t] = st.confidence
            arrhythmia[t] = st.arrhythmia
            voltage_stress[t] = st.voltage_stress
            angle_spread[t] = st.angle_spread
            pd_rhythm_prior[t] = st.pd_rhythm_prior

        return HeartResult(
            loading_hat=loading_hat,
            loading_upper=loading_upper,
            loading_band=loading_band,
            risk=risk,
            tau=tau,
            confidence=confidence,
            arrhythmia=arrhythmia,
            voltage_stress=voltage_stress,
            angle_spread=angle_spread,
            pd_rhythm_prior=pd_rhythm_prior,
        )


# --------------------------------------------------------------------------- baselines

def run_kalman_bus_baseline(sim: Dict, horizon: int = 8, z_band: float = 0.50) -> np.ndarray:
    """Paper 1 ``LoadKalmanTracker`` on (Pd, Qd) + causal online ridge map to line loadings."""
    T, nb = sim["Pd"].shape
    nl = sim["loading"].shape[1]
    kt = LoadKalmanTracker(n_bus=nb)
    lam_l = 0.9995
    P_l = np.eye(1 + nb, dtype=float)
    W_l = np.zeros((1 + nb, nl), dtype=float)
    loading_hat = np.zeros((T, horizon, nl), dtype=float)
    risk = np.zeros(T, dtype=float)
    err_sq_ema = np.full((horizon, nl), 0.015 ** 2, dtype=float)

    for t in range(T):
        pd_t = sim["Pd"][t]
        qd_t = sim["Qd"][t]
        load_t = np.nan_to_num(sim["loading"][t], nan=0.0)
        kt.update(pd_t, qd_t)

        x_l = np.concatenate(([1.0], pd_t))
        e_load = load_t - (x_l @ W_l)
        Px_l = P_l @ x_l
        k_l = Px_l / (lam_l + float(x_l @ Px_l))
        W_l += np.outer(k_l, e_load)
        P_l = (P_l - np.outer(k_l, Px_l)) / lam_l

        for h_idx in range(horizon):
            s = t - (h_idx + 1)
            if s >= 0:
                err = load_t - loading_hat[s, h_idx]
                ae = 0.02 if t >= STEPS_PER_DAY else 1.0 / (t + 1)
                scale = np.maximum(np.sqrt(err_sq_ema[h_idx]), 0.015)
                err_c = np.clip(err, -2.5 * scale, 2.5 * scale)
                err_sq_ema[h_idx] = (1.0 - ae) * err_sq_ema[h_idx] + ae * (err_c ** 2)

        upper_max = 0.0
        for h_idx in range(horizon):
            pd_f, _, _ = kt.predict_ahead(horizon=h_idx + 1, sigma_mult=0.0)
            lf = np.maximum(0.0, np.concatenate(([1.0], pd_f)) @ W_l)
            loading_hat[t, h_idx] = lf
            lu = lf + z_band * np.sqrt(err_sq_ema[h_idx])
            upper_max = max(upper_max, float(np.max(lu)))
        risk[t] = upper_max
    return risk


def run_kalman_line_baseline(sim: Dict, horizon: int = 8, z_band: float = 0.50) -> np.ndarray:
    """Per-line 2-state ``LoadKalmanTracker`` directly on line loadings + causal residual band."""
    T, nl = sim["loading"].shape
    kt = LoadKalmanTracker(
        n_bus=nl, dt=1.0, damping=0.90, q_level=1e-4, q_rate=5e-4, r_meas=2e-4
    )
    loading_hat = np.zeros((T, horizon, nl), dtype=float)
    risk = np.zeros(T, dtype=float)
    err_sq_ema = np.full((horizon, nl), 0.015 ** 2, dtype=float)

    for t in range(T):
        load_t = np.nan_to_num(sim["loading"][t], nan=0.0)
        kt.update(load_t)
        for h_idx in range(horizon):
            s = t - (h_idx + 1)
            if s >= 0:
                err = load_t - loading_hat[s, h_idx]
                ae = 0.02 if t >= STEPS_PER_DAY else 1.0 / (t + 1)
                scale = np.maximum(np.sqrt(err_sq_ema[h_idx]), 0.015)
                err_c = np.clip(err, -2.5 * scale, 2.5 * scale)
                err_sq_ema[h_idx] = (1.0 - ae) * err_sq_ema[h_idx] + ae * (err_c ** 2)

        upper_max = 0.0
        for h_idx in range(horizon):
            lf, _, _ = kt.predict_ahead(horizon=h_idx + 1, sigma_mult=0.0)
            lf = np.maximum(0.0, lf)
            loading_hat[t, h_idx] = lf
            lu = lf + z_band * np.sqrt(err_sq_ema[h_idx])
            upper_max = max(upper_max, float(np.max(lu)))
        risk[t] = upper_max
    return risk


# --------------------------------------------------------------------------- evaluation & reporting

def _auroc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    pos = y_score[y_true == 1]
    neg = y_score[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = rankdata(np.concatenate((pos, neg)))
    n1, n0 = len(pos), len(neg)
    return float((ranks[:n1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def _roc_curve(y_true: np.ndarray, y_score: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(-y_score, kind="mergesort")
    y_sorted = y_true[order]
    n_pos = float(np.sum(y_true == 1))
    n_neg = float(np.sum(y_true == 0))
    if n_pos == 0 or n_neg == 0:
        return np.array([0.0, 1.0]), np.array([0.0, 1.0])
    tp = np.cumsum(y_sorted == 1) / n_pos
    fp = np.cumsum(y_sorted == 0) / n_neg
    return np.r_[0.0, fp, 1.0], np.r_[0.0, tp, 1.0]


def _persistent_episode_starts(persistent: np.ndarray, warmup: int) -> Tuple[np.ndarray, np.ndarray]:
    """Return (all_starts, isolated_starts) in [warmup, T).

    Isolated starts exclude episodes preceded within ``H=8`` steps by another persistent
    congestion step so a detector does not receive lead-time credit from a prior episode.
    """
    starts = np.where(persistent & ~np.r_[False, persistent[:-1]])[0]
    starts = starts[starts >= warmup]
    isolated = np.array([s for s in starts if not persistent[max(0, s - 8):s].any()], dtype=int)
    return starts, isolated


def evaluate_scores(
    sim: Dict,
    scores: np.ndarray,
    horizon: int = 8,
    warmup_days: int = 7,
    far_target: float = 0.05,
) -> Dict[str, float]:
    """Compute step-level AUROC, matched-FAR TPR, and onset lead time metrics on days ``warmup..end``."""
    T = len(sim["max_loading"])
    warmup = warmup_days * STEPS_PER_DAY
    pers = sim["congested_persistent"]
    cong = sim["congested"]

    y_within = np.zeros(T, dtype=bool)
    for t in range(T - horizon):
        y_within[t] = bool(pers[t + 1 : t + horizon + 1].any())

    idx = np.arange(T)
    m_all = (idx >= warmup) & (idx < T - horizon)
    m_pre = m_all & (~cong)
    neg_mask = m_all & (~y_within) & (~pers)

    thr = float(np.quantile(scores[neg_mask], 1.0 - far_target))
    far = float(np.mean(scores[neg_mask] >= thr))
    tpr_all = float(np.mean(scores[m_all & y_within] >= thr))
    tpr_pre = float(np.mean(scores[m_pre & y_within] >= thr))

    starts_all, starts_iso = _persistent_episode_starts(pers, warmup)

    def _lead_stats(ep_starts: np.ndarray) -> Tuple[float, float, float]:
        if len(ep_starts) == 0:
            return float("nan"), float("nan"), float("nan")
        leads = []
        for s in ep_starts:
            win = scores[max(warmup, s - horizon) : s]
            hits = np.where(win >= thr)[0]
            if len(hits) > 0:
                t_hit = max(warmup, s - horizon) + int(hits[0])
                leads.append(float(s - t_hit))
            else:
                leads.append(0.0)
        arr = np.asarray(leads, dtype=float)
        det = float(np.mean(arr > 0.0))
        cond = float(np.mean(arr[arr > 0.0])) if np.any(arr > 0.0) else 0.0
        return det, float(np.mean(arr)), cond

    ep_det_all, lead_all, cond_lead_all = _lead_stats(starts_all)
    ep_det_iso, lead_iso, cond_lead_iso = _lead_stats(starts_iso)

    return {
        "threshold": thr,
        "far": far,
        "auroc_all": _auroc(y_within[m_all].astype(int), scores[m_all]),
        "auroc_pre": _auroc(y_within[m_pre].astype(int), scores[m_pre]),
        "tpr_all": tpr_all,
        "tpr_pre": tpr_pre,
        "n_ep_all": float(len(starts_all)),
        "ep_det_all": ep_det_all,
        "lead_all_steps": lead_all,
        "lead_all_min": lead_all * STEP_MIN,
        "cond_lead_all_min": cond_lead_all * STEP_MIN,
        "n_ep_iso": float(len(starts_iso)),
        "ep_det_iso": ep_det_iso,
        "lead_iso_steps": lead_iso,
        "lead_iso_min": lead_iso * STEP_MIN,
        "cond_lead_iso_min": cond_lead_iso * STEP_MIN,
    }


def _paired_wilcoxon(x: List[float], y: List[float]) -> float:
    diff = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    if np.allclose(diff, 0.0):
        return 1.0
    stat = wilcoxon(diff, alternative="two-sided", zero_method="wilcox")
    return float(stat.pvalue)


def evaluate_multi_seed(
    seeds: int = 5,
    days: int = 30,
    warmup_days: int = 7,
    horizon: int = 8,
    far_target: float = 0.05,
    verbose: bool = True,
) -> Dict:
    """Run ``seeds`` × ``days`` evaluation comparing Heart vs Persistence & Kalman baselines."""
    case = load_case30()
    basis = build_graph_fourier_basis(case)
    nl = len(case["branch"])
    warmup = warmup_days * STEPS_PER_DAY
    T = days * STEPS_PER_DAY

    methods = ("Heart", "Persistence", "Kalman-Bus", "Kalman-Line")
    rows: List[Dict] = []
    daily_pd_rmse = np.zeros((seeds, days), dtype=float)
    horizon_rmse: Dict[str, Dict[int, List[float]]] = {
        m: {1: [], 4: [], 8: []} for m in ("Heart", "Persistence")
    }
    stress_records: List[Dict[str, float]] = []
    sample_seed0: Optional[Dict] = None

    for sd in range(seeds):
        if verbose:
            print(f"[seed {sd}] simulating {days} days...", flush=True)
        sim = simulate(BodyConfig(seed=sd, days=days), verbose=False)
        heart_cfg = HeartConfig(horizon=horizon, warmup_days=warmup_days)
        heart = HeartMonitor(basis, nl, cfg=heart_cfg)
        h_res = heart.run_simulation(sim)

        k_bus_risk = run_kalman_bus_baseline(sim, horizon=horizon, z_band=heart_cfg.z_band)
        k_line_risk = run_kalman_line_baseline(sim, horizon=horizon, z_band=heart_cfg.z_band)

        scores_map = {
            "Heart": h_res.risk,
            "Persistence": sim["max_loading"],
            "Kalman-Bus": k_bus_risk,
            "Kalman-Line": k_line_risk,
        }
        for m in methods:
            met = evaluate_scores(sim, scores_map[m], horizon=horizon, warmup_days=warmup_days, far_target=far_target)
            met["seed"] = sd
            met["method"] = m
            rows.append(met)

        # Daily rhythm prior RMSE
        for d in range(days):
            sl = slice(d * STEPS_PER_DAY, (d + 1) * STEPS_PER_DAY)
            daily_pd_rmse[sd, d] = float(np.sqrt(np.mean((sim["Pd"][sl] - h_res.pd_rhythm_prior[sl]) ** 2)))

        # Out-of-sample max_loading forecast RMSE at h=1, 4, 8
        for h in (1, 4, 8):
            sl_p = slice(warmup, T - h)
            sl_t = slice(warmup + h, T)
            h_pred_max = h_res.loading_hat[sl_p, h - 1].max(axis=1)
            horizon_rmse["Heart"][h].append(float(np.sqrt(np.mean((sim["max_loading"][sl_t] - h_pred_max) ** 2))))
            horizon_rmse["Persistence"][h].append(
                float(np.sqrt(np.mean((sim["max_loading"][sl_t] - sim["max_loading"][sl_p]) ** 2)))
            )

        # Event stress diagnostics (out-of-sample days warmup..end)
        oos = np.arange(T) >= warmup
        ev_list = sim["_events"]
        act = sim["event_active"]
        real_mask = np.zeros(T, dtype=bool)
        kind_masks: Dict[str, np.ndarray] = {}
        for kind in ("heatwave", "demand_spike", "line_outage", "gen_trip", "wind"):
            js = [j for j, e in enumerate(ev_list) if e.kind == kind]
            km = act[:, js].any(axis=1) if js else np.zeros(T, dtype=bool)
            kind_masks[kind] = km & oos
            if kind != "wind":
                real_mask |= km
        normal_mask = oos & (~sim["congested"]) & (~real_mask) & (~kind_masks["wind"])
        stress_records.append({
            "arr_normal": float(np.median(h_res.arrhythmia[normal_mask])),
            "arr_spike": float(np.mean(h_res.arrhythmia[kind_masks["demand_spike"]])) if kind_masks["demand_spike"].any() else float("nan"),
            "arr_heatwave": float(np.mean(h_res.arrhythmia[kind_masks["heatwave"]])) if kind_masks["heatwave"].any() else float("nan"),
            "vs_normal": float(np.median(h_res.voltage_stress[normal_mask])),
            "vs_outage": float(np.mean(h_res.voltage_stress[kind_masks["line_outage"]])) if kind_masks["line_outage"].any() else float("nan"),
            "vs_cong": float(np.mean(h_res.voltage_stress[oos & sim["congested"]])) if (oos & sim["congested"]).any() else float("nan"),
            "ang_normal": float(np.mean(h_res.angle_spread[normal_mask])),
            "ang_cong": float(np.mean(h_res.angle_spread[oos & sim["congested"]])) if (oos & sim["congested"]).any() else float("nan"),
        })

        if sd == 0:
            y_within = np.array([
                bool(sim["congested_persistent"][t + 1 : t + horizon + 1].any()) if t < T - horizon else False
                for t in range(T)
            ])
            m_pre = (np.arange(T) >= warmup) & (np.arange(T) < T - horizon) & (~sim["congested"])
            sample_seed0 = {
                "sim": sim,
                "heart": h_res,
                "roc_pre": {m: _roc_curve(y_within[m_pre].astype(int), scores_map[m][m_pre]) for m in methods},
            }

    return {
        "seeds": seeds,
        "days": days,
        "warmup_days": warmup_days,
        "horizon": horizon,
        "far_target": far_target,
        "methods": methods,
        "rows": rows,
        "daily_pd_rmse": daily_pd_rmse,
        "horizon_rmse": horizon_rmse,
        "stress_records": stress_records,
        "sample_seed0": sample_seed0,
    }


def write_outputs(eval_out: Dict, results_dir: str) -> Tuple[str, str, str]:
    """Write ``heart_eval.csv``, ``heart_eval.md``, and ``heart_eval.png`` to ``results_dir``."""
    os.makedirs(results_dir, exist_ok=True)
    csv_path = os.path.join(results_dir, "heart_eval.csv")
    md_path = os.path.join(results_dir, "heart_eval.md")
    png_path = os.path.join(results_dir, "heart_eval.png")

    rows: List[Dict] = eval_out["rows"]
    methods: Tuple[str, ...] = eval_out["methods"]
    cols = [
        "seed", "method", "auroc_all", "auroc_pre", "far", "tpr_all", "tpr_pre",
        "n_ep_iso", "ep_det_iso", "lead_iso_steps", "lead_iso_min", "cond_lead_iso_min",
        "n_ep_all", "ep_det_all", "lead_all_steps", "lead_all_min", "cond_lead_all_min",
        "threshold",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in cols})

    # Aggregate stats & paired Wilcoxon vs Heart
    by_m: Dict[str, List[Dict]] = {m: [r for r in rows if r["method"] == m] for m in methods}
    metrics_for_p = ("auroc_all", "auroc_pre", "tpr_all", "tpr_pre", "ep_det_iso", "lead_iso_min", "lead_all_min")
    pvals: Dict[str, Dict[str, float]] = {}
    for base in methods[1:]:
        pvals[base] = {
            k: _paired_wilcoxon([r[k] for r in by_m["Heart"]], [r[k] for r in by_m[base]])
            for k in metrics_for_p
        }

    seeds = eval_out["seeds"]
    days = eval_out["days"]
    warmup_days = eval_out["warmup_days"]
    horizon = eval_out["horizon"]
    far_pct = int(round(100 * eval_out["far_target"]))
    daily = eval_out["daily_pd_rmse"]
    h_rmse = eval_out["horizon_rmse"]
    sr = eval_out["stress_records"]

    def _ms(m: str, k: str, fmt: str = ".3f") -> str:
        vals = [r[k] for r in by_m[m]]
        return f"{np.mean(vals):{fmt}} +/- {np.std(vals):{fmt}}"

    lines = [
        f"# HeartWeb Part 1 (Heart) Evaluation — {seeds} seeds x {days} days",
        "",
        "Synthetic data disclosure: all simulations are generated by `heartweb/body.py` on IEEE 30-bus "
        "(PyPower `case30`), with synthetic area load rhythms (residential/commercial/industrial smooth bumps), "
        "AR(1) daily weather, OU bus noise, uniform 30 MW line thermal limits, economic dispatch ignoring network "
        "limits, and synthetic events (`wind`, `heatwave`, `demand_spike`, `line_outage`, `gen_trip`).",
        "",
        f"Protocol: causal online execution with zero look-ahead (step `t` sees only data `<= t`). "
        f"Days `0..{warmup_days - 1}` are causal warmup; all metrics are evaluated out-of-sample on days "
        f"`{warmup_days}..{days - 1}` over forecast horizon `H = {horizon}` steps ({horizon * STEP_MIN} min). "
        f"Thresholds are matched per seed at `FAR = {far_pct}%` on negative non-warning steps.",
        "",
        "## 1. Main Comparison at Matched FAR = 5%",
        "",
        "| Method | AUROC (all) | AUROC (pre-cong.) | TPR (all) | TPR (pre-cong.) | Isol. Ep. Det. | Isol. Lead tau (min) | All Ep. Det. | All Lead tau (min) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in methods:
        lines.append(
            f"| {m} | {_ms(m, 'auroc_all')} | {_ms(m, 'auroc_pre')} | {_ms(m, 'tpr_all')} | "
            f"{_ms(m, 'tpr_pre')} | {_ms(m, 'ep_det_iso')} | {_ms(m, 'lead_iso_min', '.1f')} | "
            f"{_ms(m, 'ep_det_all')} | {_ms(m, 'lead_all_min', '.1f')} |"
        )

    lines += [
        "",
        f"Note on paired statistical tests across `n = {seeds}` seeds: the exact two-sided Wilcoxon signed-rank "
        f"test has a minimum achievable `p`-value of `2 * (1/2)^{seeds} = {2 * (0.5 ** seeds):.4f}` when all "
        f"{seeds} seeds have the same sign.",
        "",
        "| Heart vs Baseline | p (AUROC all) | p (AUROC pre) | p (TPR all) | p (TPR pre) | p (Isol. Det.) | p (Isol. Lead tau) | p (All Lead tau) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for base in methods[1:]:
        pv = pvals[base]
        lines.append(
            f"| Heart vs {base} | {pv['auroc_all']:.4f} | {pv['auroc_pre']:.4f} | {pv['tpr_all']:.4f} | "
            f"{pv['tpr_pre']:.4f} | {pv['ep_det_iso']:.4f} | {pv['lead_iso_min']:.4f} | {pv['lead_all_min']:.4f} |"
        )

    lines += [
        "",
        "## 2. Online Rhythm Learning & Multi-Horizon Forecast RMSE",
        "",
        f"- Causal bus-load rhythm prior RMSE (`Pd` vs `U @ M_rhythm_prior`): "
        f"day 0 = `{daily[:, 0].mean():.3f}` MW -> day 1 = `{daily[:, 1].mean():.3f}` MW -> "
        f"days {warmup_days}..{days - 1} = `{daily[:, warmup_days:].mean():.3f}` MW.",
        "- Out-of-sample `max_loading` RMSE (days 7..29):",
        "",
        "| Horizon | Heart RMSE | Persistence RMSE |",
        "|---|---:|---:|",
    ]
    for h in (1, 4, 8):
        lines.append(
            f"| h={h} ({h * STEP_MIN} min) | {np.mean(h_rmse['Heart'][h]):.4f} | "
            f"{np.mean(h_rmse['Persistence'][h]):.4f} |"
        )

    lines += [
        "",
        "## 3. Stress & Anomaly Indicators (days 7..29)",
        "",
        f"- `arrhythmia` (standardized mode-rhythm deviation): normal median = `{np.mean([x['arr_normal'] for x in sr]):.2f}`, "
        f"demand spike mean = `{np.nanmean([x['arr_spike'] for x in sr]):.2f}`, "
        f"heatwave mean = `{np.nanmean([x['arr_heatwave'] for x in sr]):.2f}`.",
        f"- `voltage_stress` (drop in `sigma_min(J)` vs rolling baseline): normal median = `{np.mean([x['vs_normal'] for x in sr]):.2f}`, "
        f"congested mean = `{np.nanmean([x['vs_cong'] for x in sr]):.2f}`, "
        f"line outage mean = `{np.nanmean([x['vs_outage'] for x in sr]):.2f}`.",
        f"- `angle_spread` (`max(Va) - min(Va)` deg): normal mean = `{np.mean([x['ang_normal'] for x in sr]):.2f}` deg, "
        f"congested mean = `{np.nanmean([x['ang_cong'] for x in sr]):.2f}` deg.",
    ]

    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    # Plot 4-panel figure
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.5), constrained_layout=True)

    # Panel A: Daily rhythm convergence
    ax = axes[0, 0]
    days_x = np.arange(days)
    m_d = daily.mean(axis=0)
    s_d = daily.std(axis=0)
    ax.plot(days_x, m_d, color="#1b4f72", lw=2.0, label="Mean bus-load prior RMSE")
    ax.fill_between(days_x, m_d - s_d, m_d + s_d, color="#1b4f72", alpha=0.2)
    ax.axvline(warmup_days - 0.5, color="#7f8c8d", ls="--", lw=1.2, label=f"Warmup end (day {warmup_days})")
    ax.set_title("A. Causal Rhythm Learning Convergence (5 seeds)")
    ax.set_xlabel("Day")
    ax.set_ylabel("Pd Prior RMSE (MW)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.25)

    # Panel B: Pre-congestion ROC (Seed 0)
    ax = axes[0, 1]
    s0 = eval_out["sample_seed0"]
    colors = {"Heart": "#c0392b", "Persistence": "#2c3e50", "Kalman-Bus": "#2980b9", "Kalman-Line": "#27ae60"}
    if s0 is not None:
        for m in methods:
            fp, tp = s0["roc_pre"][m]
            auc_v = np.mean([r["auroc_pre"] for r in by_m[m]])
            ax.plot(fp, tp, color=colors[m], lw=1.8, label=f"{m} (mean AUC={auc_v:.3f})")
    ax.plot([0, 1], [0, 1], color="#bdc3c7", ls=":")
    ax.axvline(eval_out["far_target"], color="#7f8c8d", ls="--", lw=1.0, label=f"Matched FAR={far_pct}%")
    ax.set_xlim(0.0, 0.40)
    ax.set_ylim(0.0, 1.02)
    ax.set_title("B. Pre-Congestion ROC (Seed 0, uncongested steps)")
    ax.set_xlabel("False Alarm Rate")
    ax.set_ylabel("Pre-Congestion TPR")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.grid(alpha=0.25)

    # Panel C: Lead time & Pre-congestion TPR bars across 5 seeds
    ax = axes[1, 0]
    x = np.arange(len(methods))
    leads_m = [np.mean([r["lead_iso_min"] for r in by_m[m]]) for m in methods]
    leads_sd = [np.std([r["lead_iso_min"] for r in by_m[m]]) for m in methods]
    bars = ax.bar(x, leads_m, yerr=leads_sd, capsize=4, color=[colors[m] for m in methods], alpha=0.88)
    for b, val in zip(bars, leads_m):
        ax.text(b.get_x() + b.get_width() / 2, val + 2.0, f"{val:.1f}m", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(methods, fontsize=9)
    ax.set_ylabel("Mean Isolated Lead Time tau (min)")
    ax.set_title(f"C. Persistent Episode Onset Lead Time (FAR={far_pct}%)")
    ax.set_ylim(0, max(leads_m) + 22)
    ax.grid(axis="y", alpha=0.25)

    # Panel D: Sample congestion ramp trace (Seed 0, day 12.6..13.0)
    ax = axes[1, 1]
    if s0 is not None:
        sim0 = s0["sim"]
        hr0 = s0["heart"]
        warmup = warmup_days * STEPS_PER_DAY
        # Pick the first isolated evening ramp in days 10..20
        _, iso0 = _persistent_episode_starts(sim0["congested_persistent"], warmup)
        center = int(iso0[min(len(iso0) - 1, 2)]) if len(iso0) > 0 else warmup + 200
        lo, hi = max(warmup, center - 16), min(len(sim0["max_loading"]), center + 12)
        tx = (np.arange(lo, hi) - center) * STEP_MIN
        ax.plot(tx, sim0["max_loading"][lo:hi], color="#2c3e50", lw=2.0, label="Actual max_loading(t)")
        ax.plot(tx, hr0.risk[lo:hi], color="#c0392b", lw=1.8, label="Heart 2h upper-band risk(t)")
        ax.axhline(1.0, color="#7f8c8d", ls="--", lw=1.2, label="Thermal limit (1.0)")
        ax.axvline(0.0, color="#e67e22", ls=":", lw=1.5, label="Congestion onset (t=0)")
        ax.set_title("D. Example Pre-Onset Warning Trace (Seed 0)")
        ax.set_xlabel("Minutes relative to congestion onset")
        ax.set_ylabel("Line Loading (p.u.)")
        ax.legend(frameon=False, fontsize=8, loc="upper left")
        ax.grid(alpha=0.25)

    fig.savefig(png_path, dpi=160)
    plt.close(fig)
    return md_path, csv_path, png_path


def main():
    ap = argparse.ArgumentParser(description="HeartWeb Part 1 (Heart) causal evaluation.")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--warmup-days", type=int, default=7)
    ap.add_argument("--horizon", type=int, default=8)
    ap.add_argument("--far", type=float, default=0.05)
    args = ap.parse_args()

    out = evaluate_multi_seed(
        seeds=args.seeds,
        days=args.days,
        warmup_days=args.warmup_days,
        horizon=args.horizon,
        far_target=args.far,
        verbose=True,
    )
    md_path, _, _ = write_outputs(out, os.path.join(HERE, "results"))
    with open(md_path, encoding="utf-8") as fh:
        print("\n" + fh.read())


if __name__ == "__main__":
    main()
