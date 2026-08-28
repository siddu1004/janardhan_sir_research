"""
AC Load Flow - IEEE 30-Bus Test System (Newton-Raphson Method)
================================================================
Full nonlinear AC power flow solved by the Newton-Raphson method.
Data: exact R/X/B/tap values from Saadat's textbook IEEE 30-bus system,
including the 4 off-nominal transformer taps (6-9, 6-10, 4-12, 28-27)
and the shunt capacitors at bus 10 (19 MVAr) and bus 24 (4.3 MVAr).

Generator (PV) buses: 1 (slack), 2, 5, 8, 11, 13.
Only buses 1 and 2 supply real power in this scenario; buses 5, 8, 11,
13 are synchronous condensers (Pg = 0, reactive support only).

Custom load scenario: bus 5 = 94.2 MW, bus 15 = 148.7 MW, bus 2 Pg = 40 MW.
Edit BUS_DATA / GEN_DATA below to run a different scenario.
"""
from __future__ import annotations
import time
from dataclasses import dataclass, field
import numpy as np

np.set_printoptions(suppress=True)

NB = 30
BASE_MVA = 100.0
SLACK_BUS = 1
TOL = 1e-8
MAX_IT = 30

# ---------------------------------------------------------------------
# Bus data: bus -> (type, Pd(MW), Qd(MVAr), Bs(pu shunt), Vm_setpoint)
# type: 'slack', 'PV', or 'PQ'
# ---------------------------------------------------------------------
BUS_DATA = {
    1:  ("slack", 0,    0,    0,     1.060),
    2:  ("PV",    21.7, 12.7, 0,     1.043),
    3:  ("PQ",    2.4,  1.2,  0,     1.0),
    4:  ("PQ",    7.6,  1.6,  0,     1.0),
    5:  ("PV",    94.2, 19.0, 0,     1.010),
    6:  ("PQ",    0,    0,    0,     1.0),
    7:  ("PQ",    22.8, 10.9, 0,     1.0),
    8:  ("PV",    30,   30,   0,     1.010),
    9:  ("PQ",    0,    0,    0,     1.0),
    10: ("PQ",    5.8,  2.0,  0.19,  1.0),   # 19 MVAr shunt
    11: ("PV",    0,    0,    0,     1.082),
    12: ("PQ",    11.2, 7.5,  0,     1.0),
    13: ("PV",    0,    0,    0,     1.071),
    14: ("PQ",    6.2,  1.6,  0,     1.0),
    15: ("PQ",    148.7, 2.5, 0,     1.0),   # custom load
    16: ("PQ",    3.5,  1.8,  0,     1.0),
    17: ("PQ",    9.0,  5.8,  0,     1.0),
    18: ("PQ",    3.2,  0.9,  0,     1.0),
    19: ("PQ",    9.5,  3.4,  0,     1.0),
    20: ("PQ",    2.2,  0.7,  0,     1.0),
    21: ("PQ",    17.5, 11.2, 0,     1.0),
    22: ("PQ",    0,    0,    0,     1.0),
    23: ("PQ",    3.2,  1.6,  0,     1.0),
    24: ("PQ",    8.7,  6.7,  0.043, 1.0),   # 4.3 MVAr shunt
    25: ("PQ",    0,    0,    0,     1.0),
    26: ("PQ",    3.5,  2.3,  0,     1.0),
    27: ("PQ",    0,    0,    0,     1.0),
    28: ("PQ",    0,    0,    0,     1.0),
    29: ("PQ",    2.4,  0.9,  0,     1.0),
    30: ("PQ",    10.6, 1.9,  0,     1.0),
}

# Real generation Pg (MW) at generator buses (slack solved automatically)
GEN_DATA = {2: 40.0, 5: 0.0, 8: 0.0, 11: 0.0, 13: 0.0}

