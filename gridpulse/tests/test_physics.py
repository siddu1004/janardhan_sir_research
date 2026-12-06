import pytest
import numpy as np
from gridpulse.core.sim_engine import GridSim

def test_load_flow_and_ptdf():
    sim = GridSim()
    sim.reset_grid()
    
    # 1. Verify load flow converges on base grid
    success = sim.run_power_flow()
    assert success is True
    assert sim.last_load_flow_converged is True
    
    # 2. Check PTDF matrices shapes
    ptdf = sim.get_ptdf_matrix()
    assert ptdf.shape == (37, 33)
    assert isinstance(ptdf, np.ndarray)
    
    zone_ptdf = sim.get_zone_ptdf()
    assert zone_ptdf.shape == (37, 8)
    assert isinstance(zone_ptdf, np.ndarray)
    
def test_congestion_detection():
    sim = GridSim()
    sim.reset_grid()
    
    # Artificially lower line limits to force congestion on nominal load.
    # Scale relative to the solved base loading so the test does not depend on the
    # pandapower version's default case30 ratings (a fixed /3 no longer overloads any line).
    assert sim.run_power_flow() is True
    base_max = float(sim.net.res_line.loading_percent.max())
    sim.net.line.max_i_ka *= base_max / (2.0 * sim.congestion_threshold)

    success = sim.run_power_flow()
    assert success is True
    assert len(sim.congested_lines) > 0
    
    # Clean up
    sim.reset_grid()

def test_gwo_tlbo_solvers():
    """Verify that GWO and TLBO swappable solvers execute successfully without errors."""
    import pandapower.networks as pn
    from swappable_solvers import run_gwo_with_scope, run_tlbo_with_scope
    net = pn.case30()
    pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
    pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
    p_base = net.gen["p_mw"].values.copy()
    cost_args = (
        np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
        np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
        np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
        0.02, 2.0, 50.0
    )
    
    conv_gwo, _, _, cost_gwo, _, _, _ = run_gwo_with_scope(
        net, [4], p_base, pmin, pmax, cost_args, max_iter=2
    )
    assert cost_gwo > 0.0
    
    conv_tlbo, _, _, cost_tlbo, _, _, _ = run_tlbo_with_scope(
        net, [4], p_base, pmin, pmax, cost_args, max_iter=2
    )
    assert cost_tlbo > 0.0

def test_opf_failsafe_pp():
    """Verify that OPF fail-safe agent can run pandapower runopp() override successfully."""
    import pandapower.networks as pn
    from run_shadow_ablation import run_opf_failsafe_pp
    net = pn.case30()
    pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
    pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
    cost_args = (
        np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
        np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
        np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
        0.02, 2.0, 50.0
    )
    success, p_opf, net_opf = run_opf_failsafe_pp(net, pmin, pmax, cost_args)
    assert success is True
    assert len(p_opf) == 5

def test_custom_slack_bus_solver():
    """Verify that topological slack bus swapping to Bus 2 works correctly."""
    from app_copilot import _build_net_with_custom_loads
    import pandapower as pp
    
    loads = [0.0] * 29
    net, pmin, pmax, c_args, total_load, gen_short, msg = _build_net_with_custom_loads(
        "case30", loads, gen_bus1=50.0, gen_bus2=None, slack_bus=2
    )
    
    # 1. Verify that Slack bus is at Bus 2 (bus index 1 in case30)
    assert net.ext_grid.bus.iloc[0] == 1
    # 2. Verify that there is a generator at Bus 1 (bus index 0 in case30)
    assert 0 in net.gen.bus.values
    # 3. Verify that the generator at Bus 2 is removed (to avoid dual slack conflict)
    assert 1 not in net.gen.bus.values
    # 4. Verify that power flow converges
    pp.runpp(net, algorithm="nr")
    assert net.converged is True

def test_solve_nr_custom():
    """Verify that solve_nr_custom() converges on case30 grid and computes correct voltages."""
    import pandapower as pp
    import pandapower.networks as pn
    from resolve_grid_congestion import solve_nr_custom
    
    net = pn.case30()
    # Populate Ybus first via standard runpp
    pp.runpp(net, algorithm="nr")
    assert net.converged is True
    
    # Extract voltages computed by pandapower
    v_ref = net._ppc["internal"]["V"].copy()
    
    # Resolve from flat start using solve_nr_custom
    solve_nr_custom(net, max_iter=25, tol=1e-6)
    v_mine = net._ppc["internal"]["V"]
    
    # Assert they match
    max_diff = np.max(np.abs(v_ref - v_mine))
    assert max_diff < 1e-4


