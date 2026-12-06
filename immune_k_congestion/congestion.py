"""
Human-Immune-System Congestion Management (HIS-CM) + PSO & GA Baselines
=======================================================================

Biological analogy -> power-system mechanism
--------------------------------------------
Body                                   | Grid (this code)
---------------------------------------|---------------------------------------------
Breathing / homeostasis, not "decided" | Loads drift on their own (load_scale); the
                                       | slack bus keeps P balance automatically.
Innate surveillance (receptors         | SURVEILLANCE: after every load flow each line
 detect "non-self" / danger signals)   | is a sensor; loading > 100 % = infection
                                       | (antigen), > 90 % = danger/inflammation alert.
Antigen signature                      | Set of infected global branch IDs + outage state.
Cytokine signalling: tells WBCs WHERE  | CYTOKINE MAP: AC generator shift factors
 the infection is                      | S[line, gen] = dFlow_line/dPg (measured via
                                       | +1 MW probes on the full AC NR solver).
Neutrophils: fast, targeted, crude     | INNATE RESPONSE: min-norm projection along S
                                       | driving infected lines under limit -> seeds.
B-cells, clonal selection, affinity    | ADAPTIVE RESPONSE (CLONALG): antibody = dispatch
 maturation (best binders clone more,  | vector; better binders clone more and mutate
 mutate less)                          | less; infected clones move via chemotaxis.
Bone marrow: new naive cells           | RECEPTOR EDITING: worst antibodies replaced by
                                       | random new ones (keeps diversity).
Homeostatic repair                     | Slack-range repair of each clone.
Regulatory T-cells end the response    | Stop after `stall` generations without gain.
Immunological memory (vaccination)     | MEMORY: best antibody stored per signature; a
                                       | repeat infection recalls & refines rapidly.
Self-tolerance                         | No antigen -> no redispatch (no autoimmunity).

Every candidate is evaluated with full AC Newton-Raphson (including Q-limits),
slack power is BILLED at its solved output, line limits apply to max(|Pf|, |Pt|),
and bus voltages + slack limits are hard constraints (Deb's feasibility rule).
"""
import time
import numpy as np
from loadflow_nr import run_pf, build_ybus, PowerFlowError

PAPER_COST = [(0.02, 2.0, 50), (0.0175, 1.75, 60), (0.015, 1.5, 70),
              (0.025, 3.0, 40), (0.03, 3.5, 30), (0.02, 3.0, 20)]   # Table 1


def gen_cost(pg, coeffs=PAPER_COST):
    return float(sum(a * p * p + b * p + c for p, (a, b, c) in zip(pg, coeffs)))


def make_outage_case(case, outage_branch_indices):
    """Return a copy of `case` with specified 0-based branch indices taken out of service."""
    out = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in case.items()}
    for idx in outage_branch_indices:
        out["branch"][idx, 10] = 0.0
    return out


class DispatchProblem:
    """One operating snapshot: case + load level + line limit. Counts AC load flows."""

    def __init__(self, case, line_limit=30.0, load_scale=1.0, coeffs=PAPER_COST):
        self.case, self.limit, self.load_scale, self.coeffs = case, line_limit, load_scale, coeffs
        self.Y = build_ybus(case)
        br = case["branch"]
        if br.shape[1] > 10:
            self.active_branches = np.where(br[:, 10] > 0)[0]
            self.outage_branches = tuple(int(i) for i in np.where(br[:, 10] <= 0)[0])
        else:
            self.active_branches = np.arange(len(br))
            self.outage_branches = ()
        gen, bus = case["gen"], case["bus"]
        slack_bus = int(bus[bus[:, 1] == 3, 0][0])
        self.slack = int(np.where(gen[:, 0] == slack_bus)[0][0])
        self.ctrl = np.array([k for k in range(len(gen)) if k != self.slack])
        self.pmax, self.pmin = gen[:, 8].copy(), gen[:, 9].copy()
        self.lb, self.ub = self.pmin[self.ctrl], self.pmax[self.ctrl]
        self.vmin, self.vmax = bus[:, 12], bus[:, 11]
        self.evals = 0

    def full_pg(self, x):
        pg = self.case["gen"][:, 1].copy()
        pg[self.ctrl] = x
        return pg

    def global_branch_ids(self, local_indices):
        return [int(self.active_branches[i]) for i in local_indices]

    def evaluate(self, x):
        """x = MW of the controllable (non-slack) generators."""
        self.evals += 1
        x = np.clip(np.asarray(x, float), self.lb, self.ub)
        try:
            r = run_pf(self.case, self.full_pg(x), self.load_scale, Y=self.Y)
        except PowerFlowError:
            return {"x": x, "cost": np.inf, "viol": 1e6, "feasible": False, "pf": None,
                    "flow": np.array([]), "over": np.array([]),
                    "infected": np.array([], dtype=int), "danger": np.array([], dtype=int)}
        fl = r["flows"]
        flow = np.maximum(np.abs(fl["Pf"]), np.abs(fl["Pt"]))
        over = np.maximum(0.0, flow - self.limit)
        ps = r["Pg"][self.slack]
        v_slack = max(0.0, ps - self.pmax[self.slack]) + max(0.0, self.pmin[self.slack] - ps)
        v_volt = 100.0 * (np.maximum(0, self.vmin - r["Vm"]) + np.maximum(0, r["Vm"] - self.vmax)).sum()
        viol = over.sum() + v_slack + v_volt
        return {"x": x, "cost": gen_cost(r["Pg"], self.coeffs), "viol": float(viol),
                "feasible": viol <= 1e-6, "pf": r, "flow": flow, "over": over,
                "infected": np.where(over > 1e-6)[0], "danger": np.where(flow > 0.9 * self.limit)[0]}


