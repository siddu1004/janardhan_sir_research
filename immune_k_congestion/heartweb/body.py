"""
HeartWeb Part 0 — the body: a multi-day, 15-minute time series of the IEEE 30-bus grid
with ONE load rhythm per area, real events and "wind", and a power flow at every step.

Biology -> grid
  heart chambers         -> areas found from the grid's own modes (Laplacian spectral clustering)
  each chamber's beat     -> each area's daily/weekly load rhythm (residential / commercial / industrial)
  wind on the web         -> one-step load blips (not real; written as real=False)
  butterfly in the web    -> persistent events: heatwave, demand spike, line outage, generator trip

The rhythms are built from smooth bumps, NOT from sinusoids, so a Fourier model has to learn them
rather than being handed the answer.

Dispatch: market-style economic dispatch on cost only (equal incremental cost, generator limits,
network ignored); the slack generator covers losses. Congestion then appears naturally at peaks,
which is what the operator (and later the heart) must anticipate.

Usage:  python -m heartweb.body --seed 0 --days 30
Writes: heartweb/data/body_s<seed>.npz, body_s<seed>_events.json, heartweb/results/body_s<seed>.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from typing import Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from loadflow_nr import load_case30, load_case57, load_case118, prepare_network, run_pf, PowerFlowError  # noqa: E402
from congestion import PAPER_COST, make_outage_case  # noqa: E402

STEP_MIN = 15
STEPS_PER_DAY = 24 * 60 // STEP_MIN
AREA_TYPES = ("residential", "industrial", "commercial")


# --------------------------------------------------------------------------- areas (heart chambers)

def grid_laplacian(case) -> np.ndarray:
    """Susceptance-weighted Laplacian of the in-service network (bus order of case['bus'])."""
    net = prepare_network(case)
    nb = net["nb"]
    w = np.abs(np.imag(1.0 / (net["rows"][:, 2] + 1j * net["rows"][:, 3])))
    L = np.zeros((nb, nb))
    for f, t, wk in zip(net["f"], net["t"], w):
        L[f, t] -= wk
        L[t, f] -= wk
        L[f, f] += wk
        L[t, t] += wk
    return L


def find_areas(case, k: int = 3) -> np.ndarray:
    """Spectral clustering on the normalised Laplacian; deterministic k-means (farthest-point init).
    Returns area index per bus, areas ordered by total base load (largest first)."""
    L = grid_laplacian(case)
    d = np.sqrt(np.maximum(np.diag(L), 1e-12))
    Ln = L / d[:, None] / d[None, :]
    _, vec = np.linalg.eigh(Ln)
    X = vec[:, 1:k + 1]
    X = X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
    centers = [X[0]]
    for _ in range(1, k):
        dist = np.min([np.sum((X - c) ** 2, axis=1) for c in centers], axis=0)
        centers.append(X[int(np.argmax(dist))])
    C = np.array(centers)
    lab = np.zeros(len(X), int)
    for _ in range(100):
        lab = np.argmin(((X[:, None, :] - C[None]) ** 2).sum(-1), axis=1)
        newC = np.array([X[lab == j].mean(0) if np.any(lab == j) else C[j] for j in range(k)])
        if np.allclose(newC, C):
            break
        C = newC
    pd = case["bus"][:, 2]
    order = np.argsort([-pd[lab == j].sum() for j in range(k)])
    remap = {int(old): new for new, old in enumerate(order)}
    return np.array([remap[int(x)] for x in lab])


# --------------------------------------------------------------------------- rhythms (heartbeats)

def _g(h, mu, sd):
    """Gaussian bump on the 24 h circle."""
    d = np.minimum(np.abs(h - mu), 24 - np.abs(h - mu))
    return np.exp(-0.5 * (d / sd) ** 2)


def _plateau(h, start, end, edge=1.0):
    return 1 / (1 + np.exp(-(h - start) / edge * 4)) - 1 / (1 + np.exp(-(h - end) / edge * 4))


def _raw_shape(kind: str, hour: np.ndarray, weekend: np.ndarray) -> np.ndarray:
    if kind == "residential":
        wd = 0.50 + 0.22 * _g(hour, 7.5, 1.2) + 0.48 * _g(hour, 19.5, 2.0) + 0.10 * _g(hour, 13, 3)
        we = 0.56 + 0.18 * _g(hour, 10.0, 2.5) + 0.44 * _g(hour, 19.5, 2.2)
    elif kind == "commercial":
        wd = 0.40 + 0.58 * _plateau(hour, 8.5, 18.5, 1.2) + 0.06 * _g(hour, 13, 2)
        we = 0.40 + 0.22 * _plateau(hour, 10, 17, 1.2)
    elif kind == "industrial":
        wd = 0.68 + 0.30 * _plateau(hour, 6, 22, 0.8) + 0.03 * _g(hour, 14, 4)
        we = 0.62 + 0.12 * _plateau(hour, 6, 18, 0.8)
    else:
        raise ValueError(kind)
    w = np.asarray(weekend, float)          # 0 = weekday, 1 = weekend, fractions blend the two
    return (1 - w) * wd + w * we


def area_shape(kind: str, hour: np.ndarray, weekend: np.ndarray) -> np.ndarray:
    """Per-unit daily shape of an area (weekday peak = 1.0)."""
    hh = np.linspace(0, 24, 289)
    peak = _raw_shape(kind, hh, np.zeros_like(hh, bool)).max()
    return _raw_shape(kind, hour, weekend) / peak


# --------------------------------------------------------------------------- dispatch

def economic_dispatch(demand: float, coeffs, pmin: np.ndarray, pmax: np.ndarray, online: np.ndarray) -> np.ndarray:
    """Equal incremental cost (quadratic costs), limits respected, network ignored."""
    a = np.array([c[0] for c in coeffs])
    b = np.array([c[1] for c in coeffs])
    lo, hi = 0.0, 1000.0
    pg = np.zeros(len(a))
    for _ in range(80):
        lam = 0.5 * (lo + hi)
        pg = np.where(online, np.clip((lam - b) / (2 * a), pmin, pmax), 0.0)
        if pg.sum() < demand:
            lo = lam
        else:
            hi = lam
    return pg


# --------------------------------------------------------------------------- events

@dataclass
class Event:
    kind: str            # wind | heatwave | demand_spike | line_outage | gen_trip
    start: int           # step index
    end: int             # exclusive
    target: int          # bus index / area index / branch index / gen index
    magnitude: float     # fractional load change (load events); 0 for outages/trips
    real: bool           # False only for wind


@dataclass
class BodyConfig:
    seed: int = 0
    days: int = 30
    line_limit: float = 30.0          # MW, both ends (same as Paper 1)
    peak_scale: float = 1.10          # weekday peak vs case30 base load; calibrated: ~5.5% steps congested
    growth_per_day: float = 0.002     # slow load growth
    weather_sd: float = 0.025         # day-to-day area factor (AR(1))
    noise_sd: float = 0.015           # bus-level OU noise
    noise_tau_h: float = 1.0
    wind_per_day: float = 4.0
    n_heatwave: int = 3
    n_spike: int = 4
    n_outage: int = 3
    n_trip: int = 2
    loss_guess: float = 0.03
    case: str = "case30"              # case30 | case57 | case118 (SHELM v3: other test systems)
    synthetic_only: bool = False      # True: synthetic rhythms even for seeds >= REAL_SEED0 (pre-13109db
                                      # behaviour; used only to rebuild the committed line ratings, seed 999)


_CASES: Dict[str, tuple] = {}


def grid_case(name: str = "case30"):
    """(case, quadratic cost coefficients, safe outage lines); cached per process.
    case30 uses the paper's Table 1 costs; 57/118 use their PyPower gencost (c2 floored at 1e-6)."""
    if name not in _CASES:
        case = {"case30": load_case30, "case57": load_case57, "case118": load_case118}[name]()
        coeffs = PAPER_COST if name == "case30" else [(max(a, 1e-6), b, c) for a, b, c in case["coeffs"]]
        _CASES[name] = (case, coeffs, _safe_outage_lines(case))
    case, coeffs, safe = _CASES[name]
    return {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}, coeffs, safe


