"""
AC Load Flow v2 - Newton-Raphson (improved version of ac_loadflow_5bus.py)
=========================================================================
Usage:
    python ac_loadflow_v2.py            # IEEE/Stagg 5-bus (user's data)
    python ac_loadflow_v2.py 30         # IEEE 30-bus = PyPower case30() (paper's input)
    python ac_loadflow_v2.py 30 --no-qlim

Solver lives in loadflow_nr.py (vectorised NR, Q-limits, proper tap model,
convergence errors). Tolerance is 1e-10 pu (original: 1e-8) for maximum accuracy.
"""
import sys
import numpy as np
from loadflow_nr import run_pf, load_case30, case5_stagg

TOL = 1e-10


def series_losses(case, V):
    """I^2*Z losses of the series element (what MATPOWER/PyPower prints)."""
    idx = {int(b): i for i, b in enumerate(case["bus"][:, 0])}
    br = case["branch"]
    base = case["baseMVA"]
    out = []
    for row in br:
        f, t = idx[int(row[0])], idx[int(row[1])]
        tap = row[8] if row[8] else 1.0
        a = tap * np.exp(1j * np.deg2rad(row[9]))
        z = row[2] + 1j * row[3]
        i_ser = (V[f] / a - V[t]) / z
        out.append(abs(i_ser) ** 2 * z * base)
    return np.array(out)


def branch_charging(case, V):
    idx = {int(b): i for i, b in enumerate(case["bus"][:, 0])}
    base = case["baseMVA"]
    tot = 0.0
    for row in case["branch"]:
        f, t = idx[int(row[0])], idx[int(row[1])]
        tap = row[8] if row[8] else 1.0
        tot += (abs(V[f] / tap) ** 2 + abs(V[t]) ** 2) * row[4] / 2 * base
    return tot


def summarize(case, r):
    bus, gen, br = case["bus"], case["gen"], case["branch"]
    fl = r["flows"]
    sl = series_losses(case, r["V"])
    area = {int(b[0]): int(b[6]) for b in bus}
    ties = [k for k, row in enumerate(br) if area[int(row[0])] != area[int(row[1])]]
    return {
        "n_bus": len(bus), "n_gen": len(gen), "n_load": int(np.sum((bus[:, 2] != 0) | (bus[:, 3] != 0))),
        "n_shunt": int(np.sum((bus[:, 4] != 0) | (bus[:, 5] != 0))), "n_branch": len(br),
        "n_xfmr": int(np.sum((br[:, 8] != 0) & (br[:, 8] != 1) | (br[:, 9] != 0))),
        "n_ties": len(ties), "n_areas": len(set(area.values())),
        "cap_P": gen[:, 8].sum(), "cap_Qmin": gen[:, 4].sum(), "cap_Qmax": gen[:, 3].sum(),
        "gen_P": r["Pg"].sum(), "gen_Q": r["Qg"].sum(),
        "load_P": r["Pd"].sum(), "load_Q": r["Qd"].sum(),
        "shunt_P": -float((r["Vm"] ** 2 * bus[:, 4]).sum()), "shunt_Q": float((r["Vm"] ** 2 * bus[:, 5]).sum()),
        "loss_P": sl.real.sum(), "loss_Q": sl.imag.sum(),
        "charging_Q": branch_charging(case, r["V"]),
        "tie_P": np.abs(fl["Pf"][ties] - fl["Pt"][ties]).sum() / 2,
        "tie_Q": np.abs(fl["Qf"][ties] - fl["Qt"][ties]).sum() / 2,
        # ties within 1e-9 pu resolved to the lowest bus number (as MATPOWER prints)
        "vmin": (r["Vm"].min(), int(bus[np.flatnonzero(r["Vm"] <= r["Vm"].min() + 1e-9)[0], 0])),
        "vmax": (r["Vm"].max(), int(bus[np.flatnonzero(r["Vm"] >= r["Vm"].max() - 1e-9)[0], 0])),
        "amin": (r["Va_deg"].min(), int(bus[r["Va_deg"].argmin(), 0])),
        "amax": (r["Va_deg"].max(), int(bus[r["Va_deg"].argmax(), 0])),
        "max_ploss": (sl.real.max(), int(br[sl.real.argmax(), 0]), int(br[sl.real.argmax(), 1])),
        "max_qloss": (sl.imag.max(), int(br[sl.imag.argmax(), 0]), int(br[sl.imag.argmax(), 1])),
        "series_loss": sl,
    }


def print_report(case, r, title):
    bus, gen = case["bus"], case["gen"]
    fl = r["flows"]
    s = summarize(case, r)
    print("=" * 78)
    print(f"{title}\nNewton-Raphson converged in {r['iterations']} iterations (tol = {TOL:g} pu)"
          f"   Q-limited gen buses: {r['q_limited_buses'] or 'none'}")
    print("=" * 78)
    pg_bus = {int(g[0]): (pg, qg) for g, pg, qg in zip(gen, r["Pg"], r["Qg"])}
    print(f"{'Bus':>4}{'|V| pu':>9}{'Ang deg':>9}{'Pg MW':>9}{'Qg MVAr':>9}{'Pd MW':>8}{'Qd MVAr':>9}")
    for i, b in enumerate(bus[:, 0].astype(int)):
        pg, qg = pg_bus.get(b, (np.nan, np.nan))
        pgs = f"{pg:9.3f}{qg:9.3f}" if b in pg_bus else f"{'-':>9}{'-':>9}"
        print(f"{b:>4}{r['Vm'][i]:9.4f}{r['Va_deg'][i]:9.3f}{pgs}{r['Pd'][i]:8.2f}{r['Qd'][i]:9.2f}")
    print(f"\n{'#':>3}{'From':>5}{'To':>4}{'P_ft MW':>10}{'Q_ft MVAr':>11}{'P_tf MW':>10}{'Q_tf MVAr':>11}"
          f"{'|S| MVA':>9}{'Ploss':>8}{'Qloss':>8}")
    for k in range(len(fl["Pf"])):
        print(f"{k:>3}{fl['from'][k]:>5}{fl['to'][k]:>4}{fl['Pf'][k]:10.3f}{fl['Qf'][k]:11.3f}{fl['Pt'][k]:10.3f}"
              f"{fl['Qt'][k]:11.3f}{max(fl['Sf'][k], fl['St'][k]):9.3f}{s['series_loss'][k].real:8.3f}"
              f"{s['series_loss'][k].imag:8.3f}")
    print(f"\nGeneration {s['gen_P']:.3f} MW / {s['gen_Q']:.3f} MVAr | Load {s['load_P']:.3f} MW / {s['load_Q']:.3f} MVAr")
    print(f"Losses (I^2 Z) {s['loss_P']:.3f} MW / {s['loss_Q']:.3f} MVAr | Branch charging {s['charging_Q']:.3f} MVAr"
          f" | Shunt inj {s['shunt_Q']:.3f} MVAr")
    bal = s["gen_P"] - s["load_P"] - s["loss_P"] + s["shunt_P"]
    print(f"Power-balance check: Pgen - Pload - Ploss = {bal:.2e} MW")
    return s


def main():
    args = sys.argv[1:]
    qlim = "--no-qlim" not in args
    if "30" in args:
        case, title = load_case30(), "AC NEWTON-RAPHSON LOAD FLOW - IEEE 30-BUS (PyPower case30)"
    else:
        case, title = case5_stagg(), "AC NEWTON-RAPHSON LOAD FLOW - IEEE 5-BUS (Stagg)"
    r = run_pf(case, enforce_q_limits=qlim, tol=TOL)
    print_report(case, r, title)


if __name__ == "__main__":
    main()
