import os
import sys
import numpy as np

# Ensure workspace root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from powerflow import (
    BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA, TOL, MAX_IT,
    newton_raphson, line_flows, solve_from_dicts
)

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

def test_powerflow_3bus_crosscheck():
    # Run test A (untapped tap=1.0)
    V_mine, flows_mine, it_mine, conv_mine = solve_from_dicts(
        bus_data_3bus, line_data_3bus, base_mva=100.0, tol=1e-6
    )
    assert conv_mine is True
    assert len(V_mine) == 3
    assert len(flows_mine) == 6
    
    # Run test B (tapped tap=0.95)
    line_data_tap = [dict(ld) for ld in line_data_3bus]
    for ld in line_data_tap:
        if (ld['fbus'] == 1 and ld['tbus'] == 2) or (ld['fbus'] == 2 and ld['tbus'] == 1):
            ld['tap'] = 0.95
            
    V_mine_tap, flows_mine_tap, it_mine_tap, conv_mine_tap = solve_from_dicts(
        bus_data_3bus, line_data_tap, base_mva=100.0, tol=1e-6
    )
    assert conv_mine_tap is True
    assert np.isclose(np.abs(V_mine_tap[0]), 1.05)


def test_powerflow_saadat_ieee30_base():
    """Validate Saadat IEEE 30-bus Newton-Raphson power flow solver."""
    v, theta, p_calc, q_calc, it, ybus = newton_raphson(
        BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA, tol=TOL, max_it=MAX_IT
    )
    assert it < MAX_IT
    assert len(v) == 30
    assert len(theta) == 30
    assert np.isclose(v[0], 1.0600)
    assert np.isclose(theta[0], 0.0)
    assert np.isclose(p_calc[0] * BASE_MVA, 442.463, atol=1e-2)
    
    flows, total_loss = line_flows(v, theta, BRANCH_DATA, BASE_MVA)
    assert len(flows) == 41
    assert np.isclose(total_loss, 58.563, atol=1e-2)


if __name__ == "__main__":
    test_powerflow_3bus_crosscheck()
    test_powerflow_saadat_ieee30_base()
    print("All powerflow unit tests passed successfully!")