def _safe_outage_lines(case) -> List[int]:
    """Branches whose single outage keeps the grid connected and the base power flow converging."""
    nb = len(case["bus"])
    idx = {int(b): i for i, b in enumerate(case["bus"][:, 0])}
    out = []
    for k in range(len(case["branch"])):
        adj = [[] for _ in range(nb)]
        for j, r in enumerate(case["branch"]):
            if j == k or r[10] <= 0:
                continue
            f, t = idx[int(r[0])], idx[int(r[1])]
            adj[f].append(t)
            adj[t].append(f)
        seen, stack = {0}, [0]
        while stack:
            for v in adj[stack.pop()]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        if len(seen) != nb:
            continue
        try:
            run_pf(make_outage_case(case, [k]))
            out.append(k)
        except PowerFlowError:
            pass
    return out


def schedule_events(cfg: BodyConfig, case, rng: np.random.Generator) -> List[Event]:
    T = cfg.days * STEPS_PER_DAY
    load_buses = np.where(case["bus"][:, 2] > 0)[0]
    ev: List[Event] = []
    for _ in range(rng.poisson(cfg.wind_per_day * cfg.days)):
        s = int(rng.integers(0, T))
        ev.append(Event("wind", s, s + 1, int(rng.choice(load_buses)),
                        float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.30)), False))
    days = rng.choice(np.arange(1, cfg.days), size=min(cfg.n_heatwave, cfg.days - 1), replace=False)
    for d in days:  # residential or commercial area, whole day, strongest in the afternoon/evening
        tgt = int(rng.choice([AREA_TYPES.index("residential"), AREA_TYPES.index("commercial")]))
        ev.append(Event("heatwave", int(d) * STEPS_PER_DAY, (int(d) + 1) * STEPS_PER_DAY, tgt,
                        float(rng.uniform(0.10, 0.16)), True))
    for _ in range(cfg.n_spike):
        s = int(rng.integers(0, T - 12))
        ev.append(Event("demand_spike", s, s + int(rng.integers(4, 13)), int(rng.choice(load_buses)),
                        float(rng.uniform(0.20, 0.35)), True))
    safe = grid_case(cfg.case)[2]
    for _ in range(cfg.n_outage):
        s = int(rng.integers(0, T - 24))
        ev.append(Event("line_outage", s, s + int(rng.integers(8, 25)), int(rng.choice(safe)), 0.0, True))
    ref_bus = int(case["bus"][case["bus"][:, 1] == 3, 0][0])
    tripable = [g for g in range(len(case["gen"])) if int(case["gen"][g, 0]) != ref_bus]
    for _ in range(cfg.n_trip):
        s = int(rng.integers(0, T - 16))
        ev.append(Event("gen_trip", s, s + int(rng.integers(4, 17)), int(rng.choice(tripable)), 0.0, True))
    return sorted(ev, key=lambda e: e.start)


