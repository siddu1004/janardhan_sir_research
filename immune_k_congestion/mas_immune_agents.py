"""
Human-Body Multi-Agent System & Two-Way Communication Layer for HIS-CM
======================================================================
Maps biological immune roles onto an asynchronous/two-way agent message bus:
  - LineSensorAgent (Innate Receptor / Dendritic Cell): scans AC branch flows
  - CytokineService (Chemical Signalling): computes AC Generator Shift Factors S
  - GeneratorAgent (WBC / B-Cell Effectors): verifies local limits & negotiates
  - ImmuneManagerAgent (Thymus / T-Helper): coordinates MAS + AI Cortex + CLONALG
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import json
from typing import Callable, Dict, List
import time
import numpy as np

from congestion import ImmuneCongestionManager, PAPER_COST
from ai_cortex import BaseAICortex, DeterministicExpertCortex


@dataclass
class Message:
    seq: int
    timestamp: str
    sender: str
    recipient: str
    msg_type: str
    payload: dict


class MessageBus:
    """In-memory two-way agent message bus with full audit logging."""

    def __init__(self):
        self.log: List[Message] = []
        self._seq = 0

    def _next_msg(self, sender: str, recipient: str, msg_type: str, payload: dict) -> Message:
        self._seq += 1
        msg = Message(
            seq=self._seq,
            timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            sender=sender,
            recipient=recipient,
            msg_type=msg_type,
            payload=payload,
        )
        self.log.append(msg)
        return msg

    def send(self, sender: str, recipient: str, msg_type: str, payload: dict) -> Message:
        return self._next_msg(sender, recipient, msg_type, payload)

    def request(
        self,
        sender: str,
        recipient: str,
        msg_type: str,
        payload: dict,
        handler: Callable[[Message], tuple],
    ) -> tuple:
        req = self._next_msg(sender, recipient, msg_type, payload)
        reply_type, reply_payload = handler(req)
        rep = self._next_msg(recipient, sender, reply_type, reply_payload)
        return req, rep

    def export_json(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump([asdict(m) for m in self.log], fh, indent=2)


class LineSensorAgent:
    """Innate receptor / dendritic cell: detects thermal infections & danger zones."""

    def __init__(self, bus: MessageBus, name: str = "LineSensorAgent"):
        self.bus = bus
        self.name = name

    def scan(self, problem, eval_result: dict, recipient: str = "ImmuneManagerAgent") -> Message:
        fl = eval_result["pf"]["flows"]
        infected = problem.global_branch_ids(eval_result["infected"])
        danger = problem.global_branch_ids(eval_result["danger"])
        details = [
            {
                "branch_idx": int(problem.active_branches[i]),
                "from": int(fl["from"][i]),
                "to": int(fl["to"][i]),
                "flow_MW": round(float(eval_result["flow"][i]), 3),
                "limit_MW": float(problem.limit),
                "overload_MW": round(float(eval_result["over"][i]), 3),
            }
            for i in eval_result["infected"]
        ]
        msg_type = "ANTIGEN_ALERT" if infected else "HEALTHY_SURVEILLANCE"
        return self.bus.send(
            self.name,
            recipient,
            msg_type,
            {
                "load_scale": float(problem.load_scale),
                "outage_branches": list(problem.outage_branches),
                "infected_branches": infected,
                "danger_branches": danger,
                "total_overload_MW": round(float(eval_result["over"].sum()), 3),
                "details": details,
            },
        )


class CytokineService:
    """Computes AC Generator Shift Factors S[line, gen] = dPf/dPg upon query."""

    def __init__(self, engine: ImmuneCongestionManager, name: str = "CytokineService"):
        self.engine = engine
        self.name = name
        self.last_S = None

    def handle_query(self, problem, x0: np.ndarray, base_eval: dict):
        def _handler(req: Message) -> tuple:
            S = self.engine.cytokine_map(problem, x0, base_eval)
            self.last_S = S
            infected_local = req.payload.get("infected_local", [])
            top_sens = []
            for loc in infected_local:
                g_glob = int(problem.active_branches[loc])
                row = S[loc]
                ranked = sorted(range(len(row)), key=lambda j: abs(row[j]), reverse=True)[:3]
                for j in ranked:
                    top_sens.append({
                        "branch_idx": g_glob,
                        "ctrl_idx": int(j),
                        "gen_idx": int(problem.ctrl[j]),
                        "dP_dPg": round(float(row[j]), 4),
                    })
            return "CYTOKINE_RESPONSE", {
                "n_probes": len(x0),
                "top_cytokine_sensitivities": top_sens,
            }
        return _handler


class GeneratorAgent:
    """Autonomous generator agent (WBC / B-cell effector) with local negotiation."""

    def __init__(self, gen_idx: int, bus_id: int, pmin: float, pmax: float,
                 cost_tuple: tuple, is_slack: bool = False):
        self.gen_idx = gen_idx
        self.bus_id = bus_id
        self.pmin = float(pmin)
        self.pmax = float(pmax)
        self.cost_tuple = cost_tuple
        self.is_slack = is_slack
        self.current_pg = 0.0
        self.name = f"GeneratorAgent_G{gen_idx}"

    def marginal_cost(self, pg: float) -> float:
        a, b, _ = self.cost_tuple
        return float(2.0 * a * pg + b)

    def handle_proposal(self, msg: Message) -> tuple:
        target = float(msg.payload["target_pg"])
        if self.pmin - 1e-6 <= target <= self.pmax + 1e-6:
            accepted = float(np.clip(target, self.pmin, self.pmax))
            self.current_pg = accepted
            return "DISPATCH_ACK", {
                "gen_idx": self.gen_idx,
                "bus": self.bus_id,
                "is_slack": self.is_slack,
                "accepted_pg_MW": round(accepted, 4),
                "marginal_cost": round(self.marginal_cost(accepted), 4),
            }
        clipped = float(np.clip(target, self.pmin, self.pmax))
        self.current_pg = clipped
        return "DISPATCH_COUNTER", {
            "gen_idx": self.gen_idx,
            "bus": self.bus_id,
            "is_slack": self.is_slack,
            "requested_pg_MW": round(target, 4),
            "counter_pg_MW": round(clipped, 4),
            "reason": f"clipped to [{self.pmin:.1f}, {self.pmax:.1f}] MW",
        }


class ImmuneManagerAgent:
    """Thymus / T-Helper coordinator linking MAS agents, AI Cortex, and HIS-CM."""

    def __init__(self, cortex: BaseAICortex = None, engine: ImmuneCongestionManager = None,
                 bus: MessageBus = None):
        self.cortex = cortex if cortex is not None else DeterministicExpertCortex()
        self.engine = engine if engine is not None else ImmuneCongestionManager()
        self.bus = bus if bus is not None else MessageBus()
        self.sensor = LineSensorAgent(self.bus)
        self.cytokine = CytokineService(self.engine)
        self.name = "ImmuneManagerAgent"

    def _build_gen_agents(self, problem) -> List[GeneratorAgent]:
        gen = problem.case["gen"]
        agents = []
        for k in range(len(gen)):
            agents.append(GeneratorAgent(
                gen_idx=k,
                bus_id=int(gen[k, 0]),
                pmin=gen[k, 9],
                pmax=gen[k, 8],
                cost_tuple=problem.coeffs[k],
                is_slack=(k == problem.slack),
            ))
        return agents

    def solve(self, problem, x0: np.ndarray, scenario_name: str = "Scenario",
              verbose: bool = False) -> dict:
        t0 = time.perf_counter()
        ev0 = problem.evals
        x0 = np.clip(np.asarray(x0, float), problem.lb, problem.ub)
        e0 = problem.evaluate(x0)
        gen_agents: Dict[int, GeneratorAgent] = {ag.gen_idx: ag for ag in self._build_gen_agents(problem)}
        for ag in gen_agents.values():
            ag.current_pg = float(e0["pf"]["Pg"][ag.gen_idx]) if e0["pf"] is not None else 0.0

        # 1. Innate surveillance
        alert_msg = self.sensor.scan(problem, e0, recipient=self.name)
        if e0["feasible"]:
            self.bus.send(
                self.name,
                "AllAgents",
                "SELF_TOLERANCE_NO_ACTION",
                {
                    "scenario": scenario_name,
                    "cost_usd": round(float(e0["cost"]), 2),
                    "evals": problem.evals - ev0,
                    "note": "No thermal/voltage antigen detected; homeostasis preserved.",
                },
            )
            return {
                "best": e0,
                "evals": problem.evals - ev0,
                "generations": 0,
                "memory_hit": False,
                "directive": {"mode": "self_tolerance", "rationale": "Healthy grid"},
                "audit": {"approved": True, "notes": "No action needed"},
                "time_s": 0.0,
                "feas_history": [(problem.evals - ev0, float(e0["cost"]))],
                "messages_count": len(self.bus.log),
            }

        # 2. Check immunological memory & query cytokines if primary infection
        sig = self.engine._signature(problem, e0)
        mem_hit = bool(self.engine.recall(problem, sig))
        S = None
        top_sens = []
        if not mem_hit:
            _, cyto_rep = self.bus.request(
                self.name,
                self.cytokine.name,
                "CYTOKINE_QUERY",
                {"infected_local": e0["infected"].tolist(), "scenario": scenario_name},
                self.cytokine.handle_query(problem, x0, e0),
            )
            S = self.cytokine.last_S
            top_sens = cyto_rep.payload["top_cytokine_sensitivities"]

        # 3. Consult AI Cortex (two-way request -> directive)
        mc = {
            int(ag.gen_idx): round(ag.marginal_cost(ag.current_pg), 4)
            for ag in gen_agents.values()
        }
        ai_ctx = {
            "scenario": scenario_name,
            "memory_hit": mem_hit,
            "n_infected": len(e0["infected"]),
            "infected_branches": alert_msg.payload["infected_branches"],
            "max_overload_mw": float(e0["over"].max(initial=0.0)),
            "contingency": bool(problem.outage_branches),
            "top_cytokine_sensitivities": top_sens,
            "marginal_costs": mc,
        }
        _, dir_msg = self.bus.request(
            self.name,
            f"AICortex:{self.cortex.name}",
            "AI_CONSULT_REQUEST",
            ai_ctx,
            lambda req: ("AI_STRATEGY_DIRECTIVE", self.cortex.advise_strategy(req.payload)),
        )
        directive = dir_msg.payload

        # 4. Run HIS-CM optimization engine guided by the AI directive
        res = self.engine.respond(
            problem,
            x0,
            coeffs=problem.coeffs,
            verbose=verbose,
            directive=directive,
            S_precomputed=S,
            e0_precomputed=e0,
            ev0_override=ev0,
        )
        best = res["best"]
        pg_prop = best["pf"]["Pg"] if best["pf"] is not None else problem.full_pg(best["x"])

        # 5. Two-way dispatch negotiation with all GeneratorAgents
        ack_ctrl = []
        for idx in problem.ctrl:
            ag = gen_agents[int(idx)]
            _, rep = self.bus.request(
                self.name,
                ag.name,
                "DISPATCH_PROPOSAL",
                {"target_pg": float(pg_prop[int(idx)])},
                ag.handle_proposal,
            )
            val = rep.payload.get("accepted_pg_MW", rep.payload.get("counter_pg_MW"))
            ack_ctrl.append(float(val))
        # Notify slack agent of expected solved balance
        slack_ag = gen_agents[problem.slack]
        self.bus.request(
            self.name,
            slack_ag.name,
            "DISPATCH_PROPOSAL",
            {"target_pg": float(pg_prop[problem.slack])},
            slack_ag.handle_proposal,
        )

        # If any agent countered away from best["x"], re-evaluate acknowledged setpoint
        ack_arr = np.asarray(ack_ctrl, float)
        if np.max(np.abs(ack_arr - best["x"])) > 1e-3:
            best = problem.evaluate(ack_arr)

        # 6. Two-way AI Cortex verification audit
        pf_best = best["pf"]
        before_snap = {
            "cost_usd": round(float(e0["cost"]), 2),
            "max_flow_mw": round(float(e0["flow"].max(initial=0.0)), 2),
        }
        after_snap = {
            "cost_usd": round(float(best["cost"]), 2),
            "max_flow_mw": round(float(best["flow"].max(initial=0.0)), 2),
            "limit_mw": float(problem.limit),
            "vmin_pu": round(float(pf_best["Vm"].min()), 4) if pf_best else 0.0,
            "vmax_pu": round(float(pf_best["Vm"].max()), 4) if pf_best else 0.0,
            "vmin_lim": float(problem.vmin.min()),
            "vmax_lim": float(problem.vmax.max()),
            "slack_within_limits": bool(
                pf_best is not None
                and problem.pmin[problem.slack] - 1e-4 <= pf_best["Pg"][problem.slack] <= problem.pmax[problem.slack] + 1e-4
            ),
        }
        _, audit_msg = self.bus.request(
            self.name,
            f"AICortex:{self.cortex.name}",
            "AI_AUDIT_REQUEST",
            {"before": before_snap, "after": after_snap},
            lambda req: ("AI_AUDIT_VERDICT", self.cortex.verify_dispatch(req.payload["before"], req.payload["after"])),
        )

        res["best"] = best
        res["directive"] = directive
        res["audit"] = audit_msg.payload
        res["messages_count"] = len(self.bus.log)
        res["time_s"] = time.perf_counter() - t0
        return res
