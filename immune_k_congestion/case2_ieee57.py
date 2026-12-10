"""
Case 2: IEEE 57-bus multi-line congestion — Immune-KS vs the paper's PSO (Varghese et al. 2025)
==============================================================================================
The base paper studies one case (IEEE 30-bus, one congested line). This adds a larger, harder case
with the paper's own methodology applied unchanged:
  - PyPower case57() with its own quadratic gencost, NR load flow, slack billed
  - Uniform 140 MW line limit (paper style)  -> two lines congested at base dispatch:
      line 8-9 at 127%, line 1-15 at 106%
  - Paper PSO, Table-2 settings (swarm 50, 25 iters, w=0.5, c1=1.5, c2=2, lambda=20), both the
    "as published" (unbilled slack, sending-end only) and "corrected physics" variants
  - Voltage band 0.93-1.07 pu for ALL methods: the standard case57 solution already has bus 31 at
    0.936 pu (< 0.94) and active-power re-dispatch pushes bus 46 just above 1.06 pu; neither is a
    congestion effect, so the band is widened equally for every method.

Usage:  python case2_ieee57.py [n_seeds]          (default 10; PSO runs are parallel across seeds)
Outputs: results/case2_ieee57.{md,csv,png}
"""
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor

# One BLAS thread per process: N parallel workers x 16 BLAS threads each thrash the CPU.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from loadflow_nr import load_case57
from congestion import DispatchProblem, pso_paper
from queen_manager import ThymusGate
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver

LIMIT = 140.0
LOAD_SCALES = (0.95, 1.00, 1.05)
N_SEEDS_LOAD = 3


def case2():
    c = load_case57()
    c["bus"][:, 12] = 0.93
    c["bus"][:, 11] = 1.07
    return c


def gate(c, ls=1.0):
    return ThymusGate(c, line_limit=LIMIT, limit_mode="MW", coeffs=c["coeffs"], load_scale=ls)


def run_ik(args):
    ls, sd = args
    c = case2()
    r = ImmuneKSolver(LymphNodeServer(db_path=":memory:"), use_learning=False).solve(
        c, f"c57_{ls}", LIMIT, "MW", coeffs=c["coeffs"], load_scale=ls, seed=sd)
    return {"ls": ls, "seed": sd, "feasible": bool(r.feasible), "cost": float(r.cost),
            "evals": int(r.nr_evals), "ms": float(r.time_ms), "shed": float(r.shed_mw),
            "pg": r.pg_full.tolist()}


def run_pso(args):
    ls, sd, bill = args
    c = case2()
    p = DispatchProblem(c, line_limit=LIMIT, load_scale=ls, coeffs=c["coeffs"])
    r = pso_paper(p, seed=sd, swarm=50, iters=25, lam=20.0, bill_slack=bill)
    if bill:
        b = r["best"]
        return {"ls": ls, "seed": sd, "bill": True, "feasible": bool(b["feasible"]), "cost": float(b["cost"]),
                "evals": int(r["evals"]), "ms": r["time_s"] * 1e3}
    v = gate(c, ls).verify(np.asarray(r["particle"])[p.ctrl])
    return {"ls": ls, "seed": sd, "bill": False, "claimed": float(r["billed_fitness"]),
            "feasible": bool(v.feasible), "cost": float(v.cost), "max_load": float(v.max_flow_ratio),
            "evals": int(r["evals"]), "ms": r["time_s"] * 1e3}


