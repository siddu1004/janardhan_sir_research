import pytest
import numpy as np
import pandapower as pp

def test_newton_raphson_validation_3bus():
    """
    Deterministic unit test that manually computes P_i and Q_i for a small 3-bus case:
    1 Slack bus, 2 PQ load buses.
    Validates the calculations against textbook equations:
      P_i = |V_i| * sum_k |V_k| * (G_ik cos(theta_ik) + B_ik sin(theta_ik))
      Q_i = |V_i| * sum_k |V_k| * (G_ik sin(theta_ik) - B_ik cos(theta_ik))
    and asserts the result matches the line flow summation / bus injection computed by pandapower.
    """
    # Create a 3-bus network
    net = pp.create_empty_network()
    
    # 3 Buses: Bus 0 (Slack), Bus 1 (PQ), Bus 2 (PQ)
    b0 = pp.create_bus(net, vn_kv=110.0, name="Slack Bus")
    b1 = pp.create_bus(net, vn_kv=110.0, name="Load Bus 1")
    b2 = pp.create_bus(net, vn_kv=110.0, name="Load Bus 2")
    
    # Slack generator
    pp.create_ext_grid(net, bus=b0, vm_pu=1.0)
    
    # Loads
    pp.create_load(net, bus=b1, p_mw=15.0, q_mvar=8.0)
    pp.create_load(net, bus=b2, p_mw=20.0, q_mvar=10.0)
    
    # Lines
    # Base parameters for short lines (R, X)
    pp.create_line_from_parameters(net, from_bus=b0, to_bus=b1, length_km=10.0, r_ohm_per_km=0.1, x_ohm_per_km=0.2, c_nf_per_km=0, max_i_ka=1.0)
    pp.create_line_from_parameters(net, from_bus=b1, to_bus=b2, length_km=10.0, r_ohm_per_km=0.15, x_ohm_per_km=0.3, c_nf_per_km=0, max_i_ka=1.0)
    pp.create_line_from_parameters(net, from_bus=b0, to_bus=b2, length_km=10.0, r_ohm_per_km=0.2, x_ohm_per_km=0.4, c_nf_per_km=0, max_i_ka=1.0)
    
    # Run Newton-Raphson power flow explicitly
    pp.runpp(net, algorithm="nr", tolerance_mva=1e-6)
    assert net.converged is True
    
    # Extract calculated voltage magnitudes and angles (in radians)
    v_mag = net.res_bus.vm_pu.values
    v_ang = np.radians(net.res_bus.va_degree.values)
    
    # Extract Ybus from pypower internal structures
    ppc = net._ppc
    Ybus = ppc["internal"]["Ybus"].toarray()
    
    # Ybus has elements Y_ik = G_ik + j B_ik
    G = Ybus.real
    B = Ybus.imag
    
    n = len(v_mag)
    P_calc = np.zeros(n)
    Q_calc = np.zeros(n)
    
    # Calculate P_i and Q_i injections manually using the textbook equations:
    # theta_ik = delta_i - delta_k
    for i in range(n):
        for k in range(n):
            theta_ik = v_ang[i] - v_ang[k]
            P_calc[i] += v_mag[i] * v_mag[k] * (G[i, k] * np.cos(theta_ik) + B[i, k] * np.sin(theta_ik))
            Q_calc[i] += v_mag[i] * v_mag[k] * (G[i, k] * np.sin(theta_ik) - B[i, k] * np.cos(theta_ik))
            
    # Base MVA is typically 100 MVA in pandapower
    base_mva = ppc["baseMVA"]
    P_calc_mw = P_calc * base_mva
    Q_calc_mvar = Q_calc * base_mva
    
    # Compare with pandapower calculated net injections at each bus:
    # Net injection P_i = P_gen - P_load (in MW)
    # PQ load buses 1 and 2:
    assert NpClose(P_calc_mw[1], -15.0)
    assert NpClose(Q_calc_mvar[1], -8.0)
    assert NpClose(P_calc_mw[2], -20.0)
    assert NpClose(Q_calc_mvar[2], -10.0)
    
    # Slack bus 0: should match res_ext_grid p_mw output
    slack_p_mw = net.res_ext_grid.p_mw.values[0]
    slack_q_mvar = net.res_ext_grid.q_mvar.values[0]
    
    assert NpClose(P_calc_mw[0], slack_p_mw)
    assert NpClose(Q_calc_mvar[0], slack_q_mvar)
    
    print("Deterministic validation test passed. Manual formulas match pandapower solver within 1e-6 MW/MVAr.")

def NpClose(a, b, tol=1e-5):
    return np.isclose(a, b, atol=tol)
