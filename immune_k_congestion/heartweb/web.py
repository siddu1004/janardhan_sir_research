"""
HeartWeb Part 2 — Spider Web: Holographic Event Memory & Antigen Packets
=========================================================================
Observer-only module (zero extra AC power-flow calls). Reads `heartweb/body.py`
simulation arrays and encodes each operating point into a fixed-length Antigen Packet
(Parts A–C aligned with `ANTIGEN_PACKET_SPEC.md`), binds it to a unitary context phasor
via FFT circular convolution, and stores events with persistence-weighted writes so
1-step `wind` blips are written weakly and do not poison resonance recall.

Usage:  python -m heartweb.web --seeds 5 --days 30
Writes: heartweb/results/web_eval.md, web_eval.csv, web_eval.png
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from loadflow_nr import load_case30  # noqa: E402
from heartweb.body import BodyConfig, Event, STEPS_PER_DAY, grid_laplacian, simulate  # noqa: E402

EVENT_KINDS = ("wind", "heatwave", "demand_spike", "line_outage", "gen_trip")
REAL_KINDS = ("heatwave", "demand_spike", "line_outage", "gen_trip")
DIM = 64


# --------------------------------------------------------------------------- holographic algebra

def _normalize(v: np.ndarray) -> np.ndarray:
    nrm = float(np.linalg.norm(v))
    return v / nrm if nrm > 1e-12 else np.zeros_like(v)


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-12 or nb < 1e-12:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def make_unitary_key(raw: np.ndarray, dim: int = DIM, proj: Optional[np.ndarray] = None) -> np.ndarray:
    """Project `raw` into R^dim and normalize its FFT spectrum to unit magnitude (unitary HRR key)."""
    if proj is None:
        rng = np.random.default_rng(10007 + len(raw))
        proj = rng.standard_normal((dim, len(raw))) / np.sqrt(max(len(raw), 1))
    v = proj @ np.asarray(raw, dtype=float)
    F = np.fft.rfft(v, n=dim)
    mag = np.abs(F)
    F_unit = np.where(mag > 1e-12, F / np.maximum(mag, 1e-12), 1.0 + 0.0j)
    F_unit[0] = np.sign(np.real(F_unit[0])) or 1.0
    if dim % 2 == 0:
        F_unit[-1] = np.sign(np.real(F_unit[-1])) or 1.0
    k = np.fft.irfft(F_unit, n=dim)
    return _normalize(k)


def bind(a: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Circular convolution binding in frequency domain."""
    n = len(a)
    return np.fft.irfft(np.fft.rfft(a, n=n) * np.fft.rfft(k, n=n), n=n)