# ---------------------------------------------------------------------
# Branch data: [from, to, R(pu), X(pu), B_total(pu), tap]
# tap = 1.0 for standard lines; off-nominal for the 4 transformers.
# ---------------------------------------------------------------------
BRANCH_DATA = [
    (1, 2, 0.0192, 0.0575, 2 * 0.02640, 1.0),
    (1, 3, 0.0452, 0.1852, 2 * 0.02040, 1.0),
    (2, 4, 0.0570, 0.1737, 2 * 0.01840, 1.0),
    (3, 4, 0.0132, 0.0379, 2 * 0.00420, 1.0),
    (2, 5, 0.0472, 0.1983, 2 * 0.02090, 1.0),
    (2, 6, 0.0581, 0.1763, 2 * 0.01870, 1.0),
    (4, 6, 0.0119, 0.0414, 2 * 0.00450, 1.0),
    (5, 7, 0.0460, 0.1160, 2 * 0.01020, 1.0),
    (6, 7, 0.0267, 0.0820, 2 * 0.00850, 1.0),
    (6, 8, 0.0120, 0.0420, 2 * 0.00450, 1.0),
    (6, 9, 0.0000, 0.2080, 0.0, 0.978),          # transformer
    (6, 10, 0.0000, 0.5560, 0.0, 0.969),         # transformer
    (9, 11, 0.0000, 0.2080, 0.0, 1.0),
    (9, 10, 0.0000, 0.1100, 0.0, 1.0),
    (4, 12, 0.0000, 0.2560, 0.0, 0.932),         # transformer
    (12, 13, 0.0000, 0.1400, 0.0, 1.0),
    (12, 14, 0.1231, 0.2559, 0.0, 1.0),
    (12, 15, 0.0662, 0.1304, 0.0, 1.0),
    (12, 16, 0.0945, 0.1987, 0.0, 1.0),
    (14, 15, 0.2210, 0.1997, 0.0, 1.0),
    (16, 17, 0.0824, 0.1923, 0.0, 1.0),
    (15, 18, 0.1073, 0.2185, 0.0, 1.0),
    (18, 19, 0.0639, 0.1292, 0.0, 1.0),
    (19, 20, 0.0340, 0.0680, 0.0, 1.0),
    (10, 20, 0.0936, 0.2090, 0.0, 1.0),
    (10, 17, 0.0324, 0.0845, 0.0, 1.0),
    (10, 21, 0.0348, 0.0749, 0.0, 1.0),
    (10, 22, 0.0727, 0.1499, 0.0, 1.0),
    (21, 22, 0.0116, 0.0236, 0.0, 1.0),
    (15, 23, 0.1000, 0.2020, 0.0, 1.0),
    (22, 24, 0.1150, 0.1790, 0.0, 1.0),
    (23, 24, 0.1320, 0.2700, 0.0, 1.0),
    (24, 25, 0.1885, 0.3292, 0.0, 1.0),
    (25, 26, 0.2544, 0.3800, 0.0, 1.0),
    (25, 27, 0.1093, 0.2087, 0.0, 1.0),
    (28, 27, 0.0000, 0.3960, 0.0, 0.968),        # transformer
    (27, 29, 0.2198, 0.4153, 0.0, 1.0),
    (27, 30, 0.3202, 0.6027, 0.0, 1.0),
    (29, 30, 0.2399, 0.4533, 0.0, 1.0),
    (8, 28, 0.0636, 0.2000, 2 * 0.0214, 1.0),
    (6, 28, 0.0169, 0.0599, 2 * 0.0650, 1.0),
]


def build_ybus(bus_data, branch_data, nb):
    """
    Standard transformer pi-model with off-nominal tap on the 'from' side:
        Y_ff = ys / (tap * tap) + 1j * b / 2
        Y_tt = ys + 1j * b / 2
        Y_ft = Y_tf = -ys / tap
    And bus shunt admittance Y_ii += bs * 1j.
    """
    ybus = np.zeros((nb, nb), dtype=complex)
    for bus, (_, _, _, bs, _) in bus_data.items():
        ybus[bus - 1, bus - 1] += bs * 1j
    for f, t, r, x, b, tap in branch_data:
        f0, t0 = f - 1, t - 1
        ys = 1 / (r + 1j * x) if (r != 0 or x != 0) else 0
        if tap == 1.0:
            ybus[f0, f0] += ys + 1j * b / 2
            ybus[t0, t0] += ys + 1j * b / 2
            ybus[f0, t0] -= ys
            ybus[t0, f0] -= ys
        else:
            ybus[f0, f0] += ys / (tap * tap) + 1j * b / 2
            ybus[t0, t0] += ys + 1j * b / 2
            ybus[f0, t0] -= ys / tap
            ybus[t0, f0] -= ys / tap
    return ybus


