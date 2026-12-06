"""
Healing Study: damage-based vs uniform safety margins on the paper's IEEE 30-bus case
====================================================================================
For each margin budget, compares:
  - Damage-based healing (per-line margin from tissue_damage.TissueDamageAssessor)
  - Uniform margin on every line (ablation)
Metrics: cost ($/hr), minimum line headroom (MW), and resilience = overload when load
later grows by +5% / +10% with the dispatch held fixed.
Paper PSO (as published) dispatch is included as reference.

Outputs: results/healing_study.md, results/healing_study.png
"""
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from loadflow_nr import load_case30
from congestion import DispatchProblem, pso_paper, PAPER_COST
from queen_manager import ThymusGate
from tissue_damage import heal

LIMIT = 30.0
BUDGETS = (0.0, 0.05, 0.10, 0.15, 0.20)
GROWTHS = (0.05, 0.10)


def resilience(case, pg_full, growth):
    g = ThymusGate(case, line_limit=LIMIT, coeffs=PAPER_COST, load_scale=1.0 + growth)
    v = g.verify(pg_full[g.ctrl_pos])
    return v.total_over, v.max_flow_ratio


def main():
    c30 = load_case30()
    rows = []
    for mm in BUDGETS:
        for uni in (False, True):
            if mm == 0.0 and uni:
                continue
            _, h, t, v = heal(c30, LIMIT, coeffs=PAPER_COST, max_margin=mm, uniform=uni)
            r = {"method": "No margin (pure cure)" if mm == 0 else ("Uniform" if uni else "Damage-based"),
                 "budget": mm, "applied_max": float(t.margin.max()), "applied_mean": float(t.margin.mean()),
                 "cost": v.cost, "feasible": v.feasible, "min_headroom": LIMIT - float(v.flow_vec.max()),
                 "evals": h.nr_evals}
            for g in GROWTHS:
                o, mr = resilience(c30, v.pg_full, g)
                r[f"over_{g}"], r[f"max_{g}"] = o, mr
            rows.append(r)

    # Paper PSO as published (seed 0), checked with true physics
    pb = DispatchProblem(c30, line_limit=LIMIT)
    rb = pso_paper(pb, seed=0, swarm=50, iters=25, lam=20.0, bill_slack=False)
    gp = ThymusGate(c30, line_limit=LIMIT, coeffs=PAPER_COST)
    vp = gp.verify(rb["particle"][1:])
    paper = {"method": "Paper PSO (as published)", "budget": np.nan, "applied_max": np.nan,
             "applied_mean": np.nan, "cost": vp.cost, "feasible": vp.feasible,
             "min_headroom": LIMIT - float(vp.flow_vec.max()), "evals": rb["evals"]}
    for g in GROWTHS:
        o, mr = resilience(c30, vp.pg_full, g)
        paper[f"over_{g}"], paper[f"max_{g}"] = o, mr

    base_cost = rows[0]["cost"]
    L = [
        "# Healing Study — damage-based vs uniform safety margin (paper IEEE 30-bus case)",
        "",
        "Resilience = overload when load later grows with the dispatch held fixed (no re-dispatch).",
        "",
        "| Method | Margin budget | Max / mean margin applied | Cost ($/hr) | Extra cost | Feasible | Min headroom (MW) "
        "| Over @ +5% load (MW) | Max loading @ +5% | Over @ +10% load (MW) | Max loading @ +10% | AC flows |",
        "|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows + [paper]:
        bud = "-" if np.isnan(r["budget"]) else f"{r['budget']*100:.0f}%"
        app = "-" if np.isnan(r["applied_max"]) else f"{r['applied_max']*100:.1f}% / {r['applied_mean']*100:.1f}%"
        L.append(f"| {r['method']} | {bud} | {app} | {r['cost']:.2f} | {r['cost']-base_cost:+.2f} | {r['feasible']} | "
                 f"{r['min_headroom']:.2f} | {r['over_0.05']:.2f} | {r['max_0.05']*100:.1f}% | "
                 f"{r['over_0.1']:.2f} | {r['max_0.1']*100:.1f}% | {r['evals']} |")
    md = "\n".join(L)
    with open(os.path.join(DIR, "results", "healing_study.md"), "w", encoding="utf-8") as f:
        f.write(md + "\n\n![healing](healing_study.png)\n")
    print(md)

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4), dpi=150)
    for name, col in (("Damage-based", "#0f766e"), ("Uniform", "#6b7280")):
        sel = [rows[0]] + [r for r in rows if r["method"] == name]
        ax[0].plot([r["cost"] - base_cost for r in sel], [r["over_0.05"] for r in sel], "o-", c=col, label=name)
        ax[1].plot([r["cost"] - base_cost for r in sel], [r["over_0.1"] for r in sel], "o-", c=col, label=name)
    for a, g in zip(ax, GROWTHS):
        a.scatter([paper["cost"] - base_cost], [paper[f"over_{g}"]], c="#dc2626", marker="X", s=80,
                  label="Paper PSO (as published)")
        a.set_xlabel("Extra cost over pure cure ($/hr)")
        a.set_ylabel(f"Overload after +{int(g*100)}% load (MW)")
        a.set_title(f"Resilience to +{int(g*100)}% load growth", fontweight="bold")
        a.grid(alpha=0.3); a.legend(fontsize=8)
    plt.tight_layout()
    fig.savefig(os.path.join(DIR, "results", "healing_study.png"))


if __name__ == "__main__":
    main()