def rank_key(e):
    """Deb's rule: any feasible beats any infeasible; then cost / violation."""
    return (0, e["cost"]) if e["feasible"] else (1, e["viol"])


# --------------------------------------------------------------------------
# Paper baseline: PSO (Table 2 settings) with penalty weight 20 on |Pij| > 30
# --------------------------------------------------------------------------
def pso_paper(problem, seed=0, swarm=50, iters=25, w=0.5, c1=1.5, c2=2.0, lam=20.0,
              bill_slack=True):
    """bill_slack=False reproduces the paper's flaw (unbilled slack);
    bill_slack=True is the physically consistent baseline."""
    t0 = time.perf_counter()
    ev0 = problem.evals
    rng = np.random.default_rng(seed)
    lb, ub = (problem.lb, problem.ub) if bill_slack else (problem.pmin, problem.pmax)
    d = len(lb)
    best_feas = None

    def fit(x):
        nonlocal best_feas
        e = problem.evaluate(x if bill_slack else x[problem.ctrl])
        if e["feasible"] and (best_feas is None or e["cost"] < best_feas["cost"]):
            best_feas = e
        if e["pf"] is None:
            return 1e9, e
        fl = e["pf"]["flows"]
        if bill_slack:
            c = e["cost"]
            pen = e["viol"]
        else:
            c = gen_cost(x, problem.coeffs)
            pen = np.maximum(0, np.abs(fl["Pf"]) - problem.limit).sum()
        return c + lam * pen, e

    X = rng.uniform(lb, ub, (swarm, d))
    V = rng.uniform(-1, 1, (swarm, d))
    F = np.array([fit(x)[0] for x in X])
    P, Fp = X.copy(), F.copy()
    g, Fg = P[F.argmin()].copy(), F.min()
    hist = [(problem.evals - ev0, float(Fg))]
    feas_hist = [(problem.evals - ev0, float(best_feas["cost"]) if best_feas else np.inf)]
    for _ in range(iters):
        r1, r2 = rng.random((swarm, d)), rng.random((swarm, d))
        V = w * V + c1 * r1 * (P - X) + c2 * r2 * (g - X)
        X = np.clip(X + V, lb, ub)
        F = np.array([fit(x)[0] for x in X])
        m = F < Fp
        P[m], Fp[m] = X[m], F[m]
        if Fp.min() < Fg:
            Fg, g = Fp.min(), P[Fp.argmin()].copy()
        hist.append((problem.evals - ev0, float(Fg)))
        feas_hist.append((problem.evals - ev0, float(best_feas["cost"]) if best_feas else np.inf))
    final = problem.evaluate(g if bill_slack else g[problem.ctrl])
    chosen = best_feas if (bill_slack and not final["feasible"] and best_feas is not None) else final
    return {
        "best": chosen,
        "gbest_eval": final,
        "best_feasible": best_feas,
        "billed_fitness": float(Fg),
        "particle": g,
        "evals": problem.evals - ev0,
        "time_s": time.perf_counter() - t0,
        "history": hist,
        "feas_history": feas_hist,
    }


