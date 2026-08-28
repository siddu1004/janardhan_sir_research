# pyrefly: ignore [missing-import]
import os
import yaml
import numpy as np
import pandapower as pp
import pandapower.networks as pn
from pandapower.pypower.makePTDF import makePTDF

import powerflow
from powerflow import (
    BUS_DATA as IEEE30_BUS_DATA,
    GEN_DATA as IEEE30_GEN_DATA,
    BRANCH_DATA as IEEE30_BRANCH_DATA,
    NB as IEEE30_NB,
    SLACK_BUS as IEEE30_SLACK_BUS,
    BASE_MVA as IEEE30_BASE_MVA,
    newton_raphson,
    line_flows,
    compute_ptdf as compute_ieee30_ptdf,
)


class GridSim:
    """
    Grid simulation engine supporting:
      1. IEEE 30-bus test system solved directly with pure NumPy Newton-Raphson AC power flow (Saadat).
      2. case33bw distribution test system with renewable generation.
    """
    def __init__(self, config_path=None):
        if config_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            config_path = os.path.join(base_dir, "config.yaml")
        
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            
        self.net_name = self.config["grid"]["network_name"]
        self.voll = self.config["grid"]["voll_rs_per_mwh"]
        self.congestion_threshold = self.config["grid"]["congestion_threshold_percent"]
        self.voltage_min = self.config["grid"]["voltage_lower_bound_pu"]
        self.voltage_max = self.config["grid"]["voltage_upper_bound_pu"]
        
        # Initialize network
        if self.net_name == "case33bw":
            self.net = pn.case33bw()
            pp.create_sgen(self.net, bus=14, p_mw=0.0, q_mvar=0.0, name="Solar PV")
            pp.create_sgen(self.net, bus=24, p_mw=0.0, q_mvar=0.0, name="Wind WT")
            pp.runpp(self.net, algorithm="nr", numba=False)
            self.net.line["max_i_ka"] = np.maximum(self.net.res_line.i_ka * 1.35, 1.0)
            self.baseline_p_mw = self.net.load.p_mw.copy()
            self.baseline_q_mvar = self.net.load.q_mvar.copy()
        elif self.net_name in ["case30", "ieee30"]:
            self.net = pn.case30()
            pp.runpp(self.net, algorithm="nr", numba=False)
            self.baseline_p_mw = self.net.load.p_mw.copy()
            self.baseline_q_mvar = self.net.load.q_mvar.copy()
        else:
            raise ValueError(f"Unknown network name: {self.net_name}")
            
        # IEEE 30-bus native state
        self.ieee30_bus_data = dict(IEEE30_BUS_DATA)
        self.ieee30_gen_data = dict(IEEE30_GEN_DATA)
        self.ieee30_branch_data = list(IEEE30_BRANCH_DATA)
        self.ieee30_line_limits_mw = np.full(len(IEEE30_BRANCH_DATA), 30.0) # 30 MW thermal limit
        
        # Zone mappings
        self.zones = self.config.get("zones", [])
        self.bus_to_zone = {}
        for zone_idx, z in enumerate(self.zones):
            for b in z["buses"]:
                self.bus_to_zone[b] = zone_idx
                 
        self.last_load_flow_converged = True
        self.congested_lines = []
        
    def reset_grid(self):
        """Reset grid to baseline loads."""
        if hasattr(self, 'net') and self.net is not None:
            self.net.load.p_mw = self.baseline_p_mw.copy()
            self.net.load.q_mvar = self.baseline_q_mvar.copy()
            self.net.load.controllable = False
            if "sgen" in self.net and len(self.net.sgen) > 0:
                self.net.sgen.p_mw = 0.0
                self.net.sgen.q_mvar = 0.0
        self.ieee30_bus_data = dict(IEEE30_BUS_DATA)
        self.ieee30_gen_data = dict(IEEE30_GEN_DATA)
        self.congested_lines = []
        self.last_load_flow_converged = True

    def run_newton_raphson_ieee30(self, gen_dispatch=None, load_mods=None):
        """
        Run pure NumPy Newton-Raphson AC power flow on the IEEE 30-bus test system.
        """
        bus_data = dict(self.ieee30_bus_data)
        gen_data = dict(self.ieee30_gen_data)
        
        if gen_dispatch is not None:
            for g_bus, p_val in gen_dispatch.items():
                gen_data[g_bus] = float(p_val)
                
        if load_mods is not None:
            for b_idx, (p_d, q_d) in load_mods.items():
                b_type, _, _, bs, vm = bus_data[b_idx]
                bus_data[b_idx] = (b_type, float(p_d), float(q_d), bs, vm)
                
        v, theta, p_calc, q_calc, it, ybus = newton_raphson(
            bus_data, gen_data, self.ieee30_branch_data, IEEE30_NB, IEEE30_SLACK_BUS, IEEE30_BASE_MVA
        )
        flows, total_loss = line_flows(v, theta, self.ieee30_branch_data, IEEE30_BASE_MVA)
        
        converged = it < 30
        self.last_load_flow_converged = converged
        
        # Check overloads (>30 MW limit)
        self.congested_lines = []
        for idx, (f, t, p_ft, q_ft, loss) in enumerate(flows):
            s_mag = np.sqrt(p_ft**2 + q_ft**2)
            limit = self.ieee30_line_limits_mw[idx]
            loading_pct = (abs(p_ft) / limit) * 100.0
            if loading_pct > self.congestion_threshold:
                self.congested_lines.append({
                    "line_id": idx,
                    "from_bus": f,
                    "to_bus": t,
                    "flow_mw": p_ft,
                    "loading": loading_pct,
                    "limit_mw": limit
                })
                
        return {
            "converged": converged,
            "iterations": it + 1,
            "v_mag": v,
            "theta_rad": theta,
            "p_calc_mw": p_calc * IEEE30_BASE_MVA,
            "q_calc_mvar": q_calc * IEEE30_BASE_MVA,
            "flows": flows,
            "total_loss_mw": total_loss,
            "congested_lines": self.congested_lines
        }

    def update_renewables(self, hour):
        """Update solar and wind generation based on the hour of the day."""
        solar_rad = max(0.0, np.sin(np.pi * max(0.0, hour - 6) / 12)) if 6 <= hour <= 18 else 0.0
        solar_p = 1.0 * solar_rad
        
        wind_p = 0.7 * (0.5 + 0.3 * np.cos(2 * np.pi * hour / 24) + 0.1 * np.random.randn())
        wind_p = max(0.0, min(wind_p, 1.2))
        
        if hasattr(self, 'net') and "sgen" in self.net and len(self.net.sgen) > 0:
            self.net.sgen.loc[self.net.sgen.name == "Solar PV", "p_mw"] = solar_p
            self.net.sgen.loc[self.net.sgen.name == "Wind WT", "p_mw"] = wind_p
            
        return {
            "solar_mw": float(solar_p),
            "wind_mw": float(wind_p)
        }
        
    def set_zone_demands(self, zone_demands):
        """Set demands for each zone in the distribution network."""
        for zone_idx, z in enumerate(self.zones):
            buses = z["buses"]
            target_p = zone_demands[zone_idx]
            
            load_mask = self.net.load.bus.isin(buses)
            if not load_mask.any():
                continue
                
            total_baseline_p = self.baseline_p_mw[load_mask].sum()
            if total_baseline_p > 0:
                scale = target_p / total_baseline_p
                self.net.load.loc[load_mask, "p_mw"] = self.baseline_p_mw[load_mask] * scale
                self.net.load.loc[load_mask, "q_mvar"] = self.baseline_q_mvar[load_mask] * scale
            else:
                num_loads = load_mask.sum()
                self.net.load.loc[load_mask, "p_mw"] = target_p / num_loads
                self.net.load.loc[load_mask, "q_mvar"] = (target_p * 0.1) / num_loads

    def run_power_flow(self):
        """Run AC power flow and return convergence status."""
        try:
            pp.runpp(self.net, algorithm="nr", numba=False)
            self.last_load_flow_converged = True
        except Exception:
            self.last_load_flow_converged = False
            return False
            
        loadings = self.net.res_line.loading_percent.values
        self.congested_lines = []
        for line_idx, loading in enumerate(loadings):
            if loading > self.congestion_threshold:
                self.congested_lines.append({
                    "line_id": line_idx,
                    "loading": loading,
                    "flow_mw": self.net.res_line.p_from_mw.values[line_idx],
                    "max_i_ka": self.net.line.max_i_ka.values[line_idx]
                })
        return True

    def get_ptdf_matrix(self):
        """Compute PTDF matrix."""
        if not self.last_load_flow_converged:
            pp.runpp(self.net, algorithm="nr", numba=False)
            
        ppc = self.net._ppc
        baseMVA = ppc["baseMVA"]
        bus = ppc["bus"]
        branch = ppc["branch"]
        return makePTDF(baseMVA, bus, branch)

    def get_zone_ptdf(self):
        """Aggregate PTDF matrix to zone level."""
        ptdf = self.get_ptdf_matrix()
        n_lines = ptdf.shape[0]
        n_zones = len(self.zones)
        zone_ptdf = np.zeros((n_lines, n_zones))
        for zone_idx, z in enumerate(self.zones):
            buses = z["buses"]
            zone_ptdf[:, zone_idx] = np.mean(ptdf[:, buses], axis=1)
        return zone_ptdf

    def run_opf_failsafe(self):
        """Execute OPF fail-safe to curtail load at VoLL when pricing fails."""
        self.net.load["controllable"] = True
        self.net.load["min_p_mw"] = 0.0
        self.net.load["max_p_mw"] = self.net.load["p_mw"]
        self.net.load["min_q_mvar"] = 0.0
        self.net.load["max_q_mvar"] = self.net.load["q_mvar"]
        
        if "poly_cost" in self.net:
            self.net.poly_cost = self.net.poly_cost.drop(self.net.poly_cost.index)
            
        pp.create_poly_cost(self.net, 0, "ext_grid", cp1_eur_per_mw=100.0)
        for load_idx in self.net.load.index:
            pp.create_poly_cost(self.net, load_idx, "load", cp1_eur_per_mw=-self.voll)
            
        try:
            pp.runopp(self.net, numba=False)
            success = True
        except Exception:
            success = False
            
        if success:
            curtailed_mw = 0.0
            actual_load_mw = 0.0
            nominal_load_mw = 0.0
            
            for load_idx in self.net.load.index:
                nom = self.net.load.loc[load_idx, "max_p_mw"]
                act = self.net.res_load.loc[load_idx, "p_mw"]
                curtailed_mw += max(0.0, nom - act)
                actual_load_mw += act
                nominal_load_mw += nom
                
            gen_cost = self.net.res_ext_grid.p_mw.values[0] * 100.0
            curtailment_cost = curtailed_mw * self.voll
            self.net.load["controllable"] = False
            return {
                "success": True,
                "curtailed_mw": curtailed_mw,
                "curtailment_cost": curtailment_cost,
                "gen_cost": gen_cost,
                "total_cost": gen_cost + curtailment_cost
            }
        else:
            self.net.load["controllable"] = False
            total_p = self.net.load.p_mw.sum()
            return {
                "success": False,
                "curtailed_mw": total_p * 0.5,
                "curtailment_cost": (total_p * 0.5) * self.voll,
                "gen_cost": total_p * 0.5 * 100.0,
                "total_cost": (total_p * 0.5) * self.voll + (total_p * 0.5 * 100.0)
            }
