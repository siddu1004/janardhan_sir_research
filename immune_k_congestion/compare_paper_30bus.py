"""
Paper vs. our code - IEEE 30-bus, identical input
=================================================
Paper : T. Varghese et al., "Congestion management in power grids using multi-agent
        systems and particle swarm optimization", Franklin Open 12 (2025) 100303.
Input : PyPower case30() (paper Sec. 4a, Table 2), 30 MW uniform line limit,
        Table 1 cost coefficients.
Output: console table + results/paper_vs_ours.md + results/line_flows_30bus.csv
        + results/fig3_before_ours.png
"""
import os
import numpy as np
from loadflow_nr import run_pf, load_case30
from ac_loadflow_v2 import summarize, print_report, TOL

COST = [(0.02, 2.0, 50), (0.0175, 1.75, 60), (0.015, 1.5, 70),
        (0.025, 3.0, 40), (0.03, 3.5, 30), (0.02, 3.0, 20)]
LIMIT = 30.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def cost(pg):
    return sum(a * p * p + b * p + c for p, (a, b, c) in zip(pg, COST))


def main():
    os.makedirs(OUT, exist_ok=True)
    case = load_case30()
    r = run_pf(case, enforce_q_limits=True, tol=TOL)
    r_free = run_pf(case, enforce_q_limits=False, tol=TOL)
    s = print_report(case, r, "IEEE 30-BUS (PyPower case30) - improved NR v2")
    fl = r["flows"]
    Pf = fl["Pf"]
    congested = [k for k in range(len(Pf)) if abs(Pf[k]) > LIMIT]
    k15 = 15

    rows = [  # (quantity, paper value, ours, verdict-format)
        ("Buses / Generators / Branches", "30 / 6 / 41", f"{s['n_bus']} / {s['n_gen']} / {s['n_branch']}"),
        ("Loads / Shunts / Transformers (Table 3)", "20 / 2 / 0", f"{s['n_load']} / {s['n_shunt']} / {s['n_xfmr']}"),
        ("Inter-ties / Areas", "7 / 3", f"{s['n_ties']} / {s['n_areas']}"),
        ("Total gen capacity P (MW)", "335.0", f"{s['cap_P']:.1f}"),
        ("Total gen capacity Q (MVAr)", "-95.0 to 405.9", f"{s['cap_Qmin']:.1f} to {s['cap_Qmax']:.1f}"),
        ("Generation actual P (MW)", "191.6", f"{s['gen_P']:.3f}"),
        ("Generation actual Q (MVAr)", "100.4", f"{s['gen_Q']:.3f}"),
        ("Load P (MW)", "189.2", f"{s['load_P']:.3f}"),
        ("Load Q (MVAr)", "107.2", f"{s['load_Q']:.3f}"),
        ("Shunt injection P / Q", "-0.0 / 0.2", f"{s['shunt_P']:.3f} / {s['shunt_Q']:.3f}"),
        ("Losses I^2Z  P (MW)", "2.44", f"{s['loss_P']:.4f}"),
        ("Losses I^2Z  Q (MVAr)", "8.99", f"{s['loss_Q']:.4f}"),
        ("Branch charging (MVAr)", "15.6", f"{s['charging_Q']:.3f}"),
        ("Total inter-tie flow P / Q", "33.2 / 27.1", f"{s['tie_P']:.2f} / {s['tie_Q']:.2f}"),
        ("Min |V|", "0.961 pu @ bus 8", f"{s['vmin'][0]:.4f} pu @ bus {s['vmin'][1]}"),
        ("Max |V|", "1.000 pu @ bus 1", f"{s['vmax'][0]:.4f} pu @ bus {s['vmax'][1]}"),
        ("Min angle", "-3.96 deg @ bus 19", f"{s['amin'][0]:.3f} deg @ bus {s['amin'][1]}"),
        ("Max angle", "1.48 deg @ bus 13", f"{s['amax'][0]:.3f} deg @ bus {s['amax'][1]}"),
        ("Max P loss", "0.29 MW @ line 2-6", f"{s['max_ploss'][0]:.4f} MW @ line {s['max_ploss'][1]}-{s['max_ploss'][2]}"),
        ("Max Q loss", "2.10 MVAr @ line 12-13", f"{s['max_qloss'][0]:.4f} MVAr @ line {s['max_qloss'][1]}-{s['max_qloss'][2]}"),
        ("Congested lines (>30 MW) (Table 4)", "[15]", f"{congested}"),
        ("Line 15 flow (Table 4)", "37.00 MW", f"{abs(Pf[k15]):.4f} MW (bus {fl['from'][k15]}-{fl['to'][k15]})"),
        ("Line 15 ATC before (Fig. 3b)", "about -7 MW", f"{LIMIT - abs(Pf[k15]):.4f} MW"),
        ("NR iterations", "5-10 (tol about 1e-6)", f"{r['iterations']} (tol 1e-10)"),
        ("Gen cost before re-dispatch (Table 4)", "854.76 $",
         f"{cost(case['gen'][:, 1]):.2f} $ with case-file slack 23.54 MW; "
         f"{cost(r['Pg']):.2f} $ with solved slack {r['Pg'][0]:.3f} MW"),
    ]

    # Fig. 3a approximate values read off the paper plot (line index : MW)
    fig3_read = {0: 11, 1: 15, 2: 16, 3: 12.5, 4: 14, 5: 20, 6: 22.5, 7: 14, 8: 9.5, 9: 25,
                 10: 6, 15: 37, 28: 20}

    hdr = "| Quantity | Paper | Our code (v2) |\n|---|---|---|\n"
    md = ["# IEEE 30-bus: paper vs. our Newton-Raphson (same input)\n",
          "Input: PyPower `case30()`, 100 MVA base, 30 MW line limit, Table 1 costs. "
          f"Q-limits enforced (none violated); with Q free the max |dV| is "
          f"{np.abs(r['Vm'] - r_free['Vm']).max():.1e} pu.\n", hdr]
    print("\n" + "=" * 78 + "\nPAPER vs OUR CODE (same input)\n" + "=" * 78)
    for q, p, o in rows:
        print(f"{q:<40} | {p:<24} | {o}")
        md.append(f"| {q} | {p} | {o} |\n")

    md.append("\n## Fig. 3a line flows (paper values read off the plot, +/-1 MW) vs ours\n\n"
              "| Line idx | From-To | Paper (approx.) | Ours P_ft MW | ATC ours |\n|---|---|---|---|---|\n")
    print("\nFig. 3a line flows - paper (read from plot) vs ours")
    for k, v in fig3_read.items():
        print(f"  line {k:2d} ({fl['from'][k]:2d}-{fl['to'][k]:2d}): paper ~{v:5.1f}   ours {abs(Pf[k]):7.3f}")
        md.append(f"| {k} | {fl['from'][k]}-{fl['to'][k]} | ~{v} | {abs(Pf[k]):.3f} | {LIMIT - abs(Pf[k]):.3f} |\n")

    with open(os.path.join(OUT, "paper_vs_ours.md"), "w", encoding="utf-8") as fh:
        fh.writelines(md)
    with open(os.path.join(OUT, "line_flows_30bus.csv"), "w", encoding="utf-8") as fh:
        fh.write("idx,from,to,P_ft_MW,Q_ft_MVAr,P_tf_MW,Q_tf_MVAr,S_max_MVA,P_loss_MW,Q_loss_MVAr,ATC_MW\n")
        for k in range(len(Pf)):
            sl = s["series_loss"][k]
            fh.write(f"{k},{fl['from'][k]},{fl['to'][k]},{Pf[k]:.6f},{fl['Qf'][k]:.6f},{fl['Pt'][k]:.6f},"
                     f"{fl['Qt'][k]:.6f},{max(fl['Sf'][k], fl['St'][k]):.6f},{sl.real:.6f},{sl.imag:.6f},"
                     f"{LIMIT - abs(Pf[k]):.6f}\n")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.2))
    ax[0].plot(np.abs(Pf), "b-", label="Power flow (our NR)")
    ax[0].plot(list(fig3_read), list(fig3_read.values()), "ko", mfc="none", label="Paper Fig. 3a (read)")
    ax[0].axhline(LIMIT, color="r", ls="--", label="Line limit 30 MW")
    ax[0].set(title="Power flow vs line limits before re-dispatch", xlabel="Line index", ylabel="MW")
    ax[0].legend()
    ax[1].bar(range(len(Pf)), LIMIT - np.abs(Pf), color=["r" if abs(p) > LIMIT else "b" for p in Pf])
    ax[1].set(title="ATC before re-dispatch (our NR)", xlabel="Line index", ylabel="ATC (MW)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig3_before_ours.png"), dpi=150)
    print(f"\nSaved: {OUT}\\paper_vs_ours.md, line_flows_30bus.csv, fig3_before_ours.png")


if __name__ == "__main__":
    main()