def newton_raphson(bus_data, gen_data, branch_data, nb, slack_bus, base_mva,
                    tol=TOL, max_it=MAX_IT):
    """
    Full nonlinear AC power flow solved by Newton-Raphson method with exact
    analytical Jacobian calculation.
    """
    slack = slack_bus - 1
    pv = [b - 1 for b, d in bus_data.items() if d[0] == "PV"]
    pq = [b - 1 for b, d in bus_data.items() if d[0] == "PQ"]

    p_spec = np.zeros(nb)
    q_spec = np.zeros(nb)
    for bus, (_, pd, qd, _, _) in bus_data.items():
        p_spec[bus - 1] -= pd / base_mva
        q_spec[bus - 1] -= qd / base_mva
    for bus, pg in gen_data.items():
        p_spec[bus - 1] += pg / base_mva

    ybus = build_ybus(bus_data, branch_data, nb)
    g, b = ybus.real, ybus.imag

    v = np.array([bus_data[i + 1][4] for i in range(nb)], dtype=float)
    theta = np.zeros(nb)

    p_calc = np.zeros(nb)
    q_calc = np.zeros(nb)
    it = 0
    for it in range(max_it):
        for i in range(nb):
            p_calc[i] = sum(
                v[i] * v[k] * (g[i, k] * np.cos(theta[i] - theta[k])
                               + b[i, k] * np.sin(theta[i] - theta[k]))
                for k in range(nb)
            )
            q_calc[i] = sum(
                v[i] * v[k] * (g[i, k] * np.sin(theta[i] - theta[k])
                               - b[i, k] * np.cos(theta[i] - theta[k]))
                for k in range(nb)
            )

        d_p = [p_calc[i] - p_spec[i] for i in range(nb) if i != slack]
        d_q = [q_calc[i] - q_spec[i] for i in pq]
        f_vec = np.array(d_p + d_q)
        if np.linalg.norm(f_vec, np.inf) < tol:
            break

        ang_idx = [i for i in range(nb) if i != slack]
        vm_idx = pq.copy()
        n = len(f_vec)
        jac = np.zeros((n, n))

        for ii, i in enumerate(ang_idx):
            for jj, j in enumerate(ang_idx):
                if i == j:
                    s = sum(v[i] * v[k] * (g[i, k] * np.sin(theta[i] - theta[k])
                                           - b[i, k] * np.cos(theta[i] - theta[k]))
                            for k in range(nb) if k != i)
                    jac[ii, jj] = -s
                else:
                    jac[ii, jj] = v[i] * v[j] * (
                        g[i, j] * np.sin(theta[i] - theta[j])
                        - b[i, j] * np.cos(theta[i] - theta[j]))
            for j in vm_idx:
                col = len(ang_idx) + vm_idx.index(j)
                if i == j:
                    jac[ii, col] = 2 * v[i] * g[i, i] + sum(
                        v[k] * (g[i, k] * np.cos(theta[i] - theta[k])
                                + b[i, k] * np.sin(theta[i] - theta[k]))
                        for k in range(nb) if k != i)
                else:
                    jac[ii, col] = v[i] * (g[i, j] * np.cos(theta[i] - theta[j])
                                            + b[i, j] * np.sin(theta[i] - theta[j]))

        for ii, i in enumerate(pq, start=len(ang_idx)):
            for jj, j in enumerate(ang_idx):
                if i == j:
                    s = sum(v[i] * v[k] * (g[i, k] * np.cos(theta[i] - theta[k])
                                           + b[i, k] * np.sin(theta[i] - theta[k]))
                            for k in range(nb) if k != i)
                    jac[ii, jj] = s
                else:
                    jac[ii, jj] = -v[i] * v[j] * (
                        g[i, j] * np.cos(theta[i] - theta[j])
                        - b[i, j] * np.sin(theta[i] - theta[j]))
            for j in vm_idx:
                col = len(ang_idx) + vm_idx.index(j)
                if i == j:
                    jac[ii, col] = -2 * v[i] * b[i, i] + sum(
                        v[k] * (g[i, k] * np.sin(theta[i] - theta[k])
                                - b[i, k] * np.cos(theta[i] - theta[k]))
                        for k in range(nb) if k != i)
                else:
                    jac[ii, col] = v[i] * (g[i, j] * np.sin(theta[i] - theta[j])
                                            - b[i, j] * np.cos(theta[i] - theta[j]))

        dx = np.linalg.solve(jac, -f_vec)
        d_theta = dx[:len(ang_idx)]
        d_v = dx[len(ang_idx):]
        for k, i in enumerate(ang_idx):
            theta[i] += d_theta[k]
        for k, i in enumerate(vm_idx):
            v[i] += d_v[k]

    return v, theta, p_calc, q_calc, it, ybus