# --------------------------------------------------------------------------
# Real-Coded Genetic Algorithm baseline (Deb's rule + SBX + Gaussian mut)
# --------------------------------------------------------------------------
def ga_baseline(problem, seed=0, pop_size=30, gens=35, pc=0.9, pm=0.25, eta_c=15.0, elitism=2):
    """Real-coded GA baseline using identical AC-NR + Deb's feasibility rule."""
    t0 = time.perf_counter()
    ev0 = problem.evals
    rng = np.random.default_rng(seed)
    lb, ub = problem.lb, problem.ub
    d = len(lb)
    span = ub - lb

    pop = [problem.evaluate(rng.uniform(lb, ub)) for _ in range(pop_size)]
    pop.sort(key=rank_key)
    best = pop[0]
    feas_hist = [(problem.evals - ev0, float(best["cost"]) if best["feasible"] else np.inf)]

    def select_parent():
        i, j = rng.integers(0, len(pop), size=2)
        return pop[i] if rank_key(pop[i]) <= rank_key(pop[j]) else pop[j]

    for _ in range(gens):
        next_vecs = [e["x"].copy() for e in pop[:elitism]]
        while len(next_vecs) < pop_size:
            p1, p2 = select_parent()["x"], select_parent()["x"]
            c1, c2 = p1.copy(), p2.copy()
            if rng.random() < pc:
                for k in range(d):
                    if rng.random() < 0.5 and abs(p1[k] - p2[k]) > 1e-12:
                        u = rng.random()
                        beta_q = (2.0 * u) ** (1.0 / (eta_c + 1.0)) if u <= 0.5 else (1.0 / (2.0 * (1.0 - u))) ** (1.0 / (eta_c + 1.0))
                        c1[k] = 0.5 * ((1 + beta_q) * p1[k] + (1 - beta_q) * p2[k])
                        c2[k] = 0.5 * ((1 - beta_q) * p1[k] + (1 + beta_q) * p2[k])
            for ch in (c1, c2):
                mask = rng.random(d) < pm
                if np.any(mask):
                    ch[mask] += rng.normal(0.0, 0.10, size=mask.sum()) * span[mask]
                next_vecs.append(np.clip(ch, lb, ub))
                if len(next_vecs) >= pop_size:
                    break
        pop = [pop[k] for k in range(elitism)] + [problem.evaluate(x) for x in next_vecs[elitism:]]
        pop.sort(key=rank_key)
        if rank_key(pop[0]) < rank_key(best):
            best = pop[0]
        feas_hist.append((problem.evals - ev0, float(best["cost"]) if best["feasible"] else np.inf))

    return {
        "best": best,
        "evals": problem.evals - ev0,
        "time_s": time.perf_counter() - t0,
        "feas_history": feas_hist,
    }


