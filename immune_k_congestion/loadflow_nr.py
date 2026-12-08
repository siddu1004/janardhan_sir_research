"""
Improved AC Newton-Raphson Load Flow (v3 — Warm-Start, Caching, AC Jacobian)
===========================================================================
Backward-compatible with ac_loadflow_v2.py and compare_paper_30bus.py, plus:
  - prepare_network(case)        : precomputes Ybus & branch arrays once per topology
  - Warm-start V_init            : starts NR from previous converged voltage (1-2 iters)
                                   with automatic flat-start fallback if needed
  - compute_ac_sensitivities()   : exact dP_flow/dPg, dP_tf/dPg, d|S|/dPg & load-shedding
                                   sensitivities straight from converged NR Jacobian (0 probes)
  - load_case57()                : PyPower IEEE 57-bus loader alongside load_case30()
"""
import numpy as np

PQ, PV, REF = 1, 2, 3


class PowerFlowError(RuntimeError):
    """Raised when the Newton-Raphson iteration cannot produce a valid solution."""


def _bus_index(case):
    return {int(b): i for i, b in enumerate(case["bus"][:, 0])}


def _branch_admittances(case):
    """Return in-service branch rows and their 2x2 pi-model admittances."""
    br = case["branch"]
    on = br[:, 10] > 0 if br.shape[1] > 10 else np.ones(len(br), bool)
    rows = br[on]
    r, x, b = rows[:, 2], rows[:, 3], rows[:, 4]
    if np.any((r == 0) & (x == 0)):
        bad = rows[(r == 0) & (x == 0)][:, :2].astype(int).tolist()
        raise PowerFlowError(f"zero-impedance branch(es) {bad}: merge buses instead")
    tap = np.where(rows[:, 8] == 0, 1.0, rows[:, 8])
    shift = rows[:, 9] if rows.shape[1] > 9 else np.zeros(len(rows))
    a = tap * np.exp(1j * np.deg2rad(shift))
    ys = 1.0 / (r + 1j * x)
    ytt = ys + 1j * b / 2
    yff = ytt / (a * np.conj(a))
    yft = -ys / np.conj(a)
    ytf = -ys / a
    return rows, yff, yft, ytf, ytt


def prepare_network(case):
    """Precompute bus index, branch incidence, pi admittances, and Ybus once."""
    idx = _bus_index(case)
    nb = len(case["bus"])
    rows, yff, yft, ytf, ytt = _branch_admittances(case)
    f = np.array([idx[int(v)] for v in rows[:, 0]], dtype=int)
    t = np.array([idx[int(v)] for v in rows[:, 1]], dtype=int)
    Y = np.zeros((nb, nb), complex)
    np.add.at(Y, (f, f), yff)
    np.add.at(Y, (f, t), yft)
    np.add.at(Y, (t, f), ytf)
    np.add.at(Y, (t, t), ytt)
    bus = case["bus"]
    Y[np.arange(nb), np.arange(nb)] += (bus[:, 4] + 1j * bus[:, 5]) / case["baseMVA"]
    return {
        "idx": idx, "nb": nb, "base": float(case["baseMVA"]),
        "rows": rows, "f": f, "t": t,
        "yff": yff, "yft": yft, "ytf": ytf, "ytt": ytt,
        "Y": Y,
        "from_bus": rows[:, 0].astype(int), "to_bus": rows[:, 1].astype(int),
        "gbus": np.array([idx[int(b)] for b in case["gen"][:, 0]], dtype=int),
    }


def build_ybus(case):
    return prepare_network(case)["Y"]


def _build_jacobian(Y, V, I, pvpq, pq):
    Vm = np.abs(V)
    Vunit = V / Vm
    nb = len(V)
    idx = np.arange(nb)
    # O(N^2) exact broadcasting instead of O(N^3) diag matrix multiplications
    Yc = np.conj(Y)
    dS_dVm = V[:, None] * (Yc * np.conj(Vunit)[None, :])
    dS_dVm[idx, idx] += np.conj(I) * Vunit
    dS_dVa = (-1j * V[:, None]) * (Yc * np.conj(V)[None, :])
    dS_dVa[idx, idx] += 1j * V * np.conj(I)
    return np.block([
        [dS_dVa.real[np.ix_(pvpq, pvpq)], dS_dVm.real[np.ix_(pvpq, pq)]],
        [dS_dVa.imag[np.ix_(pq, pvpq)], dS_dVm.imag[np.ix_(pq, pq)]],
    ])