def line_flows(v, theta, branch_data, base_mva):
    """
    Per-branch active and reactive power flow (MW, MVAr) and real power losses (MW).
    """
    vc = v * np.exp(1j * theta)
    results = []
    total_loss = 0.0
    for f, t, r, x, b, tap in branch_data:
        f0, t0 = f - 1, t - 1
        ys = 1 / (r + 1j * x) if (r != 0 or x != 0) else 0
        vf, vt = vc[f0], vc[t0]
        if tap == 1.0:
            i_ft = (vf - vt) * ys + vf * 1j * b / 2
            i_tf = (vt - vf) * ys + vt * 1j * b / 2
        else:
            i_ft = vf * (ys / (tap * tap) + 1j * b / 2) - vt * (ys / tap)
            i_tf = vt * (ys + 1j * b / 2) - vf * (ys / tap)
        s_ft = vf * np.conj(i_ft) * base_mva
        s_tf = vt * np.conj(i_tf) * base_mva
        loss = s_ft.real + s_tf.real
        total_loss += loss
        results.append((f, t, s_ft.real, s_ft.imag, loss))
    return results, total_loss


# ---------------------------------------------------------------------
# Unified adapter layer for cross-repo interoperability
# ---------------------------------------------------------------------

def calc_PQ_vectorized(V, theta, G, B):
    """Vectorized bus power injections."""
    Vmat = np.outer(V, V)
    Ang = theta[:, None] - theta[None, :]
    cosA = np.cos(Ang)
    sinA = np.sin(Ang)
    P = np.sum(Vmat * (G * cosA + B * sinA), axis=1)
    Q = np.sum(Vmat * (G * sinA - B * cosA), axis=1)
    return P, Q


def compute_jacobian_dense(V, theta, G, B, non_slack_buses, PQ_buses):
    """Compute dense Jacobian for non_slack and PQ buses."""
    n1 = len(non_slack_buses)
    n2 = len(PQ_buses)
    ns = list(non_slack_buses)
    pq = list(PQ_buses)
    n = n1 + n2
    jac = np.zeros((n, n))
    nb = len(V)

    for ii, i in enumerate(ns):
        for jj, j in enumerate(ns):
            if i == j:
                s = sum(V[i] * V[k] * (G[i, k] * np.sin(theta[i] - theta[k])
                                       - B[i, k] * np.cos(theta[i] - theta[k]))
                        for k in range(nb) if k != i)
                jac[ii, jj] = -s
            else:
                jac[ii, jj] = V[i] * V[j] * (
                    G[i, j] * np.sin(theta[i] - theta[j])
                    - B[i, j] * np.cos(theta[i] - theta[j]))
        for jj, j in enumerate(pq):
            col = n1 + jj
            if i == j:
                jac[ii, col] = 2 * V[i] * G[i, i] + sum(
                    V[k] * (G[i, k] * np.cos(theta[i] - theta[k])
                            + B[i, k] * np.sin(theta[i] - theta[k]))
                    for k in range(nb) if k != i)
            else:
                jac[ii, col] = V[i] * (G[i, j] * np.cos(theta[i] - theta[j])
                                        + B[i, j] * np.sin(theta[i] - theta[j]))

    for ii, i in enumerate(pq):
        row = n1 + ii
        for jj, j in enumerate(ns):
            if i == j:
                s = sum(V[i] * V[k] * (G[i, k] * np.cos(theta[i] - theta[k])
                                       + B[i, k] * np.sin(theta[i] - theta[k]))
                        for k in range(nb) if k != i)
                jac[row, jj] = s
            else:
                jac[row, jj] = -V[i] * V[j] * (
                    G[i, j] * np.cos(theta[i] - theta[j])
                    - B[i, j] * np.sin(theta[i] - theta[j]))
        for jj, j in enumerate(pq):
            col = n1 + jj
            if i == j:
                jac[row, col] = -2 * V[i] * B[i, i] + sum(
                    V[k] * (G[i, k] * np.sin(theta[i] - theta[k])
                            - B[i, k] * np.cos(theta[i] - theta[k]))
                    for k in range(nb) if k != i)
            else:
                jac[row, col] = V[i] * (G[i, j] * np.sin(theta[i] - theta[j])
                                        - B[i, j] * np.cos(theta[i] - theta[j]))
    return jac