# --------------------------------------------------------------------------
# Human-Immune-System Congestion Manager (HIS-CM)
# --------------------------------------------------------------------------
class ImmuneCongestionManager:
    def __init__(self, pop=12, n_select=4, beta=0.5, sigma0=0.12, rho=3.0, n_edit=2,
                 max_gen=40, stall=6, margin=0.5, seed=0):
        self.pop, self.n_select, self.beta = pop, n_select, beta
        self.sigma0, self.rho, self.n_edit = sigma0, rho, n_edit
        self.max_gen, self.stall, self.margin = max_gen, stall, margin
        self.rng = np.random.default_rng(seed)
        self.memory = []          # list of dicts: signature, load_scale, x

    # ---- innate layer -------------------------------------------------------
    @staticmethod
    def surveillance(problem, e):
        return {
            "infected": problem.global_branch_ids(e["infected"]),
            "infected_local": e["infected"].tolist(),
            "danger": problem.global_branch_ids(e["danger"]),
            "overload_MW": float(e["over"].sum()),
            "max_overload_MW": float(e["over"].max(initial=0.0)),
        }

    def cytokine_map(self, problem, x0, base_eval, step=1.0):
        """Generator shift factors S[line, gen] = d(P_from)/d(Pg), slack compensating."""
        Pf0 = base_eval["pf"]["flows"]["Pf"]
        S = np.zeros((len(Pf0), len(x0)))
        for j in range(len(x0)):
            xp = x0.copy()
            h = step if xp[j] + step <= problem.ub[j] else -step
            xp[j] += h
            e = problem.evaluate(xp)
            if e["pf"] is not None:
                S[:, j] = (e["pf"]["flows"]["Pf"] - Pf0) / h
        return S

    def innate_response(self, problem, x0, e0, S, margins=(0.5, 2.0, 4.0)):
        """Neutrophils: min-norm redispatch that drives infected lines below the limit."""
        seeds = []
        L = e0["infected"]
        if len(L) == 0:
            return seeds
        Pf = e0["pf"]["flows"]["Pf"][L]
        SL = S[L]
        for m in margins:
            target = np.sign(Pf) * (problem.limit - m - np.abs(Pf))   # required dPf (signed)
            dx = SL.T @ np.linalg.lstsq(SL @ SL.T + 1e-9 * np.eye(len(L)), target, rcond=None)[0]
            seeds.append(np.clip(x0 + dx, problem.lb, problem.ub))
        return seeds

    @staticmethod
    def economic_seed(problem, coeffs):
        """Equal-incremental-cost dispatch (ignores lines) - a 'healthy' template."""
        total = problem.case["bus"][:, 2].sum() * problem.load_scale * 1.013
        a = np.array([c[0] for c in coeffs])
        b = np.array([c[1] for c in coeffs])
        lo, hi = 0.0, 50.0
        for _ in range(60):
            lam = (lo + hi) / 2
            p = np.clip((lam - b) / (2 * a), problem.pmin, problem.pmax)
            lo, hi = (lam, hi) if p.sum() < total else (lo, lam)
        return p[problem.ctrl]

    # ---- adaptive layer -----------------------------------------------------
    def _repair(self, problem, x, parent_x, parent_eval):
        """Homeostasis: keep the (estimated) slack output inside its limits."""
        if parent_eval["pf"] is None:
            return x
        ps = parent_eval["pf"]["Pg"][problem.slack] - (x - parent_x).sum()
        lo, hi = problem.pmin[problem.slack], problem.pmax[problem.slack]
        excess = (ps - hi) if ps > hi else (ps - lo) if ps < lo else 0.0
        if excess:
            room = (problem.ub - x) if excess > 0 else (x - problem.lb)
            if room.sum() > 1e-9:
                x = x + np.sign(excess) * room * min(1.0, abs(excess) / room.sum())
        return np.clip(x, problem.lb, problem.ub)

    def _signature(self, problem, e):
        return (tuple(sorted(problem.global_branch_ids(e["infected"]))), problem.outage_branches)

    def recall(self, problem, sig):
        hits = [m for m in self.memory if m["signature"] == sig and
                abs(m["load_scale"] - problem.load_scale) <= 0.06]
        hits.sort(key=lambda m: abs(m["load_scale"] - problem.load_scale))
        return [m["x"].copy() for m in hits[:2]]

    def respond(self, problem, x0, coeffs=PAPER_COST, verbose=False,
                directive=None, S_precomputed=None, e0_precomputed=None, ev0_override=None):
        t0 = time.perf_counter()
        ev0 = problem.evals if ev0_override is None else ev0_override
        x0 = np.clip(np.asarray(x0, float), problem.lb, problem.ub)
        e0 = problem.evaluate(x0) if e0_precomputed is None else e0_precomputed
        report = {"detected": self.surveillance(problem, e0), "memory_hit": False}
        if e0["feasible"]:                       # self-tolerance: nothing to attack
            report.update(best=e0, generations=0, evals=problem.evals - ev0,
                          time_s=time.perf_counter() - t0,
                          history=[(problem.evals - ev0, float(e0["cost"]))],
                          feas_history=[(problem.evals - ev0, float(e0["cost"]))])
            return report

        sigma0 = float(directive.get("sigma0", self.sigma0)) if directive else self.sigma0
        margin = float(directive.get("margin_mw", self.margin)) if directive else self.margin
        max_gen = int(directive.get("max_gen", self.max_gen)) if directive else self.max_gen

        sig = self._signature(problem, e0)
        recalled = self.recall(problem, sig)
        secondary = bool(recalled)
        report["memory_hit"] = secondary
        if secondary:
            seeds = recalled                     # vaccinated: skip the cytokine probing
            S = S_precomputed
        else:
            S = self.cytokine_map(problem, x0, e0) if S_precomputed is None else S_precomputed
            margins = (margin, max(1.5, 2 * margin), max(3.5, 4 * margin))
            seeds = self.innate_response(problem, x0, e0, S, margins=margins) + [self.economic_seed(problem, coeffs)]
        n_rand = max(0, self.pop - len(seeds) - 1)
        seeds += list(self.rng.uniform(problem.lb, problem.ub, (n_rand, len(x0))))
        pop = [e0] + [problem.evaluate(s) for s in seeds]
        pop.sort(key=rank_key)
        best = pop[0]
        hist = [(problem.evals - ev0, float(best["cost"]) if best["feasible"] else np.inf)]
        span = problem.ub - problem.lb
        stall_lim = 3 if secondary else self.stall
        no_gain, gen = 0, 0
        for gen in range(1, max_gen + 1):
            sel = pop[:self.n_select]
            costs = np.array([rank_key(e)[1] + (1e6 if not e["feasible"] else 0) for e in sel])
            aff = 1.0 - (costs - costs.min()) / (np.ptp(costs) + 1e-12)   # 1 = best binder
            clones = []
            for i, (e, a) in enumerate(zip(sel, aff), start=1):
                nc = max(1, int(round(self.beta * self.pop / i)))
                sigma = sigma0 * np.exp(-self.rho * a) * span
                for _ in range(nc):
                    c = e["x"] + self.rng.normal(0, 1, len(x0)) * sigma
                    if not e["feasible"] and S is not None and len(e["infected"]):
                        Lc = e["infected"]
                        pf = e["pf"]["flows"]["Pf"][Lc]
                        SL = S[Lc]
                        dx_chem = SL.T @ np.linalg.lstsq(
                            SL @ SL.T + 1e-9 * np.eye(len(Lc)),
                            -np.sign(pf) * (e["over"][Lc] + margin), rcond=None
                        )[0]
                        c = c + dx_chem * self.rng.uniform(0.6, 1.2)
                    clones.append(self._repair(problem, np.clip(c, problem.lb, problem.ub), e["x"], e))
            pop += [problem.evaluate(c) for c in clones]
            pop.sort(key=rank_key)
            pop = pop[:self.pop - self.n_edit] + \
                [problem.evaluate(x) for x in self.rng.uniform(problem.lb, problem.ub, (self.n_edit, len(x0)))]
            pop.sort(key=rank_key)
            improved = rank_key(pop[0]) < rank_key(best) and \
                (not best["feasible"] or best["cost"] - pop[0]["cost"] > 1e-2)
            if rank_key(pop[0]) < rank_key(best):
                best = pop[0]
            no_gain = 0 if improved else no_gain + 1
            hist.append((problem.evals - ev0, float(best["cost"]) if best["feasible"] else np.inf))
            if verbose:
                print(f"  gen {gen:2d}: best {'%.2f $' % best['cost'] if best['feasible'] else 'viol %.2f' % best['viol']}"
                      f" evals {problem.evals - ev0}")
            if best["feasible"] and no_gain >= stall_lim:
                break
        if best["feasible"]:
            self.memory = [m for m in self.memory if not (m["signature"] == sig and
                           abs(m["load_scale"] - problem.load_scale) < 1e-9)]
            self.memory.append({"signature": sig, "load_scale": problem.load_scale, "x": best["x"].copy()})
        report.update(best=best, generations=gen, evals=problem.evals - ev0,
                      time_s=time.perf_counter() - t0, history=hist, feas_history=hist)
        return report