def _newton(Y, Sbus, V, ref, pv, pq, tol, max_it):
    Va, Vm = np.angle(V), np.abs(V)
    pvpq = np.r_[pv, pq].astype(int)
    npvpq = len(pvpq)
    for it in range(max_it + 1):
        I = Y @ V
        mis = V * np.conj(I) - Sbus
        F = np.r_[mis.real[pvpq], mis.imag[pq]]
        if np.max(np.abs(F), initial=0.0) < tol:
            return V, it
        if it == max_it:
            break
        J = _build_jacobian(Y, V, I, pvpq, pq)
        try:
            dx = np.linalg.solve(J, -F)
        except np.linalg.LinAlgError as e:
            raise PowerFlowError("singular Jacobian (voltage collapse / islanded bus)") from e
        Va[pvpq] += dx[:npvpq]
        Vm[pq] += dx[npvpq:]
        V = Vm * np.exp(1j * Va)
    raise PowerFlowError(f"Newton-Raphson did not converge in {max_it} iterations "
                         f"(max mismatch {np.max(np.abs(F)):.2e} pu)")


def _solve_pf_core(case, gen, Pd, Qd, net, enforce_q_limits, tol, max_it, V_init):
    base, bus, Y, gbus = net["base"], case["bus"], net["Y"], net["gbus"]
    nb = net["nb"]
    gon = np.where(gen[:, 7] > 0)[0]
    btype = bus[:, 1].astype(int).copy()

    if V_init is not None:
        V = np.array(V_init, dtype=complex, copy=True)
    else:
        Vm = bus[:, 7].copy()
        for k in gon:
            if btype[gbus[k]] in (PV, REF):
                Vm[gbus[k]] = gen[k, 5]
        V = Vm * np.exp(1j * 0.0)

    q_fixed = np.zeros(len(gen))
    pinned = np.zeros(len(gen), bool)
    total_it, q_limited = 0, []
    while True:
        ref = np.where(btype == REF)[0]
        pv = np.where(btype == PV)[0]
        pq = np.where(btype == PQ)[0]
        if len(ref) != 1:
            raise PowerFlowError("exactly one slack bus is required")
        Pg_bus = np.zeros(nb)
        Qfix_bus = np.zeros(nb)
        np.add.at(Pg_bus, gbus[gon], gen[gon, 1])
        np.add.at(Qfix_bus, gbus[gon], np.where(pinned[gon], q_fixed[gon], 0.0))
        Sbus = ((Pg_bus - Pd) + 1j * (Qfix_bus - Qd)) / base
        V, it = _newton(Y, Sbus, V, ref, pv, pq, tol, max_it)
        total_it += it
        S = V * np.conj(Y @ V) * base

        Qg = np.where(pinned, q_fixed, 0.0)
        for i in np.unique(gbus[gon]):
            ks = [k for k in gon if gbus[k] == i]
            free = [k for k in ks if not pinned[k]]
            if not free:
                continue
            q_need = S.imag[i] + Qd[i] - sum(q_fixed[k] for k in ks if pinned[k])
            rng = np.array([max(gen[k, 3] - gen[k, 4], 1e-6) for k in free])
            Qg[free] = q_need * rng / rng.sum()
        if not enforce_q_limits:
            break
        viol = [k for k in gon if not pinned[k] and btype[gbus[k]] == PV and
                (Qg[k] > gen[k, 3] + 1e-6 or Qg[k] < gen[k, 4] - 1e-6)]
        if not viol:
            break
        for k in viol:
            pinned[k] = True
            q_fixed[k] = gen[k, 3] if Qg[k] > gen[k, 3] else gen[k, 4]
            q_limited.append(int(gen[k, 0]))
        for i in np.unique(gbus[viol]):
            if all(pinned[k] for k in gon if gbus[k] == i):
                btype[i] = PQ

    return V, S, Qg, ref, pv, pq, total_it, q_limited