def compute_line_flows(V_complex, branches, base_mva=BASE_MVA):
    """
    Per-branch S_ft and S_tf dictionary keyed by (f, t) and (t, f).
    """
    flows = {}
    for (f, t, r, x, b, tap) in branches:
        f0, t0 = f - 1, t - 1
        ys = 1 / (r + 1j * x) if (r != 0 or x != 0) else 0
        vf, vt = V_complex[f0], V_complex[t0]
        if tap == 1.0:
            i_ft = (vf - vt) * ys + vf * 1j * b / 2
            i_tf = (vt - vf) * ys + vt * 1j * b / 2
        else:
            i_ft = vf * (ys / (tap * tap) + 1j * b / 2) - vt * (ys / tap)
            i_tf = vt * (ys + 1j * b / 2) - vf * (ys / tap)
        s_ft = vf * np.conj(i_ft) * base_mva
        s_tf = vt * np.conj(i_tf) * base_mva
        flows[(f, t)] = s_ft
        flows[(t, f)] = s_tf
    return flows


@dataclass
class PFResult:
    converged: bool
    iterations: int
    V: np.ndarray
    theta: np.ndarray
    p_calc: np.ndarray
    q_calc: np.ndarray
    line_flows: list = field(default_factory=list)
    total_loss_mw: float = 0.0
    elapsed_s: float = 0.0
    validation: dict = field(default_factory=dict)


def solve_power_flow(data, branches, tol=TOL, max_iter=MAX_IT, verbose=False):
    """
    Direct solver wrapper taking structured bus data and branch data.
    """
    t0 = time.perf_counter()
    nbus = data['nbus']
    slack_bus = data['slack_bus'] + 1  # 1-indexed for base solver
    
    # Reconstruct BUS_DATA dictionary
    bus_dict = {}
    gen_dict = {}
    
    p_loads = data.get('Pd', [0.0] * nbus)
    q_loads = data.get('Qd', [0.0] * nbus)
    p_gens = data.get('Pg', [0.0] * nbus)
    bs_vals = data.get('Bs', [0.0] * nbus)
    v_set = data.get('V_set', {})
    
    pv_buses = set(data.get('PV_buses', []))
    pq_buses = set(data.get('PQ_buses', []))
    
    for i in range(nbus):
        bus_id = i + 1
        if i == data['slack_bus']:
            btype = 'slack'
            vm = float(v_set.get(str(i), v_set.get(i, 1.06)))
        elif i in pv_buses:
            btype = 'PV'
            vm = float(v_set.get(str(i), v_set.get(i, 1.0)))
            gen_dict[bus_id] = float(p_gens[i]) * BASE_MVA
        else:
            btype = 'PQ'
            vm = 1.0
            
        pd_mw = float(p_loads[i]) * BASE_MVA
        qd_mvar = float(q_loads[i]) * BASE_MVA
        bs_pu = float(bs_vals[i])
        bus_dict[bus_id] = (btype, pd_mw, qd_mvar, bs_pu, vm)

    v, theta, p_calc, q_calc, it, ybus = newton_raphson(
        bus_dict, gen_dict, branches, nbus, slack_bus, BASE_MVA, tol=tol, max_it=max_iter
    )
    flows, total_loss = line_flows(v, theta, branches, BASE_MVA)
    elapsed = time.perf_counter() - t0
    converged = it < max_iter

    return PFResult(
        converged=converged,
        iterations=it + 1,
        V=v,
        theta=theta,
        p_calc=p_calc,
        q_calc=q_calc,
        line_flows=flows,
        total_loss_mw=total_loss,
        elapsed_s=elapsed,
        validation=dict(
            slack_bus_P_MW=p_calc[slack_bus - 1] * BASE_MVA,
            total_loss_MW=total_loss
        )
    )


