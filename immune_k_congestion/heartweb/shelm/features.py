"""Causal tensors for the model: normalised channels, phasors (L1), energy and persistence (L2)."""
from __future__ import annotations

import numpy as np
from scipy.signal import lfilter

from .data import CHANNELS, H

PERIODS = (96, 48, 32, 24)                 # steps: 24 h, 12 h, 8 h, 6 h load-rhythm harmonics
PHASOR_CH = ("L_now", "L_heart", "sys_load")
LAMBDA = float(np.exp(-1.0 / 192))         # 2-day exponential window for the sliding DFT
E_ON = 0.85                                # persistence counter threshold on the energy E
FEAT_CH = CHANNELS + ("nbr_heart",)        # model inputs: cached channels + neighbour forecast
CI = {c: i for i, c in enumerate(FEAT_CH)}
HEART_CH = ("L_heart1", "L_heart2", "L_heart3", "L_heart")


def phasors(X: np.ndarray) -> np.ndarray:
    """Recursive sliding DFT. X (T, nl, C) -> complex (T, nl, len(PHASOR_CH)*len(PERIODS)).

    Z_t = lam Z_{t-1} + (1 - lam) x_t e^{-i w t}, then rotated by e^{i w (t+H)} so that
    2 Re(Z e^{-i phi}) with phi = 0 is the harmonic's value extrapolated to t+H. O(1) per step.
    """
    T = X.shape[0]
    t = np.arange(T)[:, None]
    out = []
    for c in PHASOR_CH:
        x = X[:, :, CI[c]].astype(np.float64)
        for p in PERIODS:
            w = 2 * np.pi / p
            z = lfilter([1 - LAMBDA], [1, -LAMBDA], x * np.exp(-1j * w * t), axis=0)
            out.append(2 * z * np.exp(1j * w * (t + H)))
    return np.stack(out, -1).astype(np.complex64)


def energy(X: np.ndarray, use_heart: bool = True):
    """L2 inputs: E = max(loading now, heart's loading forecast); T = consecutive steps with E > E_ON."""
    E = X[:, :, CI["L_now"]].copy()
    if use_heart:
        for c in HEART_CH:
            E = np.maximum(E, X[:, :, CI[c]])
    on = E > E_ON
    Tp = np.zeros_like(E)
    for t in range(E.shape[0]):
        Tp[t] = np.where(on[t], (Tp[t - 1] if t else 0) + 1, 0)
    return E.astype(np.float32), Tp.astype(np.float32)


def mask(d) -> np.ndarray:
    """Steps that are scored and trained on: after warm-up, before T-H, line not overloaded now, line in service."""
    T = d["X"].shape[0]
    m = ~d["over"] & ~d["line_out"].astype(bool)
    m[: int(d["start"])] = False
    m[T - H:] = False
    return m


def ignore(d) -> np.ndarray:
    """Steps with an overload in (t, t+H] that is not a qualifying onset (a short blip or a re-onset).
    An alarm there is not a false alarm in evaluate.py, so these steps are left out of training and of step AP."""
    over = d["over"]
    fut = np.zeros_like(over)
    for k in range(1, H + 1):
        fut[:-k] |= over[k:]
    return fut & (d["y"] == 0)


_ADJ = {}


def line_adjacency(case: str):
    """Boolean (nl, nl): lines that share a bus (self excluded)."""
    if case not in _ADJ:
        from heartweb.body import grid_case
        br = grid_case(case)[0]["branch"][:, :2].astype(int)
        A = (br[:, None, 0] == br[None, :, 0]) | (br[:, None, 0] == br[None, :, 1]) | \
            (br[:, None, 1] == br[None, :, 0]) | (br[:, None, 1] == br[None, :, 1])
        np.fill_diagonal(A, False)
        _ADJ[case] = A
    return _ADJ[case]


def add_nbr(X: np.ndarray, case: str = "case30", on: bool = True) -> np.ndarray:
    """Append nbr_heart: max heart forecast (any horizon) over lines sharing a bus. Zeros when off."""
    if not on:
        return np.concatenate([X, np.zeros(X.shape[:2] + (1,), X.dtype)], -1)
    hm = X[:, :, [CI[c] for c in HEART_CH]].max(-1)              # (T, nl)
    A = line_adjacency(case)
    nb = np.where(A[None], hm[:, None, :], -np.inf).max(-1)
    nb = np.where(np.isfinite(nb), nb, 0.0)
    return np.concatenate([X, nb[..., None].astype(X.dtype)], -1)


def pack(ds: dict, seeds, stats=None, use_heart=True, case="case30", nbr=False):
    """Stack seeds into sequence tensors of shape (seeds*lines, T, ...)."""
    Xs, Zs, Es, Ts, ys, tt, ms, mt, ws, li = [], [], [], [], [], [], [], [], [], []
    for s in seeds:
        d = ds[s]
        X = add_nbr(d["X"], case, nbr and use_heart)
        if not use_heart:
            for c in HEART_CH:
                X[:, :, CI[c]] = X[:, :, CI["L_now"]]
        Z = phasors(X)
        E, Tp = energy(X, use_heart)
        nl = X.shape[1]
        Xs.append(X.transpose(1, 0, 2)); Zs.append(Z.transpose(1, 0, 2))
        Es.append(E.T); Ts.append(Tp.T); ys.append(d["y"].T); tt.append(d["tte"].T)
        ms.append(mask(d).T); mt.append((mask(d) & ~ignore(d)).T); ws.append(np.repeat(d["wind"][None], nl, 0)); li.append(np.arange(nl))
    P = dict(X=np.concatenate(Xs), Z=np.concatenate(Zs), E=np.concatenate(Es), Tp=np.concatenate(Ts),
             y=np.concatenate(ys), tte=np.concatenate(tt), m=np.concatenate(ms), mt=np.concatenate(mt), wind=np.concatenate(ws),
             line=np.concatenate(li))
    if stats is None:
        m = P["m"]
        stats = dict(mu=P["X"][m].mean(0), sd=P["X"][m].std(0) + 1e-6,
                     zs=np.abs(P["Z"][m]).std(0) + 1e-6)
    P["Xn"] = ((P["X"] - stats["mu"]) / stats["sd"]).astype(np.float32)
    P["Zn"] = (P["Z"] / stats["zs"]).astype(np.complex64)
    return P, stats