def reference_optimum(problem, starts, seed=0):
    """Gradient-based (SLSQP) multi-start AC-OPF, used only as a yardstick."""
    from scipy.optimize import minimize
    cache = {}
    n_br = len(problem.active_branches)
    n_bus = len(problem.vmin)

    def ev(x):
        k = tuple(np.round(x, 9))
        if k not in cache:
            cache[k] = problem.evaluate(x)
        return cache[k]

    def cons(x):
        e = ev(x)
        if e["pf"] is None:
            return -np.ones(n_br + 2 + 2 * n_bus)
        ps = e["pf"]["Pg"][problem.slack]
        vm = e["pf"]["Vm"]
        return np.r_[problem.limit - e["flow"], problem.pmax[problem.slack] - ps,
                     ps - problem.pmin[problem.slack], vm - problem.vmin, problem.vmax - vm]

    best = None
    for s in starts:
        r = minimize(lambda x: ev(x)["cost"], s, method="SLSQP",
                     bounds=list(zip(problem.lb, problem.ub)),
                     constraints={"type": "ineq", "fun": cons},
                     options={"maxiter": 200, "ftol": 1e-9})
        e = problem.evaluate(r.x)
        if e["feasible"] and (best is None or e["cost"] < best["cost"]):
            best = e
    return best
