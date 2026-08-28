import os
import sys
import numpy as np

# Ensure workspace root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from powerflow import (
    BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA,
    newton_raphson, line_flows, build_ybus
)

def NpClose(a, b, tol=1e-5):
    return np.isclose(a, b, atol=tol)

def test_newton_raphson_validation_textbook_equations():
    """
    Validates the powerflow.py Newton-Raphson implementation against analytical textbook formulas:
      P_i = |V_i| * sum_k |V_k| * (G_ik cos(theta_ik) + B_ik sin(theta_ik))
      Q_i = |V_i| * sum_k |V_k| * (G_ik sin(theta_ik) - B_ik cos(theta_ik))
    and confirms power balance: Total Generation = Total Load + Total Losses.
    """
    v, theta, p_calc, q_calc, it, ybus = newton_raphson(
        BUS_DATA, GEN_DATA, BRANCH_DATA, NB, SLACK_BUS, BASE_MVA
    )
    
    G = ybus.real
    B = ybus.imag
    
    for i in range(NB):
        p_manual = sum(
            v[i] * v[k] * (G[i, k] * np.cos(theta[i] - theta[k]) + B[i, k] * np.sin(theta[i] - theta[k]))
            for k in range(NB)
        )
        q_manual = sum(
            v[i] * v[k] * (G[i, k] * np.sin(theta[i] - theta[k]) - B[i, k] * np.cos(theta[i] - theta[k]))
            for k in range(NB)
        )
        assert NpClose(p_calc[i], p_manual, tol=1e-8), f"Bus {i+1} active power mismatch"
        assert NpClose(q_calc[i], q_manual, tol=1e-8), f"Bus {i+1} reactive power mismatch"
        
    flows, total_loss = line_flows(v, theta, BRANCH_DATA, BASE_MVA)
    
    # Total generation active power: Slack P + sum of PV Pg
    total_gen_p = p_calc[SLACK_BUS - 1] * BASE_MVA + sum(GEN_DATA.values())
    total_load_p = sum(d[1] for d in BUS_DATA.values())
    
    # Power balance: Generation = Load + Losses
    assert NpClose(total_gen_p, total_load_p + total_loss, tol=1e-4), (
        f"Active power balance error: Gen={total_gen_p:.3f} MW, Load+Loss={total_load_p + total_loss:.3f} MW"
    )
    print("Deterministic validation test passed. Textbook formulas match powerflow solver exactly.")


if __name__ == "__main__":
    test_newton_raphson_validation_textbook_equations()
    print("All physics validation tests passed successfully!")