def run_pf(case, pg=None, load_scale=1.0, enforce_q_limits=None, tol=1e-8, max_it=20,
           Y=None, V_init=None, net=None, pd_override=None, qd_override=None,
           return_jacobian=False):
    """Solve the AC load flow (with optional warm-start, network cache, & Jacobian state)."""
    if enforce_q_limits is None:
        enforce_q_limits = bool(case.get("enforce_q_limits", True))
    if net is None:
        net = prepare_network(case)
        if Y is not None:
            net["Y"] = Y
    bus, gen = case["bus"], case["gen"].copy()
    if pg is not None:
        gen[:, 1] = pg
    Pd = (bus[:, 2] * load_scale) if pd_override is None else np.asarray(pd_override, float)
    Qd = (bus[:, 3] * load_scale) if qd_override is None else np.asarray(qd_override, float)
    gon = np.where(gen[:, 7] > 0)[0]
    gbus = net["gbus"]

    if V_init is not None:
        try:
            V, S, Qg, ref, pv, pq, total_it, q_limited = _solve_pf_core(
                case, gen, Pd, Qd, net, enforce_q_limits, tol, min(max_it, 12), V_init
            )
        except PowerFlowError:
            V, S, Qg, ref, pv, pq, total_it, q_limited = _solve_pf_core(
                case, gen, Pd, Qd, net, enforce_q_limits, tol, max_it, None
            )
    else:
        V, S, Qg, ref, pv, pq, total_it, q_limited = _solve_pf_core(
            case, gen, Pd, Qd, net, enforce_q_limits, tol, max_it, None
        )

    Pg = gen[:, 1].copy()
    r = ref[0]
    slack_gens = [k for k in gon if gbus[k] == r]
    others = sum(gen[k, 1] for k in slack_gens[1:])
    Pg[slack_gens[0]] = S.real[r] + Pd[r] - others
    Pg[gen[:, 7] <= 0] = 0.0
    Qg[gen[:, 7] <= 0] = 0.0

    flows = branch_flows(case, V, net=net)
    out = {
        "V": V, "Vm": np.abs(V), "Va_deg": np.rad2deg(np.angle(V)),
        "Pg": Pg, "Qg": Qg, "Pd": Pd, "Qd": Qd,
        "flows": flows, "loss_p": flows["loss_p"].sum(), "loss_q": flows["loss_q"].sum(),
        "iterations": total_it, "q_limited_buses": q_limited, "converged": True,
    }
    if return_jacobian:
        pvpq = np.r_[pv, pq].astype(int)
        I = net["Y"] @ V
        J = _build_jacobian(net["Y"], V, I, pvpq, pq)
        out["_nr_state"] = {"J": J, "pvpq": pvpq, "pq": pq, "ref": ref}
    return out