# --------------------------------------------------------------------------- simulation

REAL_SEED0 = 500   # seeds >= 500 replace the synthetic rhythms by recorded demand


def real_shape(t_h: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Recorded England & Wales half-hourly demand, 5 June - 27 August 2000 (Taylor 2003, shipped with
    pmdarima), interpolated to the 15-min grid from a random start, scaled so the 95th percentile of the
    daily peaks is 1.0 (the synthetic shapes have weekday peak 1.0). The same series drives all areas."""
    from pmdarima.datasets import load_taylor
    y = np.asarray(load_taylor(), float)
    hrs = np.arange(len(y)) * 0.5
    span = t_h[-1] + 0.5
    start = float(rng.integers(0, int((hrs[-1] - span) // 24))) * 24.0
    prof = np.interp(t_h + start, hrs, y)
    peaks = prof[: len(prof) // 96 * 96].reshape(-1, 96).max(axis=1)
    prof = prof / np.percentile(peaks, 95)
    return np.stack([prof] * 3)


def simulate(cfg: BodyConfig, verbose: bool = True) -> Dict:
    rng = np.random.default_rng(cfg.seed)
    case, coeffs, _ = grid_case(cfg.case)
    nb, ng, nl = len(case["bus"]), len(case["gen"]), len(case["branch"])
    areas = find_areas(case, 3)
    base_pd, base_qd = case["bus"][:, 2].copy(), case["bus"][:, 3].copy()
    T = cfg.days * STEPS_PER_DAY
    t_h = np.arange(T) * STEP_MIN / 60.0
    hour, day = t_h % 24, (t_h // 24).astype(int)
    weekend = (day % 7) >= 5
    # weekday/weekend weight, blended linearly over the 2 h around each midnight (no jump)
    knots = np.ravel([[d * 24 + 1.0, (d + 1) * 24 - 1.0] for d in range(cfg.days)])
    vals = np.repeat(((np.arange(cfg.days) % 7) >= 5).astype(float), 2)
    weekend_w = np.interp(t_h, knots, vals)

    # rhythm per area, weather per area-day, growth
    shape = np.stack([area_shape(AREA_TYPES[a], hour, weekend_w) for a in range(3)])        # (3, T)
    if cfg.seed >= REAL_SEED0 and not cfg.synthetic_only:   # real-load mode: every area follows recorded demand (see real_shape)
        shape = real_shape(t_h, rng)
    weather = np.ones((3, cfg.days))
    for a in range(3):
        x = 0.0
        for d in range(cfg.days):
            x = 0.6 * x + rng.normal(0, cfg.weather_sd)
            weather[a, d] = 1 + x
    growth = 1 + cfg.growth_per_day * t_h / 24
    # weather is set per day at noon and interpolated, so there is no jump at midnight
    noon = np.arange(cfg.days) + 0.5
    weather_t = np.stack([np.interp(t_h / 24, noon, weather[a]) for a in range(3)])
    area_mult = shape * weather_t * growth[None, :] * cfg.peak_scale                      # (3, T)

    # bus OU noise
    phi = np.exp(-(STEP_MIN / 60) / cfg.noise_tau_h)
    noise = np.zeros((T, nb))
    for t in range(1, T):
        noise[t] = phi * noise[t - 1] + cfg.noise_sd * np.sqrt(1 - phi ** 2) * rng.standard_normal(nb)

    events = schedule_events(cfg, case, rng)
    load_ev = np.zeros((T, nb))
    outages: List[List[int]] = [[] for _ in range(T)]
    trips: List[List[int]] = [[] for _ in range(T)]
    for e in events:
        sl = slice(e.start, min(e.end, T))
        if e.kind in ("wind", "demand_spike"):
            load_ev[sl, e.target] += e.magnitude
        elif e.kind == "heatwave":
            bump = 0.4 + 0.6 * _g(hour[sl], 17.0, 4.0)
            load_ev[sl, :] += np.where(areas[None, :] == e.target, e.magnitude * bump[:, None], 0.0)
        elif e.kind == "line_outage":
            for t in range(sl.start, sl.stop):
                outages[t].append(e.target)
        elif e.kind == "gen_trip":
            for t in range(sl.start, sl.stop):
                trips[t].append(e.target)

    mult = area_mult[areas, :].T * (1 + noise) * (1 + load_ev)                             # (T, nb)
    Pd = base_pd[None, :] * mult
    Qd = base_qd[None, :] * mult

    pmin, pmax = case["gen"][:, 9], case["gen"][:, 8]
    out = {k: np.zeros(s) for k, s in {
        "Vm": (T, nb), "Va": (T, nb), "Pg": (T, ng), "Qg": (T, ng),
        "Pf": (T, nl), "Pt": (T, nl), "loading": (T, nl), "sigma_min": (T,), "max_loading": (T,),
        "vmin": (T,), "converged": (T,)}.items()}
    nets: Dict[tuple, tuple] = {}
    V_prev = None
    t0 = time.perf_counter()
    for t in range(T):
        key = (tuple(sorted(set(outages[t]))), tuple(sorted(set(trips[t]))))
        if key not in nets:
            c_t = make_outage_case(case, list(key[0])) if key[0] else case
            if key[1]:
                c_t = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in c_t.items()}
                c_t["gen"][list(key[1]), 7] = 0.0
            nets[key] = (c_t, prepare_network(c_t))
        c_t, net = nets[key]
        online = c_t["gen"][:, 7] > 0
        pg = economic_dispatch(Pd[t].sum() * (1 + cfg.loss_guess), coeffs, pmin, pmax, online)
        try:
            r = run_pf(c_t, pg=pg, pd_override=Pd[t], qd_override=Qd[t], net=net, V_init=V_prev,
                       return_jacobian=True)
        except PowerFlowError:
            out["max_loading"][t] = np.nan
            out["sigma_min"][t] = np.nan
            out["vmin"][t] = np.nan
            continue
        V_prev = r["V"]
        fl = r["flows"]
        on = np.where(c_t["branch"][:, 10] > 0)[0]
        Pf = np.zeros(nl)
        Pt = np.zeros(nl)
        Pf[on], Pt[on] = fl["Pf"], fl["Pt"]
        load = np.maximum(np.abs(Pf), np.abs(Pt)) / cfg.line_limit
        out["Vm"][t], out["Va"][t] = r["Vm"], r["Va_deg"]
        out["Pg"][t], out["Qg"][t] = r["Pg"], r["Qg"]
        out["Pf"][t], out["Pt"][t], out["loading"][t] = Pf, Pt, load
        out["max_loading"][t] = load.max()
        out["vmin"][t] = r["Vm"].min()
        out["sigma_min"][t] = np.linalg.svd(r["_nr_state"]["J"], compute_uv=False).min()
        out["converged"][t] = 1
    if verbose:
        print(f"simulated {T} steps in {time.perf_counter() - t0:.1f} s", flush=True)

    congested = np.nan_to_num(out["max_loading"], nan=0.0) > 1.0
    # persistent congestion: part of a run of >= 2 consecutive congested steps (>= 30 min)
    persistent = np.zeros(T, bool)
    run_start = None
    for t in range(T + 1):
        c = t < T and congested[t]
        if c and run_start is None:
            run_start = t
        if not c and run_start is not None:
            if t - run_start >= 2:
                persistent[run_start:t] = True
            run_start = None
    active = np.zeros((T, len(events)), bool)
    for j, e in enumerate(events):
        active[e.start:min(e.end, T), j] = True

    line_out = np.zeros((T, nl), bool)
    gen_on = np.ones((T, ng), bool)
    for t in range(T):
        line_out[t, list(set(outages[t]))] = True
        gen_on[t, list(set(trips[t]))] = False
    out.update({
        "line_out": line_out, "gen_on": gen_on,
        "t_hours": t_h, "hour": hour, "weekend": weekend, "Pd": Pd, "Qd": Qd,
        "areas": areas, "area_mult": area_mult, "congested": congested, "congested_persistent": persistent,
        "event_active": active, "branch_from": case["branch"][:, 0].astype(int),
        "branch_to": case["branch"][:, 1].astype(int), "bus_ids": case["bus"][:, 0].astype(int),
    })
    out["_events"] = events
    out["_config"] = cfg
    return out


# --------------------------------------------------------------------------- reporting / IO

def summarize(sim: Dict) -> str:
    cfg: BodyConfig = sim["_config"]
    ev: List[Event] = sim["_events"]
    T = len(sim["t_hours"])
    cong, pers = sim["congested"], sim["congested_persistent"]
    base_pd = load_case30()["bus"][:, 2]
    lines = [f"# HeartWeb body — seed {cfg.seed}, {cfg.days} days, {STEP_MIN}-min steps ({T} steps)", "",
             "Synthetic: IEEE 30-bus (PyPower case30), one load rhythm per area, economic dispatch on cost "
             f"only, uniform {cfg.line_limit:.0f} MW line limit (both ends).", "",
             "## Areas (from the grid's Laplacian modes)", "",
             "| Area | Type | Buses | Base load (MW) |", "|---|---|---|---:|"]
    for a in range(3):
        b = np.where(sim["areas"] == a)[0]
        lines.append(f"| {a} | {AREA_TYPES[a]} | {', '.join(str(int(sim['bus_ids'][i])) for i in b)} | "
                     f"{base_pd[b].sum():.1f} |")
    ok = sim["converged"] > 0
    lines += ["", "## Outcome", "",
              f"- Power flows converged: {int(ok.sum())}/{T}",
              f"- Steps congested (any line > limit): {int(cong.sum())} ({100 * cong.mean():.1f}%)",
              f"- Steps in persistent congestion (>= 30 min): {int(pers.sum())} ({100 * pers.mean():.1f}%)",
              f"- One-step congestion blips: {int(cong.sum() - pers.sum())}",
              f"- Max line loading: {np.nanmax(sim['max_loading']) * 100:.1f}%",
              f"- Min bus voltage: {np.nanmin(sim['vmin'][ok]):.4f} pu",
              f"- Jacobian smallest singular value: {np.nanmin(sim['sigma_min'][ok]):.3f} to "
              f"{np.nanmax(sim['sigma_min'][ok]):.3f}",
              "", "## Events", "", "| Kind | Count | Real | Steps active | Steps congested while active |",
              "|---|---:|---|---:|---:|"]
    for kind in ("wind", "heatwave", "demand_spike", "line_outage", "gen_trip"):
        js = [j for j, e in enumerate(ev) if e.kind == kind]
        if not js:
            continue
        act = sim["event_active"][:, js].any(axis=1)
        lines.append(f"| {kind} | {len(js)} | {ev[js[0]].real} | {int(act.sum())} | {int((act & cong).sum())} |")
    over = (sim["loading"] > 1.0).sum(axis=0)
    lines += ["", "## Lines that congest most", "", "| Branch (from-to) | Steps over limit |", "|---|---:|"]
    for k in np.argsort(-over)[:5]:
        if over[k] > 0:
            lines.append(f"| {sim['branch_from'][k]}-{sim['branch_to'][k]} | {int(over[k])} |")
    return "\n".join(lines) + "\n"


def save(sim: Dict, data_dir: str, results_dir: str) -> str:
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)
    s = sim["_config"].seed
    arrays = {k: v for k, v in sim.items() if not k.startswith("_")}
    np.savez_compressed(os.path.join(data_dir, f"body_s{s}.npz"), **arrays)
    with open(os.path.join(data_dir, f"body_s{s}_events.json"), "w", encoding="utf-8") as fh:
        json.dump({"config": asdict(sim["_config"]), "events": [asdict(e) for e in sim["_events"]]}, fh, indent=1)
    path = os.path.join(results_dir, f"body_s{s}.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(summarize(sim))
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--peak-scale", type=float, default=1.10)
    a = ap.parse_args()
    sim = simulate(BodyConfig(seed=a.seed, days=a.days, peak_scale=a.peak_scale))
    path = save(sim, os.path.join(HERE, "data"), os.path.join(HERE, "results"))
    print(open(path, encoding="utf-8").read())


if __name__ == "__main__":
    main()
