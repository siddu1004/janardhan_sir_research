"""Streaming (one step at a time) SHELM inference, to measure real per-step latency.

State per line: phasor registers Z (P complex), a J+1 ring buffer of the GL channels, the persistence
counter. Each step costs O(P + K*J) per line, independent of history length.
"""
from __future__ import annotations

import time

import numpy as np

from .features import FEAT_CH as CHANNELS
from .features import PERIODS, PHASOR_CH, LAMBDA, E_ON, CI, HEART_CH
from .model import GL_CH, J, gl_kernel
from .data import H


class OnlineSHELM:
    def __init__(self, model, stats, n_lines):
        import torch
        self.mu, self.sd, self.zs = stats["mu"], stats["sd"], stats["zs"]
        with torch.no_grad():
            self.k = gl_kernel(model.alpha()).numpy()           # (K, J+1)
            self.v = model.v.numpy(); self.w = model.w.numpy(); self.phi = model.phi.numpy()
            self.u = model.u.numpy(); self.b = float(model.b); self.c0 = float(model.c0)
            self.Phi = model.Phi.numpy(); self.kappa = float(model.log_kappa.exp()); self.T0 = float(model.log_T0.exp())
        self.use_gate, self.use_frac, self.use_phasor = model.use_gate, model.use_frac, model.use_phasor
        self.pc = [CI[c] for c in PHASOR_CH for _ in PERIODS]
        self.om = np.array([2 * np.pi / p for _ in PHASOR_CH for p in PERIODS])
        self.gi = [CHANNELS.index(c) for c in GL_CH]
        self.Z = np.zeros((n_lines, len(self.om)), complex)
        self.buf = np.zeros((n_lines, len(self.gi), J + 1))
        self.Tp = np.zeros(n_lines)
        self.t = 0

    def step(self, x):                                       # x (n_lines, C) raw channels at step t
        t = self.t
        self.Z = LAMBDA * self.Z + (1 - LAMBDA) * x[:, self.pc] * np.exp(-1j * self.om * t)
        zr = 2 * self.Z * np.exp(1j * self.om * (t + H)) / self.zs
        ph = zr.real * np.cos(self.phi) + zr.imag * np.sin(self.phi)
        xn = (x - self.mu) / self.sd
        self.buf = np.roll(self.buf, 1, axis=2); self.buf[:, :, 0] = xn[:, self.gi]
        D = (self.buf * self.k[None]).sum(-1) if self.use_frac else xn[:, self.gi]
        E = np.max(x[:, [CI["L_now"]] + [CI[c] for c in HEART_CH]], axis=1)
        self.Tp = np.where(E > E_ON, self.Tp + 1, 0)
        core = (ph * self.w).sum(-1) * self.use_phasor + (D * self.v).sum(-1) + (xn * self.u).sum(-1)
        G = (1 / (1 + np.exp(-(E - self.Phi) / self.kappa))) * (1 - np.exp(-self.Tp / self.T0)) if self.use_gate else 1.0
        self.t += 1
        return 1 / (1 + np.exp(-(self.b + G * core + (1 - G) * self.c0)))


def latency(model, stats, X):
    """X (T, n_lines, C). Returns scores (T, n_lines) and median / p99 ms per grid step (all lines)."""
    o = OnlineSHELM(model, stats, X.shape[1])
    out, dt = np.zeros(X.shape[:2]), []
    for t in range(X.shape[0]):
        t0 = time.perf_counter()
        out[t] = o.step(X[t].astype(np.float64))
        dt.append(time.perf_counter() - t0)
    dt = np.array(dt) * 1e3
    return out, float(np.median(dt)), float(np.quantile(dt, 0.99))