def compute_ac_sensitivities(case, pf_res, ctrl_gen_indices=None, load_bus_indices=None, net=None):
    """Dendritic / CD8+ zero-probe exact AC sensitivity extractor from converged Jacobian.

    Returns dict with:
      S_pf, S_pt, S_sf, S_st : (n_active_branches, n_ctrl) MW or MVA per MW of ctrl gen
      L_pf, L_pt, L_sf, L_st : optional (n_active_branches, n_load_buses) per 1 MW load shed
      dPslack_dPg, dPslack_dshed : linearized slack active power sensitivity vectors
    """
    if net is None:
        net = prepare_network(case)
    st = pf_res.get("_nr_state")
    if st is None:
        raise ValueError("pf_res must be solved with return_jacobian=True")
    J, pvpq, pq = st["J"], st["pvpq"], st["pq"]
    npvpq, npq = len(pvpq), len(pq)
    pvpq_pos = {int(b): k for k, b in enumerate(pvpq)}
    pq_pos = {int(b): npvpq + k for k, b in enumerate(pq)}

    V = pf_res["V"]
    Vm = np.abs(V)
    Vunit = V / Vm
    nb, base = net["nb"], net["base"]
    f, t = net["f"], net["t"]
    Vf, Vt = V[f], V[t]
    If = net["yff"] * Vf + net["yft"] * Vt
    It = net["ytf"] * Vf + net["ytt"] * Vt
    Sf = Vf * np.conj(If) * base
    St = Vt * np.conj(It) * base

    if ctrl_gen_indices is None:
        ref_bus = int(case["bus"][case["bus"][:, 1] == REF, 0][0])
        ctrl_gen_indices = [k for k in range(len(case["gen"])) if int(case["gen"][k, 0]) != ref_bus]

    cols = []
    # Generator columns: +1 MW = +1/base pu real injection
    for g_idx in ctrl_gen_indices:
        col = np.zeros(npvpq + npq)
        b_i = net["gbus"][g_idx]
        if b_i in pvpq_pos:
            col[pvpq_pos[b_i]] = 1.0 / base
        cols.append(col)

    # Optional constant-power-factor load shedding columns: -1 MW shed = +1 MW net injection
    if load_bus_indices is not None:
        Pd, Qd = pf_res["Pd"], pf_res["Qd"]
        for b_i in load_bus_indices:
            col = np.zeros(npvpq + npq)
            if b_i in pvpq_pos:
                col[pvpq_pos[b_i]] = 1.0 / base
            if b_i in pq_pos and Pd[b_i] > 1e-6:
                col[pq_pos[b_i]] = (Qd[b_i] / Pd[b_i]) / base
            cols.append(col)

    RHS = np.column_stack(cols) if cols else np.zeros((npvpq + npq, 0))
    dX = np.linalg.solve(J, RHS) if RHS.shape[1] else np.zeros_like(RHS)

    n_gen = len(ctrl_gen_indices)
    dVa = np.zeros((nb, dX.shape[1]))
    dVm = np.zeros((nb, dX.shape[1]))
    if npvpq:
        dVa[pvpq, :] = dX[:npvpq, :]
    if npq:
        dVm[pq, :] = dX[npvpq:, :]
    # Complex bus voltage derivatives dV = e^(j*theta)*dVm + j*V*dVa
    dV = Vunit[:, None] * dVm + 1j * V[:, None] * dVa
    # Full injection derivative dSbus/dcol -> row r gives slack derivative!
    dI_bus = net["Y"] @ dV
    dP_bus = (dV * np.conj(net["Y"] @ V)[:, None] + V[:, None] * np.conj(dI_bus)).real * base

    dVf, dVt = dV[f, :], dV[t, :]
    dIf = net["yff"][:, None] * dVf + net["yft"][:, None] * dVt
    dIt = net["ytf"][:, None] * dVf + net["ytt"][:, None] * dVt
    dSf = (dVf * np.conj(If)[:, None] + Vf[:, None] * np.conj(dIf)) * base
    dSt = (dVt * np.conj(It)[:, None] + Vt[:, None] * np.conj(dIt)) * base

    Sf_abs = np.maximum(np.abs(Sf), 1e-9)[:, None]
    St_abs = np.maximum(np.abs(St), 1e-9)[:, None]
    dSmva_f = (Sf.real[:, None] * dSf.real + Sf.imag[:, None] * dSf.imag) / Sf_abs
    dSmva_t = (St.real[:, None] * dSt.real + St.imag[:, None] * dSt.imag) / St_abs

    r_slack = int(st["ref"][0])
    # For a +1 MW ctrl gen injection at another bus, slack P output decreases by (1 + dloss)
    # Wait: P_slack_gen = S_bus_slack.real + Pd[slack], so dP_slack_gen/dPg = dP_bus[r_slack]
    out = {
        "S_pf": dSf.real[:, :n_gen],
        "S_pt": dSt.real[:, :n_gen],
        "S_sf": dSmva_f[:, :n_gen],
        "S_st": dSmva_t[:, :n_gen],
        "dPslack_dPg": dP_bus[r_slack, :n_gen],
        "dVm_dPg": dVm[:, :n_gen],
    }
    if load_bus_indices is not None:
        out["L_pf"] = dSf.real[:, n_gen:]
        out["L_pt"] = dSt.real[:, n_gen:]
        out["L_sf"] = dSmva_f[:, n_gen:]
        out["L_st"] = dSmva_t[:, n_gen:]
        out["dPslack_dshed"] = dP_bus[r_slack, n_gen:]
        out["dVm_dshed"] = dVm[:, n_gen:]
    return out


