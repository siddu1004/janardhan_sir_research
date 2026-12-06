"""
AC Load Flow - IEEE 5-Bus Test System (Stagg 5-Bus), Newton-Raphson Method
===========================================================================
Data taken directly from "Ieee_5_bus_data.docx":
  - Table 1: line R, X and half-line-charging Y/2 (per-unit, 100 MVA base)
  - Table 2: bus Pg, Qg, Pd, Qd, |V| setpoints

Bus 1 : Slack,  V = 1.06 pu
Bus 2 : PV,     V = 1.00 pu,  Pg = 40 MW  (Qg = 30 MVAr is just the
                                            scheduled/limit value; Q is
                                            left free to satisfy the PV
                                            constraint in this basic NR)
Buses 3,4,5 : PQ (pure loads)

NOTE ON A BUG FIXED HERE vs. the 30-bus script you had:
In the Newton-Raphson Jacobian, the (dQ/dtheta) off-diagonal block must be

    dQi/dthetaj = -Vi*Vj*(Gij*cos(theta_ij) + Bij*sin(theta_ij))

The 30-bus script had a "-" instead of "+" in front of the B term there
(g*cos - b*sin instead of g*cos + b*sin). That's fixed below.
"""
# pip install numpy
import numpy as np

np.set_printoptions(suppress=True)

NB = 5
BASE_MVA = 100.0
SLACK_BUS = 1

# ---------------------------------------------------------------------
# Bus data: bus -> (type, Pd(MW), Qd(MVAr), Bs(pu shunt), Vm_setpoint)
# type: 'slack', 'PV', or 'PQ'
# ---------------------------------------------------------------------
BUS_DATA = {
    1: ("slack", 0,  0,  0, 1.06),
    2: ("PV",    20, 10, 0, 1.00),
    3: ("PQ",    45, 15, 0, 1.00),
    4: ("PQ",    40, 5,  0, 1.00),
    5: ("PQ",    60, 10, 0, 1.00),
}

# Real generation Pg (MW) at generator buses (slack solved automatically)
GEN_DATA = {2: 40.0}

# ---------------------------------------------------------------------
# Branch data: [from, to, R(pu), X(pu), B_total(pu), tap]
# B_total = 2 * (Y/2 given in the table), since the table already gives
# the HALF line-charging susceptance at each end.
# No transformers in this system -> tap = 1.0 everywhere.
# ---------------------------------------------------------------------
BRANCH_DATA = [
    (1, 2, 0.02, 0.06, 2 * 0.030, 1.0),
    (1, 3, 0.08, 0.24, 2 * 0.025, 1.0),
    (2, 3, 0.06, 0.18, 2 * 0.020, 1.0),
    (2, 4, 0.06, 0.18, 2 * 0.020, 1.0),
    (2, 5, 0.04, 0.12, 2 * 0.015, 1.0),
    (3, 4, 0.01, 0.03, 2 * 0.010, 1.0),
    (4, 5, 0.08, 0.24, 2 * 0.025, 1.0),
]

TOL = 1e-8
MAX_IT = 30


def build_ybus(bus_data, branch_data, nb):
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

        # H = dP/dtheta, N = dP/dV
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

        # M = dQ/dtheta, L = dQ/dV
        for ii, i in enumerate(pq, start=len(ang_idx)):
            for jj, j in enumerate(ang_idx):
                if i == j:
                    s = sum(v[i] * v[k] * (g[i, k] * np.cos(theta[i] - theta[k])
                                           + b[i, k] * np.sin(theta[i] - theta[k]))
                            for k in range(nb) if k != i)
                    jac[ii, jj] = s
                else:
                    # FIXED: was (g*cos - b*sin); correct is (g*cos + b*sin)
                    jac[ii, jj] = -v[i] * v[j] * (
                        g[i, j] * np.cos(theta[i] - theta[j])
                        + b[i, j] * np.sin(theta[i] - theta[j]))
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


def main():
    v, theta, p_calc, q_calc, it, ybus = newton_raphson(
        BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA
    )

    print("=" * 60)
    print("AC NEWTON-RAPHSON LOAD FLOW - IEEE 5-BUS SYSTEM")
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
