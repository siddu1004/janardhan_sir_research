import numpy as np
from powerflow import solve_from_dicts

def newton_raphson_power_flow(bus_data, line_data, base_mva=100.0, tol=1e-6, max_iter=50):
    """
    Reference Newton-Raphson AC power flow solver.
    Delegates to the authoritative unified solver in powerflow.py.
    """
    return solve_from_dicts(
        bus_data=bus_data,
        line_data=line_data,
        base_mva=base_mva,
        tol=tol,
        max_iter=max_iter,
        enforce_qlimits=False,
        use_damping=False,
        verbose=False
    )