def branch_flows(case, V, net=None):
    if net is None:
        net = prepare_network(case)
    base = net["base"]
    Vf, Vt = V[net["f"]], V[net["t"]]
    Sf = Vf * np.conj(net["yff"] * Vf + net["yft"] * Vt) * base
    St = Vt * np.conj(net["ytf"] * Vf + net["ytt"] * Vt) * base
    return {
        "from": net["from_bus"], "to": net["to_bus"],
        "Pf": Sf.real, "Qf": Sf.imag, "Pt": St.real, "Qt": St.imag,
        "Sf": np.abs(Sf), "St": np.abs(St),
        "loss_p": Sf.real + St.real, "loss_q": Sf.imag + St.imag,
    }


def _extract_pypower_case(ppc):
    return {
        k: (np.array(v, float) if k != "baseMVA" else float(v))
        for k, v in ppc.items()
        if k in ("baseMVA", "bus", "gen", "branch")
    }


def load_case30():
    """IEEE 30-bus exactly as used by the paper: PyPower case30()."""
    from case30_pypower import case30
    return _extract_pypower_case(case30())


def load_case57():
    """IEEE 57-bus from PyPower case57(), plus its quadratic gencost coefficients."""
    from case57_pypower import case57
    ppc = case57()
    c = _extract_pypower_case(ppc)
    # PyPower gencost columns [model, startup, shutdown, n, c2, c1, c0]
    c["coeffs"] = [(float(r[4]), float(r[5]), float(r[6])) for r in ppc["gencost"]]
    return c


def load_case118():
    """IEEE 118-bus from case118_pypower.case118(), plus quadratic gencost coefficients."""
    from case118_pypower import case118
    ppc = case118()
    c = _extract_pypower_case(ppc)
    c["coeffs"] = [(float(r[4]), float(r[5]), float(r[6])) for r in ppc["gencost"]]
    return c


def load_case300():
    """IEEE 300-bus from case300_pypower.case300(), plus quadratic gencost coefficients."""
    from case300_pypower import case300
    ppc = case300()
    c = _extract_pypower_case(ppc)
    c["coeffs"] = [(float(r[4]), float(r[5]), float(r[6])) for r in ppc["gencost"]]
    # pandapower.runpp(case300(), enforce_q_lims=True) itself diverges at base dispatch (24 simultaneous PV Q-violations)
    c["enforce_q_limits"] = False
    return c


def case5_stagg():
    """The user's 5-bus data in the same array format (Qmax/Qmin set wide = 'Q free')."""
    bus = np.array([[1, 3, 0, 0, 0, 0, 1, 1.06, 0, 0, 1, 1.1, 0.9],
                    [2, 2, 20, 10, 0, 0, 1, 1.00, 0, 0, 1, 1.1, 0.9],
                    [3, 1, 45, 15, 0, 0, 1, 1.00, 0, 0, 1, 1.1, 0.9],
                    [4, 1, 40, 5, 0, 0, 1, 1.00, 0, 0, 1, 1.1, 0.9],
                    [5, 1, 60, 10, 0, 0, 1, 1.00, 0, 0, 1, 1.1, 0.9]], float)
    gen = np.array([[1, 0, 0, 999, -999, 1.06, 100, 1, 999, 0],
                    [2, 40, 0, 999, -999, 1.00, 100, 1, 999, 0]], float)
    lines = [(1, 2, .02, .06, .030), (1, 3, .08, .24, .025), (2, 3, .06, .18, .020),
             (2, 4, .06, .18, .020), (2, 5, .04, .12, .015), (3, 4, .01, .03, .010),
             (4, 5, .08, .24, .025)]
    branch = np.array([[f, t, r, x, 2 * yh, 0, 0, 0, 0, 0, 1, -360, 360] for f, t, r, x, yh in lines], float)
    return {"baseMVA": 100.0, "bus": bus, "gen": gen, "branch": branch}