def solve_from_dicts(bus_data, line_data, base_mva=BASE_MVA, tol=1e-6, max_iter=50,
                      enforce_qlimits=False, use_damping=False, verbose=False):
    """
    Drop-in compatibility adapter for dict-based power flow calls throughout the repository.
    bus_data: list of dicts with keys 'bus', 'type' (1=slack, 2=PV, 3=PQ), 'Pd', 'Qd', 'Gs', 'Bs', 'V', 'Pg', etc.
    line_data: list of dicts with keys 'fbus', 'tbus', 'r', 'x', 'b', 'tap'
    """
    nb = len(bus_data)
    bus_data_sorted = sorted(bus_data, key=lambda d: d['bus'])
    idx_map = {bd['bus']: i + 1 for i, bd in enumerate(bus_data_sorted)}
    
    bus_dict = {}
    gen_dict = {}
    slack_bus_id = 1
    
    for i, bd in enumerate(bus_data_sorted):
        b_id = i + 1
        t = bd.get('type', 3)
        pd = bd.get('Pd', 0.0)
        qd = bd.get('Qd', 0.0)
        bs = bd.get('Bs', 0.0) / base_mva if bd.get('Bs', 0.0) > 1.0 else bd.get('Bs', 0.0)
        vm = bd.get('V', 1.0)
        
        if t == 1:
            btype = 'slack'
            slack_bus_id = b_id
        elif t == 2:
            btype = 'PV'
            gen_dict[b_id] = bd.get('Pg', 0.0)
        else:
            btype = 'PQ'
            
        bus_dict[b_id] = (btype, pd, qd, bs, vm)
        
    branches = []
    for ld in line_data:
        f = idx_map[ld['fbus']]
        t = idx_map[ld['tbus']]
        r = ld['r']
        x = ld['x']
        b = ld['b']
        tap = ld.get('tap', 1.0)
        branches.append((f, t, r, x, b, tap))
        
    v, theta, p_calc, q_calc, it, ybus = newton_raphson(
        bus_dict, gen_dict, branches, nb, slack_bus_id, base_mva, tol=tol, max_it=max_iter
    )
    
    V_complex = v * np.exp(1j * theta)
    flows_dict = compute_line_flows(V_complex, branches, base_mva=base_mva)
    converged = it < max_iter
    
    return V_complex, flows_dict, it + 1, converged


def compute_ptdf(bus_data, gen_data, branch_data, nb, slack_bus, base_mva=BASE_MVA, delta_mw=5.0):
    """
    Compute numerical Power Transfer Distribution Factor (PTDF) matrix:
    d(Line_Flow) / d(P_gen) using the base Newton-Raphson AC power flow solver.
    """
    v_base, th_base, p_base, q_base, _, _ = newton_raphson(
        bus_data, gen_data, branch_data, nb, slack_bus, base_mva
    )
    flows_base, _ = line_flows(v_base, th_base, branch_data, base_mva)
    flows_base_arr = np.array([f[2] for f in flows_base])
    
    gen_buses = sorted(list(gen_data.keys()))
    n_lines = len(branch_data)
    n_gens = len(gen_buses)
    
    ptdf = np.zeros((n_lines, n_gens))
    
    for g_idx, g_bus in enumerate(gen_buses):
        gen_mod = gen_data.copy()
        gen_mod[g_bus] = gen_mod.get(g_bus, 0.0) + delta_mw
        v_pert, th_pert, _, _, _, _ = newton_raphson(
            bus_data, gen_mod, branch_data, nb, slack_bus, base_mva
        )
        flows_pert, _ = line_flows(v_pert, th_pert, branch_data, base_mva)
        flows_pert_arr = np.array([f[2] for f in flows_pert])
        ptdf[:, g_idx] = (flows_pert_arr - flows_base_arr) / delta_mw
        
    return ptdf, gen_buses


def main():
    v, theta, p_calc, q_calc, it, ybus = newton_raphson(
        BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA
    )

    print("=" * 60)
    print(f"AC NEWTON-RAPHSON LOAD FLOW - IEEE 30-BUS SYSTEM")
    print(f"Converged in {it} iterations (tol = {TOL})")
    print("=" * 60)

    print(f"\n{'Bus':>4}{'|V| (pu)':>11}{'Angle (deg)':>13}"
          f"{'P (MW)':>10}{'Q (MVAr)':>10}")
    for i in range(NB):
        print(f"{i + 1:>4}{v[i]:11.4f}{np.rad2deg(theta[i]):13.3f}"
              f"{p_calc[i] * BASE_MVA:10.3f}{q_calc[i] * BASE_MVA:10.3f}")

    flows, total_loss = line_flows(v, theta, BRANCH_DATA, BASE_MVA)
    print(f"\n{'From':>5}{'To':>5}{'P_ft (MW)':>12}{'Q_ft (MVAr)':>13}"
          f"{'Loss (MW)':>11}")
    for f, t, p_ft, q_ft, loss in flows:
        print(f"{f:>5}{t:>5}{p_ft:12.3f}{q_ft:13.3f}{loss:11.3f}")

    print(f"\nTotal real power loss: {total_loss:.3f} MW")
    print(f"Slack bus output: {p_calc[0] * BASE_MVA:.3f} MW, "
          f"{q_calc[0] * BASE_MVA:.3f} MVAr")


if __name__ == "__main__":
    main()
