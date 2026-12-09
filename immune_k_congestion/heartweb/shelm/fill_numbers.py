"""Write paper2/numbers.tex from result files (severity head, 118-bus closed loop). Missing results print 'pending'.
    python -m heartweb.shelm.fill_numbers
"""
from __future__ import annotations

import csv
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
OUT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "paper2", "numbers.tex"))
P = r"\textit{pending}"


def main():
    L = []
    for c, k in (("case30", "A"), ("case57", "B"), ("case118", "C")):
        p = os.path.join(RES, f"severity_{c}.csv")
        r = next(csv.DictReader(open(p))) if os.path.exists(p) else None
        f = (lambda key, fmt="{:.3f}": fmt.format(float(r[key]))) if r else (lambda *a, **b: P)
        L += [rf"\newcommand{{\sevN{k}}}{{{f('n', '{:.0f}')}}}",
              rf"\newcommand{{\sevMarg{k}}}{{{f('margin', '{:.1%}').replace('%', chr(92) + '%')}}}",
              rf"\newcommand{{\sevAd{k}}}{{{f('margin_adequate')}}}",
              rf"\newcommand{{\sevMin{k}}}{{{f('margin_adequate_min_seed')}}}",
              rf"\newcommand{{\sevFirst{k}}}{{{f('first_signal_margin_adequate')}}}",
              rf"\newcommand{{\sevRuAd{k}}}{{{f('rule_adequate')}}}",
              rf"\newcommand{{\sevExM{k}}}{{{f('margin_exact')}}}",
              rf"\newcommand{{\sevExT{k}}}{{{f('argmax_exact')}}}",
              rf"\newcommand{{\sevCell{k}}}{{{(f('cells_margin', '{:.1f}') + ' / ' + f('cells_needed', '{:.1f}') + ' / ' + f('cells_always_max', '{:.0f}')) if r else P}}}"]
    p = os.path.join(RES, "closed_loop_run2_case118.csv")
    if os.path.exists(p):
        R = list(csv.DictReader(open(p)))
        m = lambda pol, key: np.mean([float(x[key]) for x in R if x["policy"] == pol])
        from scipy.stats import wilcoxon
        a = np.array([float(x["overload_MWh"]) for x in R if x["policy"] == "SHELM-triggered"])
        b = np.array([float(x["overload_MWh"]) for x in R if x["policy"] == "Reactive Immune-KS"])
        pv = wilcoxon(a, b).pvalue if np.any(a != b) else 1.0
        txt = (rf"On the 118-bus system (Run 2, seeds 410--419), overload energy was {m('ED only', 'overload_MWh'):.1f}~MWh under ED, "
               rf"{m('Reactive Immune-KS', 'overload_MWh'):.1f} under reactive Immune-KS, {m('SHELM-triggered', 'overload_MWh'):.1f} HLM-triggered "
               rf"({(a < b).sum()}/{(a > b).sum()} seeds, $p={pv:.2g}$) and {m('SHELM + dimmer + memory (full)', 'overload_MWh'):.1f} for the full lymph node, "
               rf"with {m('SHELM + dimmer + memory (full)', 'presentations_per_day'):.1f} solver presentations per day against "
               rf"{m('Always preventive', 'presentations_per_day'):.1f} for always-preventive; the oracle reached {m('Oracle (actual next load)', 'overload_MWh'):.1f}~MWh.")
    else:
        txt = r"The 118-bus closed loop (Run 2) is \textit{pending}."
    L.append(rf"\newcommand{{\clCXVIII}}{{{txt}}}")
    L += gen118()
    open(OUT, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


def gen118():
    """Macros for the 118-bus column of the three-generation table (Run 3 + PSO); 'pending' until both exist."""
    from scipy.stats import wilcoxon
    p3, pg = os.path.join(RES, "closed_loop_run3_case118.csv"), os.path.join(RES, "generations_case118.csv")
    names = {"EDC": "ED only", "PSOC": "PSO reactive (1% margin)", "IKSC": "Reactive Immune-KS (1% margin)",
             "TRC": "SHELM-triggered (15 min)", "EDispC": "SHELM early dispatch", "FullC": "SHELM early dispatch + memory",
             "ORC": "Oracle (actual next hour)"}
    R = []
    for p in (p3, pg):
        if os.path.exists(p):
            R += list(csv.DictReader(open(p)))
    col = lambda pol: np.array([float(x["overload_MWh"]) for x in sorted(R, key=lambda x: int(x["seed"])) if x["policy"] == pol])
    L = []
    for k, pol in names.items():
        v = col(pol)
        L.append(rf"\newcommand{{\gen{k}}}{{{f'{v.mean():.1f}' if len(v) else '--'}}}")

    def cmp(a, b):
        x, y = col(a), col(b)
        if not len(x) or len(x) != len(y):
            return "--"
        p = wilcoxon(x, y).pvalue if np.any(x != y) else 1.0
        return f"{(x < y).sum()}/{(x > y).sum()}, {p:.2g}"
    L += [rf"\newcommand{{\genPvIC}}{{{cmp(names['FullC'], names['IKSC'])}}}",
          rf"\newcommand{{\genPvPC}}{{{cmp(names['FullC'], names['PSOC'])}}}",
          rf"\newcommand{{\genEvTC}}{{{cmp(names['EDispC'], names['TRC'])}}}"]
    if len(col(names["FullC"])) and len(col(names["PSOC"])):
        x, y, z = col(names["FullC"]), col(names["IKSC"]), col(names["PSOC"])
        txt = (rf"On the 118-bus system paper~2 has {x.mean():.1f}~MWh of overload per week against {y.mean():.1f} for paper~1 "
               rf"and {z.mean():.1f} for the base paper.")
    else:
        txt = r"The 118-bus column is \textit{pending} (`--')."
    L.append(rf"\newcommand{{\genCXVIII}}{{{txt}}}")
    return L


if __name__ == "__main__":
    main()
