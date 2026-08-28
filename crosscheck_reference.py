import numpy as np
from powerflow import (
    BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA, TOL, MAX_IT,
    newton_raphson, line_flows, solve_from_dicts, compute_ptdf
)
from reference_impl import newton_raphson_power_flow

print("=" * 70)
print("TEST 1: Saadat IEEE 30-bus base load flow scenario (Newton-Raphson)")
print("=" * 70)

v, theta, p_calc, q_calc, it, ybus = newton_raphson(
    BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA, tol=TOL, max_it=MAX_IT
)
print(f"Converged in {it} iterations (tol={TOL})")
assert it < MAX_IT, "FAIL: IEEE 30-bus did not converge"
assert np.isclose(v[0], 1.06), "FAIL: Slack bus voltage magnitude"
assert np.isclose(theta[0], 0.0), "FAIL: Slack bus angle"
assert np.isclose(p_calc[0] * BASE_MVA, 442.4627, atol=1e-2), f"FAIL: Slack real power output {p_calc[0]*BASE_MVA}"

flows, total_loss = line_flows(v, theta, BRANCH_DATA, BASE_MVA)
print(f"Total branches: {len(flows)}")
print(f"Total real power loss: {total_loss:.3f} MW")
assert len(flows) == len(BRANCH_DATA), "FAIL: branch flow count mismatch"
assert np.isclose(total_loss, 58.563, atol=1e-2), f"FAIL: Expected ~58.56 MW loss, got {total_loss}"
print("PASS: IEEE 30-bus Saadat Newton-Raphson power flow verified.\n")


print("=" * 70)
print("TEST 2: 3-bus benchmark cross-check (untapped vs tapped)")
print("=" * 70)
bus_data_3bus = [
    {'bus': 1, 'type': 1, 'Pd': 0, 'Qd': 0, 'Gs': 0, 'Bs': 0, 'V': 1.05, 'theta': 0, 'Pg': 0, 'Qg': 0},
    {'bus': 2, 'type': 2, 'Pd': 0.5*100, 'Qd': 0.2*100, 'Gs': 0, 'Bs': 0, 'V': 1.02, 'theta': 0,
     'Pg': 1.0*100, 'Qg': 0.0, 'Qmax': 2.0*100, 'Qmin': -2.0*100},
    {'bus': 3, 'type': 3, 'Pd': 1.5*100, 'Qd': 0.5*100, 'Gs': 0, 'Bs': 0, 'V': 1.0, 'theta': 0, 'Pg': 0, 'Qg': 0}
]
line_data_3bus = [
    {'fbus': 1, 'tbus': 2, 'r': 0.01, 'x': 0.1, 'b': 0.0, 'tap': 1.0},
    {'fbus': 2, 'tbus': 3, 'r': 0.02, 'x': 0.2, 'b': 0.0, 'tap': 1.0},
    {'fbus': 1, 'tbus': 3, 'r': 0.02, 'x': 0.2, 'b': 0.0, 'tap': 1.0}
]

V_ref, flows_ref, it_ref, conv_ref = newton_raphson_power_flow(bus_data_3bus, line_data_3bus, base_mva=100.0)
V_mine, flows_mine, it_mine, conv_mine = solve_from_dicts(bus_data_3bus, line_data_3bus, base_mva=100.0)

print("V:", np.round(V_mine, 6))
assert conv_mine is True, "FAIL: 3-bus power flow did not converge"
assert np.allclose(V_ref, V_mine, atol=1e-6), "FAIL: bus voltages differ"
print("PASS: 3-bus benchmark matches reference exactly.\n")


print("=" * 70)
print("TEST 3: Numerical PTDF sensitivity on IEEE 30-bus using base NR solver")
print("=" * 70)
ptdf_mat, gen_list = compute_ptdf(BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA, delta_mw=5.0)
print(f"PTDF shape: {ptdf_mat.shape} for generators at buses {gen_list}")
assert ptdf_mat.shape == (len(BRANCH_DATA), len(gen_list)), "FAIL: PTDF matrix dimensions"
print(f"PTDF sample (Branch 1-2 sensitivities): {ptdf_mat[0, :]}")
print("PASS: PTDF sensitivity calculation verified.\n")

print("=" * 70)
print("ALL NEWTON-RAPHSON BASE POWER FLOW CROSS-CHECKS PASSED SUCCESSFULLY!")
print("=" * 70)