def ms(xs):
    xs = np.asarray(xs, float)
    return float(xs.mean()), float(xs.std())


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    out = os.path.join(DIR, "results")
    c = case2()
    g0 = gate(c)
    v0 = g0.verify(c["gen"][g0.ctrl_pos, 1])
    act = np.where(c["branch"][:, 10] > 0)[0]
    names = [f"{int(c['branch'][i, 0])}-{int(c['branch'][i, 1])}" for i in act]
    over0 = [(names[i], v0.flow_vec[i] / LIMIT) for i in np.argsort(-v0.flow_vec) if v0.flow_vec[i] > LIMIT]

    ik = [run_ik((1.0, s)) for s in range(n)]           # serial: timing must be uncontended
    print(f"Immune-KS static done: {sum(r['feasible'] for r in ik)}/{n} feasible", flush=True)
    jobs = [(1.0, s, True) for s in range(n)] + [(1.0, s, False) for s in range(n)]
    jobs += [(ls, s, True) for ls in LOAD_SCALES if ls != 1.0 for s in range(N_SEEDS_LOAD)]
    with ProcessPoolExecutor(max_workers=min(14, os.cpu_count() or 4)) as ex:
        pso = []
        for k, r in enumerate(ex.map(run_pso, jobs), 1):
            pso.append(r)
            print(f"PSO run {k}/{len(jobs)} done", flush=True)
    ik_load = [run_ik((ls, s)) for ls in LOAD_SCALES if ls != 1.0 for s in range(N_SEEDS_LOAD)]
    cor = [r for r in pso if r["bill"] and r["ls"] == 1.0]
    bug = [r for r in pso if not r["bill"]]

    rows = []

    def add(method, runs, key="cost", note=""):
        m, s = ms([r[key] for r in runs])
        rows.append({"method": method,
                     "feasible": f"{sum(r['feasible'] for r in runs)}/{len(runs)}" if key == "cost" else "n/a",
                     "mean_cost": round(m, 2), "std_cost": round(s, 2),
                     "mean_evals": round(float(np.mean([r['evals'] for r in runs])), 1),
                     "mean_time_ms": round(float(np.mean([r['ms'] for r in runs])), 1), "note": note})

    add("Paper PSO - as published (claimed objective)", bug, "claimed", "unbilled slack, sending-end only")
    add("Paper PSO - as published (true AC check)", bug, "cost",
        f"max loading {np.mean([r['max_load'] for r in bug]) * 100:.0f}% (mean)")
    add("Paper PSO - corrected physics", cor, "cost", "Table-2 settings")
    add("Immune-KS (ours)", ik, "cost", f"load shed {max(r['shed'] for r in ik):.2f} MW max")

    with open(os.path.join(out, "case2_ieee57.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    gi = gate(c)
    vik = gi.verify(np.asarray(ik[0]["pg"])[gi.ctrl_pos])
    fig, ax = plt.subplots(1, 2, figsize=(14, 4.6), dpi=150)
    idx = np.arange(len(v0.flow_vec))
    ax[0].bar(idx - 0.2, v0.flow_vec, 0.4, color="#9ca3af", label="Before re-dispatch")
    ax[0].bar(idx + 0.2, vik.flow_vec, 0.4, color="#0f766e", label="After Immune-KS")
    ax[0].axhline(LIMIT, color="#dc2626", ls="--", lw=1.2, label=f"{LIMIT:.0f} MW limit")
    ax[0].set_title("(a) IEEE 57-bus line flows max(|Pf|,|Pt|)", fontweight="bold")
    ax[0].set_xlabel("Line index"); ax[0].set_ylabel("MW"); ax[0].legend(fontsize=8)
    lab = ["Paper PSO\n(true check)", "Paper PSO\n(corrected)", "Immune-KS"]
    tms = [rows[1]["mean_time_ms"], rows[2]["mean_time_ms"], rows[3]["mean_time_ms"]]
    t_label = "Time per solve (ms, log)"
    # Latencies in the manuscript come only from the clean serial benchmark; the published PSO uses the
    # same algorithm as corrected PSO and is not re-timed (Table VIII), so it shares that time here.
    ct_path = os.path.join(out, "clean_timing.csv")
    if os.path.exists(ct_path):
        with open(ct_path, newline="", encoding="utf-8") as fh:
            ct = {(r["suite"], r["method"]): float(r["median_ms"]) for r in csv.DictReader(fh)}
        key = "57-bus 1.00x (static)"
        if (key, "Corrected PSO (serial)") in ct and (key, "Immune-KS") in ct:
            t_pso = ct[(key, "Corrected PSO (serial)")]
            tms = [t_pso, t_pso, ct[(key, "Immune-KS")]]
            t_label = "Median time per solve (ms, log, clean serial)"
    b = ax[1].bar(lab, tms, color=["#dc2626", "#6b7280", "#0f766e"])
    for bb, r in zip(b, rows[1:]):
        ax[1].text(bb.get_x() + bb.get_width() / 2, bb.get_height() * 1.15,
                   f"${r['mean_cost']:,.0f}\nfeas {r['feasible']}\n{r['mean_evals']:.0f} AC flows",
                   ha="center", fontsize=7.5)
    ax[1].set_yscale("log"); ax[1].set_ylim(bottom=10, top=max(tms) * 30)
    ax[1].set_ylabel(t_label)
    ax[1].set_title(f"(b) Cost / feasibility / effort, {n} seeds", fontweight="bold")
    plt.tight_layout()
    fig.savefig(os.path.join(out, "case2_ieee57.png"))

    L = ["# Case 2 — IEEE 57-bus multi-line congestion: Immune-KS vs paper PSO", "",
         f"PyPower `case57` with its own costs, uniform {LIMIT:.0f} MW limit, NR load flow, slack billed, "
         "voltage band 0.93-1.07 pu for all methods (standard case57 already sits at 0.936 pu on bus 31). "
         "Paper PSO uses Table-2 settings (swarm 50, 25 iters, w=0.5, c1=1.5, c2=2, lambda=20).", "",
         f"Before re-dispatch: cost ${v0.cost:,.2f}/hr, congested lines: "
         + ", ".join(f"{a} ({r * 100:.0f}%)" for a, r in over0), "",
         f"## Static case ({n} seeds)", "",
         "| Method | Feasible | Mean cost ($/hr) | Std | AC load flows | Time (ms) | Note |",
         "|---|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        L.append(f"| {r['method']} | {r['feasible']} | {r['mean_cost']:,.2f} | {r['std_cost']:.2f} | "
                 f"{r['mean_evals']:.0f} | {r['mean_time_ms']:,.1f} | {r['note']} |")
    L += ["", f"## Varying load ({N_SEEDS_LOAD} seeds per level; 1.00x uses the static runs)", "",
          "| Load | Immune-KS feasible | Immune-KS cost | Immune-KS AC flows | Immune-KS ms | PSO feasible | PSO cost | PSO AC flows | PSO ms |",
          "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for ls in LOAD_SCALES:
        a = [r for r in (ik if ls == 1.0 else ik_load) if r["ls"] == ls]
        p = [r for r in (cor if ls == 1.0 else pso) if r["ls"] == ls and r["bill"]]
        fa = [r["cost"] for r in a if r["feasible"]]
        fp = [r["cost"] for r in p if r["feasible"]]
        L.append(f"| {ls:.2f}x | {sum(r['feasible'] for r in a)}/{len(a)} | "
                 f"{np.mean(fa) if fa else float('nan'):,.2f} | {np.mean([r['evals'] for r in a]):.0f} | "
                 f"{np.mean([r['ms'] for r in a]):,.0f} | {sum(r['feasible'] for r in p)}/{len(p)} | "
                 f"{np.mean(fp) if fp else float('nan'):,.2f} | {np.mean([r['evals'] for r in p]):.0f} | "
                 f"{np.mean([r['ms'] for r in p]):,.0f} |")
    L += ["", "PSO seeds ran in parallel processes (wall-clock per run may be inflated by contention); "
          "Immune-KS ran serially.", "", "![case2](case2_ieee57.png)", ""]
    md = "\n".join(L)
    with open(os.path.join(out, "case2_ieee57.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md.encode("ascii", "replace").decode("ascii"))


if __name__ == "__main__":
    main()