def unbind(mem: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Circular correlation (exact inverse for unitary keys)."""
    n = len(mem)
    return np.fft.irfft(np.fft.rfft(mem, n=n) * np.conj(np.fft.rfft(k, n=n)), n=n)


# --------------------------------------------------------------------------- antigen packet encoder

@dataclass
class GraphBasis:
    U: np.ndarray                 # (nb, nb) Laplacian eigenvectors
    base_pd: np.ndarray           # (nb,)
    proj_pep: np.ndarray          # (DIM, n_feat) fixed deterministic projection
    proj_ctx: np.ndarray          # (DIM, n_ctx) fixed deterministic projection


def build_graph_basis(case: Optional[dict] = None, dim: int = DIM) -> GraphBasis:
    if case is None:
        case = load_case30()
    L = grid_laplacian(case)
    _, U = np.linalg.eigh(L)
    # Peptide raw features: 8 low-freq mode devs + 8 high-freq mode devs + top-4 loading ratios
    #   + Part B (5) + Part C (7) = 32 compact fixed features
    n_feat = 32
    n_ctx = 8
    rng = np.random.default_rng(20261208)
    proj_pep = rng.standard_normal((dim, n_feat)) / np.sqrt(n_feat)
    proj_ctx = rng.standard_normal((dim, n_ctx)) / np.sqrt(n_ctx)
    return GraphBasis(U=U, base_pd=case["bus"][:, 2].copy(), proj_pep=proj_pep, proj_ctx=proj_ctx)


@dataclass
class StepPacket:
    t: int
    part_a: np.ndarray            # peptide raw (mode devs + loading summary)
    part_b: np.ndarray            # co-stimulation (max_loading, vmin, sigma_min, angle_spread, frac_stressed)
    part_c: np.ndarray            # cytokines (energies, ramp, n_out, n_trip, persist_norm)
    pep_vec: np.ndarray           # (DIM,) normalized holographic peptide
    ctx_key: np.ndarray           # (DIM,) unitary context key
    corridor: str                 # most stressed branch "from-to"
    persist_steps: int            # causal consecutive anomaly/stress steps <= t
    confirm: float = float("nan")  # co-stimulation Tb at t+1 (1-step latency); nan if t+1 unseen
    topo: bool = False            # line out or generator off at t


def _causal_pd_baseline(sim: Dict, t: int) -> np.ndarray:
    """Causal same-hour-of-day baseline from previous days (<= t - 1); falls back to recent mean."""
    Pd = sim["Pd"]
    if t >= STEPS_PER_DAY:
        idxs = [t - k * STEPS_PER_DAY for k in range(1, min(7, t // STEPS_PER_DAY) + 1)]
        return Pd[idxs].mean(axis=0)
    if t > 0:
        return Pd[max(0, t - 16):t].mean(axis=0)
    return Pd[0]


def _step_anomaly_flag(sim: Dict, t: int, pd_rel_dev: np.ndarray, pd_step_jump: np.ndarray) -> bool:
    """Causal anomaly trigger using only data <= t."""
    n_out = int(sim["line_out"][t].sum())
    n_trip = int((~sim["gen_on"][t]).sum())
    if n_out > 0 or n_trip > 0:
        return True
    if float(np.max(np.abs(pd_rel_dev))) > 0.14:
        return True
    if float(np.max(np.abs(pd_step_jump))) > 0.12:
        return True
    if float(sim["max_loading"][t]) > 0.98:
        return True
    return False


# co-stimulation (signal 2) constants, fixed in PROTOCOL_WEB_COSTIM.md before test seeds
COSTIM_TAU = 0.5
COSTIM_BETA = 2.0
COSTIM_TOPO = 6.0


def confirm_ratio(sim: Dict, t: int) -> float:
    """Signal 2: does the load jump at t survive to t+1?  Uses data <= t+1 (one 15-min step of latency).

    At the bus b with the largest jump into t, Tb = |P[t+1,b] - P[t-1,b]| / |P[t,b] - P[t-1,b]|.
    A blip that returns gives Tb ~ 0; a real change that stays gives Tb ~ 1 or more.
    """
    Pd = sim["Pd"]
    if t < 1 or t + 1 >= len(Pd):
        return float("nan")
    j = Pd[t] - Pd[t - 1]
    b = int(np.argmax(np.abs(j)))
    return float(abs(Pd[t + 1, b] - Pd[t - 1, b]) / max(abs(j[b]), 1e-9))


def build_step_packet(
    sim: Dict,
    t: int,
    basis: GraphBasis,
    persist_steps: Optional[int] = None,
) -> StepPacket:
    """Build fixed-length Antigen Packet (Parts A–C) strictly from `body.py` arrays (zero PF calls)."""
    Pd = sim["Pd"]
    pd_ref = _causal_pd_baseline(sim, t)
    pd_dev = Pd[t] - pd_ref
    pd_prev = Pd[t - 1] if t > 0 else Pd[0]
    pd_jump = Pd[t] - pd_prev
    denom = np.maximum(basis.base_pd, 1.0)
    pd_rel_dev = pd_dev / denom
    pd_rel_jump = pd_jump / denom

    if persist_steps is None:
        p_cnt = 0
        for s in range(t, max(-1, t - 12), -1):
            r_ref = _causal_pd_baseline(sim, s)
            r_prev = Pd[s - 1] if s > 0 else Pd[0]
            if _step_anomaly_flag(sim, s, (Pd[s] - r_ref) / denom, (Pd[s] - r_prev) / denom):
                p_cnt += 1
            else:
                break
        persist_steps = p_cnt

    # Graph-Fourier decomposition of load deviation & step jump
    m_dev = basis.U.T @ pd_rel_dev
    m_jmp = basis.U.T @ pd_rel_jump
    low_modes = m_dev[:8]
    high_modes = m_dev[-8:]
    low_energy = float(np.linalg.norm(m_dev[:6]))
    high_energy = float(np.linalg.norm(m_dev[6:]))
    jump_energy = float(np.linalg.norm(m_jmp))
    top4_load = np.sort(sim["loading"][t])[-4:]

    # Centered, scale-balanced peptide features so event types separate cleanly by mechanism:
    # - heatwave: slow wide low-mode excess + persistence
    # - demand_spike: localized high-mode excess + multi-step persistence
    # - wind: 1-step localized transient (high jump, low persistence=1, no topology fault)
    # - line_outage: n_out > 0 + voltage stress drop + flow redistribution
    # - gen_trip: n_trip > 0 + angle spread shift without Pd jump
    part_a = np.concatenate([
        low_modes * 4.0,
        high_modes * 4.0,
        (top4_load - 0.75) * 2.0,
    ]).astype(float)

    # Part B (5 centered co-stimulation features)
    max_l = float(sim["max_loading"][t]) if np.isfinite(sim["max_loading"][t]) else 1.0
    vmin = float(sim["vmin"][t]) if np.isfinite(sim["vmin"][t]) else 0.95
    smin = float(sim["sigma_min"][t]) if np.isfinite(sim["sigma_min"][t]) else 0.20
    ang_spread = (float(np.max(sim["Va"][t]) - np.min(sim["Va"][t])) - 6.0) / 4.0
    frac_stressed = float(np.mean(sim["loading"][t] >= 0.85)) * 4.0
    part_b = np.array([
        (max_l - 0.75) * 2.0,
        (0.97 - vmin) * 15.0,
        (0.215 - smin) * 35.0,
        ang_spread,
        frac_stressed,
    ], dtype=float)

    # Part C (7 cytokine features: spatial/temporal signature + persistence separation)
    hr = float(sim["hour"][t])
    h_sin = float(np.sin(2.0 * np.pi * hr / 24.0))
    h_cos = float(np.cos(2.0 * np.pi * hr / 24.0))
    wknd = 1.0 if bool(sim["weekend"][t]) else 0.0
    prev_ml = float(sim["max_loading"][t - 1]) if t > 0 else max_l
    ramp = (max_l - prev_ml) * 12.0
    n_out = float(sim["line_out"][t].sum())
    n_trip = float((~sim["gen_on"][t]).sum())
    is_persistent = 1.5 if persist_steps >= 2 else -1.5
    part_c = np.array([
        low_energy * 2.0,
        high_energy * 2.0,
        jump_energy * 2.0,
        ramp,
        n_out * 4.0,
        n_trip * 4.0,
        is_persistent,
    ], dtype=float)

    raw_pep = np.concatenate([part_a, part_b, part_c])  # length 32
    pep_vec = _normalize(basis.proj_pep @ raw_pep)

    dom_mode = float(np.argmax(np.abs(m_dev))) / max(len(m_dev), 1)
    raw_ctx = np.array([h_sin, h_cos, wknd, dom_mode, float(n_out > 0), float(n_trip > 0), low_energy, high_energy])
    ctx_key = make_unitary_key(raw_ctx, dim=basis.proj_ctx.shape[0], proj=basis.proj_ctx)

    k_max = int(np.argmax(sim["loading"][t]))
    corridor = f"{int(sim['branch_from'][k_max])}-{int(sim['branch_to'][k_max])}"
    return StepPacket(
        t=t, part_a=part_a, part_b=part_b, part_c=part_c,
        pep_vec=pep_vec, ctx_key=ctx_key, corridor=corridor, persist_steps=persist_steps,
        confirm=confirm_ratio(sim, t), topo=bool(n_out > 0 or n_trip > 0),
    )


# --------------------------------------------------------------------------- holographic web memory

@dataclass
class AnchorThread:
    kind: str
    corridor: str
    pep_vec: np.ndarray
    ctx_key: np.ndarray
    weight: float
    last_t: int
    hits: int = 1


@dataclass
class RecallResult:
    kind: str
    corridor: str
    similarity: float
    real_prob: float
    matched_anchor: bool
    best_real_kind: str = ""


class HolographicWeb:
    """Holographic event memory with persistence-weighted writes & fractional power-law forgetting."""

    def __init__(
        self,
        dim: int = DIM,
        use_persistence_weight: bool = True,
        wind_weight: float = 0.025,
        forgetting_gamma: float = 0.25,
        use_costim: bool = False,
    ):
        self.dim = dim
        self.use_persistence_weight = use_persistence_weight
        self.use_costim = bool(use_costim)
        self.wind_weight = float(wind_weight)
        self.forgetting_gamma = float(forgetting_gamma)

        self.global_trace = np.zeros(dim, dtype=float)
        self.trace_by_kind: Dict[str, np.ndarray] = {k: np.zeros(dim, dtype=float) for k in EVENT_KINDS}
        self.weight_by_kind: Dict[str, float] = {k: 0.0 for k in EVENT_KINDS}
        self.last_t_by_kind: Dict[str, int] = {k: 0 for k in EVENT_KINDS}
        self.anchors: List[AnchorThread] = []

        self.real_trace = np.zeros(dim, dtype=float)
        self.wind_trace = np.zeros(dim, dtype=float)
        self.write_weights_real: List[float] = []
        self.write_weights_wind: List[float] = []

    def compute_write_weight(self, duration_steps: int) -> float:
        """Persistence-weighted write: 1-step wind gets `wind_weight`, persistent >=4 steps gets 1.0."""
        if not self.use_persistence_weight:
            return 1.0
        if duration_steps <= 1:
            return self.wind_weight
        frac = min(1.0, (duration_steps - 1) / 3.0)
        return float(self.wind_weight + (1.0 - self.wind_weight) * frac)

    def _decay(self, age_steps: int) -> float:
        age_days = max(0.0, float(age_steps) / STEPS_PER_DAY)
        return float((1.0 + age_days) ** (-self.forgetting_gamma))

    def write(
        self,
        packet: StepPacket,
        kind: str,
        duration_steps: int,
        is_real: bool,
    ) -> float:
        w = self.compute_write_weight(duration_steps)
        bound = bind(packet.pep_vec, packet.ctx_key)

        if self.weight_by_kind[kind] > 0:
            dec = self._decay(packet.t - self.last_t_by_kind[kind])
            self.trace_by_kind[kind] *= dec
            self.weight_by_kind[kind] *= dec

        self.trace_by_kind[kind] += w * _normalize(bound)
        self.weight_by_kind[kind] += w
        self.last_t_by_kind[kind] = packet.t
        self.global_trace += w * bound

        if is_real:
            self.real_trace += w * bound
            self.write_weights_real.append(w)
        else:
            self.wind_trace += w * bound
            self.write_weights_wind.append(w)

        if w >= 0.50:
            merged = False
            for a in self.anchors:
                if a.kind == kind and a.corridor == packet.corridor and _cosine(a.pep_vec, packet.pep_vec) > 0.92:
                    a.pep_vec = _normalize(a.weight * a.pep_vec + w * packet.pep_vec)
                    a.weight += w
                    a.last_t = packet.t
                    a.hits += 1
                    merged = True
                    break
            if not merged:
                self.anchors.append(AnchorThread(
                    kind=kind, corridor=packet.corridor,
                    pep_vec=packet.pep_vec.copy(), ctx_key=packet.ctx_key.copy(),
                    weight=w, last_t=packet.t,
                ))
        return w

    def query(self, packet: StepPacket) -> RecallResult:
        """Resonance recall combining unbound holographic class traces + anchor threads."""
        scores: Dict[str, float] = {}
        for k in EVENT_KINDS:
            if self.weight_by_kind[k] <= 1e-9:
                scores[k] = -1.0
                continue
            recalled = unbind(self.trace_by_kind[k], packet.ctx_key)
            scores[k] = _cosine(recalled, packet.pep_vec)

        best_anchor: Optional[AnchorThread] = None
        best_a_sim = -1.0
        anchor_class_best: Dict[str, float] = {}
        for a in self.anchors:
            dec = self._decay(packet.t - a.last_t)
            sim_a = _cosine(a.pep_vec, packet.pep_vec) * (0.85 + 0.15 * dec)
            if sim_a > anchor_class_best.get(a.kind, -1.0):
                anchor_class_best[a.kind] = sim_a
            if sim_a > best_a_sim:
                best_a_sim = sim_a
                best_anchor = a

        combined: Dict[str, float] = {}
        for k in EVENT_KINDS:
            h_sc = scores[k]
            a_sc = anchor_class_best.get(k, h_sc)
            combined[k] = 0.55 * h_sc + 0.45 * a_sc

        pred_kind = max(combined, key=lambda k: combined[k])
        pred_sim = float(combined[pred_kind])
        best_real_sim = max(combined[k] for k in REAL_KINDS)
        wind_sim = combined["wind"]

        margin = best_real_sim - wind_sim
        if self.use_costim:
            logit = 4.5 * margin
            if np.isfinite(packet.confirm):
                logit += COSTIM_BETA * float(np.clip(np.log(max(packet.confirm, 1e-6) / COSTIM_TAU), -3.0, 3.0))
            if packet.topo:
                logit += COSTIM_TOPO
        elif self.use_persistence_weight:
            logit = 4.5 * margin + 1.8 * (min(packet.persist_steps, 4) - 1.5)
        else:
            logit = 4.5 * margin
        real_prob = float(1.0 / (1.0 + np.exp(-np.clip(logit, -20.0, 20.0))))

        matched_anchor = bool(best_anchor is not None and best_a_sim >= 0.65)
        corridor = best_anchor.corridor if (matched_anchor and best_anchor.kind == pred_kind) else packet.corridor
        return RecallResult(
            kind=pred_kind,
            corridor=corridor,
            similarity=pred_sim,
            real_prob=real_prob,
            matched_anchor=matched_anchor,
            best_real_kind=max(REAL_KINDS, key=lambda k: combined[k]),
        )

    def real_energy_fraction(self) -> float:
        e_real = float(np.dot(self.real_trace, self.real_trace))
        e_wind = float(np.dot(self.wind_trace, self.wind_trace))
        return e_real / max(e_real + e_wind, 1e-12)


# --------------------------------------------------------------------------- evaluation CLI

def _binary_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    pos = scores[y_true == 1]
    neg = scores[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    diffs = pos[:, None] - neg[None, :]
    return float(np.mean(diffs > 0) + 0.5 * np.mean(diffs == 0))


def _macro_f1(y_true: List[str], y_pred: List[str], classes: Tuple[str, ...]) -> float:
    f1s = []
    for c in classes:
        tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == c and yp == c)
        fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt != c and yp == c)
        fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == c and yp != c)
        if tp + fp + fn == 0:
            continue
        prec = tp / max(tp + fp, 1)
        rec = tp / max(tp + fn, 1)
        f1s.append(2.0 * prec * rec / max(prec + rec, 1e-12))
    return float(np.mean(f1s)) if f1s else 0.0


def _eval_packets(sim: Dict, events: List[Event], basis: GraphBasis) -> List[Tuple[Event, StepPacket]]:
    out = []
    for ev in events:
        dur = max(1, ev.end - ev.start)
        obs_t = min(ev.end - 1, ev.start + min(dur - 1, 2))
        if obs_t < len(sim["t_hours"]):
            # persistence must be measured causally at obs_t; passing the true event
            # duration here leaked the label (wind is 1 step by construction)
            out.append((ev, build_step_packet(sim, obs_t, basis, persist_steps=None)))
    return out


def _score_predictions(
    seed: int,
    eval_split: str,
    mode_pw: bool,
    web: HolographicWeb,
    y_true: List[str],
    y_pred: List[str],
    is_real_true: List[int],
    real_probs: List[float],
) -> dict:
    acc_all = float(np.mean([yt == yp for yt, yp in zip(y_true, y_pred)])) if y_true else 0.0
    real_pairs = [(yt, yp) for yt, yp in zip(y_true, y_pred) if yt != "wind"]
    acc_real = float(np.mean([yt == yp for yt, yp in zip([p[0] for p in real_pairs], [p[1] for p in real_pairs])])) if real_pairs else 0.0
    f1_all = _macro_f1(y_true, y_pred, EVENT_KINDS)
    f1_real = _macro_f1([yt for yt, _ in real_pairs], [yp for _, yp in real_pairs], REAL_KINDS)
    auroc_rw = _binary_auroc(np.array(is_real_true), np.array(real_probs))
    wind_fp = float(np.mean([rp >= 0.5 for r, rp in zip(is_real_true, real_probs) if r == 0])) if any(r == 0 for r in is_real_true) else 0.0
    w_wind_mean = float(np.mean(web.write_weights_wind)) if web.write_weights_wind else 0.0
    w_real_mean = float(np.mean(web.write_weights_real)) if web.write_weights_real else 1.0
    return {
        "eval_split": eval_split,
        "seed": seed,
        "mode": "Persistence-weighted" if mode_pw else "Unweighted (ablation)",
        "n_eval": len(y_true),
        "n_real_eval": len(real_pairs),
        "acc_all": acc_all,
        "acc_real": acc_real,
        "macro_f1_all": f1_all,
        "macro_f1_real": f1_real,
        "auroc_real_vs_wind": auroc_rw,
        "wind_false_real_rate": wind_fp,
        "w_wind_mean": w_wind_mean,
        "w_real_mean": w_real_mean,
        "w_ratio": w_wind_mean / max(w_real_mean, 1e-12),
        "real_trace_energy_frac": web.real_energy_fraction(),
    }


def evaluate_seed(seed: int, days: int, use_persistence_weight: bool, basis: GraphBasis) -> dict:
    sim = simulate(BodyConfig(seed=seed, days=days), verbose=False)
    split_t = (days // 2) * STEPS_PER_DAY
    web = HolographicWeb(dim=DIM, use_persistence_weight=use_persistence_weight)

    y_true: List[str] = []
    y_pred: List[str] = []
    is_real_true: List[int] = []
    real_probs: List[float] = []

    for ev, pkt in _eval_packets(sim, sim["_events"], basis):
        dur = max(1, ev.end - ev.start)
        if ev.start < split_t:
            web.write(pkt, ev.kind, duration_steps=dur, is_real=ev.real)
        else:
            res = web.query(pkt)
            y_true.append(ev.kind)
            y_pred.append(res.kind)
            is_real_true.append(1 if ev.real else 0)
            real_probs.append(res.real_prob)
            web.write(pkt, ev.kind, duration_steps=dur, is_real=ev.real)

    return _score_predictions(seed, "online_day15_29", use_persistence_weight, web, y_true, y_pred, is_real_true, real_probs)


def run_evaluation(n_seeds: int = 5, days: int = 30) -> str:
    basis = build_graph_basis(load_case30(), dim=DIM)
    sims = [simulate(BodyConfig(seed=sd, days=days), verbose=False) for sd in range(n_seeds)]
    pkts_by_seed = [_eval_packets(s, s["_events"], basis) for s in sims]

    rows = []
    # 1. Single-seed online replay (days 0..14 -> days 15..29)
    for mode_pw in (True, False):
        for sd in range(n_seeds):
            rows.append(evaluate_seed(sd, days, mode_pw, basis))

    # 2. Leave-one-seed-out across the 5 grids (all 5 event classes populated in memory)
    for mode_pw in (True, False):
        for sd_test in range(n_seeds):
            web = HolographicWeb(dim=DIM, use_persistence_weight=mode_pw)
            for sd_tr in range(n_seeds):
                if sd_tr == sd_test:
                    continue
                for ev, pkt in pkts_by_seed[sd_tr]:
                    web.write(pkt, ev.kind, duration_steps=max(1, ev.end - ev.start), is_real=ev.real)
            y_true, y_pred, is_real_true, real_probs = [], [], [], []
            for ev, pkt in pkts_by_seed[sd_test]:
                res = web.query(pkt)
                y_true.append(ev.kind)
                y_pred.append(res.kind)
                is_real_true.append(1 if ev.real else 0)
                real_probs.append(res.real_prob)
            rows.append(_score_predictions(sd_test, "cross_seed_loso", mode_pw, web, y_true, y_pred, is_real_true, real_probs))

    res_dir = os.path.join(HERE, "results")
    os.makedirs(res_dir, exist_ok=True)
    csv_path = os.path.join(res_dir, "web_eval.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    def agg(split_name: str, mode_name: str, key: str) -> Tuple[float, float]:
        vals = np.array([r[key] for r in rows if r["eval_split"] == split_name and r["mode"] == mode_name], dtype=float)
        return float(np.nanmean(vals)), float(np.nanstd(vals))

    modes = ("Persistence-weighted", "Unweighted (ablation)")
    lines = [
        f"# HeartWeb Part 2 (Web) Evaluation — {n_seeds} seeds x {days} days",
        "",
        "Synthetic data disclosure: all trajectories come from `heartweb/body.py` on IEEE 30-bus (`case30`, synthetic area rhythms and events). "
        "Observer-only (zero extra AC power-flow calls).",
        "",
        "## 1. Single-Seed Online Replay (days 0..14 write -> days 15..29 recall)",
        "",
        "| Mode | All-Class Acc | Real-Event Acc | Macro-F1 (all) | Macro-F1 (real) | Real-vs-Wind AUROC | Wind False-Real Rate | Write Ratio `w_wind/w_real` | Real Trace Energy Frac |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for sp, sec in (("online_day15_29", None), ("cross_seed_loso", "## 2. Leave-One-Seed-Out Across Grids (4 train seeds -> 1 held-out seed)")):
        if sec is not None:
            lines += [
                "",
                sec,
                "",
                "| Mode | All-Class Acc | Real-Event Acc | Macro-F1 (all) | Macro-F1 (real) | Real-vs-Wind AUROC | Wind False-Real Rate | Write Ratio `w_wind/w_real` | Real Trace Energy Frac |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        for m in modes:
            aa = agg(sp, m, "acc_all")
            ar = agg(sp, m, "acc_real")
            fa = agg(sp, m, "macro_f1_all")
            fr = agg(sp, m, "macro_f1_real")
            au = agg(sp, m, "auroc_real_vs_wind")
            wf = agg(sp, m, "wind_false_real_rate")
            wr = agg(sp, m, "w_ratio")
            re = agg(sp, m, "real_trace_energy_frac")
            lines.append(
                f"| {m} | {aa[0]:.3f} +/- {aa[1]:.3f} | {ar[0]:.3f} +/- {ar[1]:.3f} | "
                f"{fa[0]:.3f} +/- {fa[1]:.3f} | {fr[0]:.3f} +/- {fr[1]:.3f} | "
                f"{au[0]:.3f} +/- {au[1]:.3f} | {wf[0]:.3f} +/- {wf[1]:.3f} | "
                f"{wr[0]:.3f} | {re[0]:.3f} +/- {re[1]:.3f} |"
            )
    lines += ["", "![web_eval](web_eval.png)", ""]
    md_path = os.path.join(res_dir, "web_eval.md")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.3), dpi=150)
    metrics = ["acc_all", "acc_real", "macro_f1_all", "auroc_real_vs_wind"]
    labels = ["All Acc", "Real Acc", "Macro-F1", "Real/Wind\nAUROC"]
    x = np.arange(len(metrics))
    bw = 0.34
    for i, (m, col) in enumerate(zip(modes, ("#0f766e", "#9ca3af"))):
        vals = [agg("cross_seed_loso", m, k)[0] for k in metrics]
        errs = [agg("cross_seed_loso", m, k)[1] for k in metrics]
        ax[0].bar(x + (i - 0.5) * bw, vals, bw, yerr=errs, label=m, color=col, alpha=0.88, capsize=3)
    ax[0].set_xticks(x); ax[0].set_xticklabels(labels, fontsize=8.5)
    ax[0].set_ylim(0, 1.12); ax[0].set_ylabel("Score")
    ax[0].set_title("(a) Repeat Event Resonance Recall (5-Seed LOSO)", fontweight="bold")
    ax[0].legend(fontsize=8); ax[0].grid(axis="y", alpha=0.3)

    m2 = ["wind_false_real_rate", "w_ratio", "real_trace_energy_frac"]
    l2 = ["Wind False-Real\nRate (lower better)", "Write Weight\nRatio w_wind/w_real", "Real Event Trace\nEnergy Fraction"]
    x2 = np.arange(len(m2))
    for i, (m, col) in enumerate(zip(modes, ("#0f766e", "#9ca3af"))):
        vals = [agg("cross_seed_loso", m, k)[0] for k in m2]
        ax[1].bar(x2 + (i - 0.5) * bw, vals, bw, label=m, color=col, alpha=0.88)
    ax[1].set_xticks(x2); ax[1].set_xticklabels(l2, fontsize=8)
    ax[1].set_ylim(0, 1.12); ax[1].set_ylabel("Ratio / Fraction")
    ax[1].set_title("(b) Wind Rejection & Trace Non-Poisoning", fontweight="bold")
    ax[1].legend(fontsize=8); ax[1].grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(os.path.join(res_dir, "web_eval.png"))
    plt.close(fig)
    return md_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    md_path = run_evaluation(n_seeds=a.seeds, days=a.days)
    print(open(md_path, encoding="utf-8").read())


if __name__ == "__main__":
    main()
