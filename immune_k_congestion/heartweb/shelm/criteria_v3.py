"""Score the pre-declared v3 criteria (PROTOCOL_SHELM_V3.md) from the result CSVs. Writes results/shelm_v3_criteria.md."""
from __future__ import annotations

import csv
import os

import numpy as np
from scipy.stats import wilcoxon

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
MAIN = "SHELM v3 (MIL + per-line, 10 calibration seeds)"


def rd(path):
    with open(path) as fh:
        return list(csv.DictReader(fh))


def w(a, b):
    d = a - b
    return wilcoxon(a, b).pvalue if np.any(np.abs(d) > 1e-12) else 1.0


def holm(ps):
    k = sorted(ps, key=ps.get); out, mx = {}, 0.0
    for i, m in enumerate(k):
        mx = max(mx, min(1.0, (len(k) - i) * ps[m])); out[m] = mx
    return out


def closed(L, c, run, q):
    if not os.path.exists(q):
        return
    c = f"{c} {run}"
    C = rd(q)
    cc = lambda pol, k: np.array([float(r[k]) for r in C if r["policy"] == pol])
    st, re = cc("SHELM-triggered", "overload_MWh"), cc("Reactive Immune-KS", "overload_MWh")
    pv = w(st, re)
    L.append(f"| {c} | C1 SHELM-triggered < Reactive (overload MWh) | {st.mean():.2f} vs {re.mean():.2f}; "
             f"{(st < re - 1e-9).sum()}/{(st > re + 1e-9).sum()} seeds; p {pv:.2g} | {'Yes' if st.mean() < re.mean() and pv < 0.05 else 'No'} |")
    mp, sp = cc("SHELM + dendritic memory", "presentations_per_day"), cc("SHELM-triggered", "presentations_per_day")
    mo = cc("SHELM + dendritic memory", "overload_MWh")
    pv = w(mp, sp); ok = mp.mean() < sp.mean() and pv < 0.05 and mo.mean() <= 1.02 * st.mean()
    L.append(f"| {c} | C2 memory: fewer presentations, overload ≤ +2% | {mp.mean():.1f} vs {sp.mean():.1f}/day (p {pv:.2g}); "
             f"overload {mo.mean():.2f} vs {st.mean():.2f} MWh | {'Yes' if ok else 'No'} |")
    dc, sc_ = cc("SHELM + intensity dimmer", "extra_cost"), cc("SHELM-triggered", "extra_cost")
    do = cc("SHELM + intensity dimmer", "overload_MWh")
    pv = w(dc, sc_); ok = dc.mean() < sc_.mean() and pv < 0.05 and do.mean() <= 1.02 * st.mean()
    L.append(f"| {c} | C3 dimmer: lower extra cost, overload ≤ +2% | ${dc.mean():.1f} vs ${sc_.mean():.1f} (p {pv:.2g}); "
             f"overload {do.mean():.2f} vs {st.mean():.2f} MWh | {'Yes' if ok else 'No'} |")
    fp, ap = cc("SHELM + dimmer + memory (full)", "presentations_per_day"), cc("Always preventive", "presentations_per_day")
    fo, ao = cc("SHELM + dimmer + memory (full)", "overload_MWh"), cc("Always preventive", "overload_MWh")
    pv = w(fp, ap)
    L.append(f"| {c} | C4 full vs Always preventive: fewer presentations | {fp.mean():.1f} vs {ap.mean():.1f}/day (p {pv:.2g}); "
             f"overload {fo.mean():.2f} vs {ao.mean():.2f} MWh (p {w(fo, ao):.2g}) | {'Yes' if fp.mean() < ap.mean() and pv < 0.05 else 'No'} |")
    if run == "Run 2":
        r3 = cc("Reactive Immune-KS (3% margin)", "overload_MWh")
        pv = w(st, r3)
        L.append(f"| {c} | C1b SHELM-triggered < Reactive (3% margin) | {st.mean():.2f} vs {r3.mean():.2f}; "
                 f"{(st < r3 - 1e-9).sum()}/{(st > r3 + 1e-9).sum()} seeds; p {pv:.2g} | {'Yes' if st.mean() < r3.mean() and pv < 0.05 else 'No'} |")


def main(cases=("case30", "case57", "case118")):
    L = ["# SHELM v3 + Immune-KS: pre-declared criteria", "", "From `shelm_v3_<case>_test.csv` and `closed_loop_<case>.csv` (Run 1, seeds 400–409), `closed_loop_run2_<case>.csv` (Run 2, seeds 410–419).", "",
         "| Case | Criterion | Result | Met? |", "|---|---|---|---|"]
    for c in cases:
        p = os.path.join(RES, f"shelm_v3_{c}_test.csv")
        if not os.path.exists(p):
            continue
        R = [r for r in rd(p) if float(r["budget"]) == 1.0]
        col = lambda m, k: np.array([float(r[k]) for r in R if r["method"] == m])
        a = col(MAIN, "recall")
        ps = {m: w(a, col(m, "recall")) for m in ("Loading now", "Heart 1 h", "Heart multi-horizon + per-line")}
        H = holm(ps)
        for m in ("Loading now", "Heart 1 h"):
            pass
        p1 = all(a.mean() > col(m, "recall").mean() and H[m] < 0.05 for m in ("Loading now", "Heart 1 h"))
        L.append(f"| {c} | P1 > Loading now, Heart 1 h | {a.mean():.3f} vs {col('Loading now', 'recall').mean():.3f}, "
                 f"{col('Heart 1 h', 'recall').mean():.3f}; Holm p {H['Loading now']:.2g}, {H['Heart 1 h']:.2g} | {'Yes' if p1 else 'No'} |")
        m = "Heart multi-horizon + per-line"
        p2 = a.mean() > col(m, "recall").mean() and H[m] < 0.05
        L.append(f"| {c} | P2 > Heart multi-horizon + per-line | {a.mean():.3f} vs {col(m, 'recall').mean():.3f}; Holm p {H[m]:.2g} | {'Yes' if p2 else 'No'} |")
        fa = col(MAIN, "fa_day").mean()
        L.append(f"| {c} | P3 test FA/day in 0.8-1.2 | {fa:.2f} (Heart 1 h {col('Heart 1 h', 'fa_day').mean():.2f}) | {'Yes' if 0.8 <= fa <= 1.2 else 'No'} |")
        for run, fn in (("Run 1", f"closed_loop_{c}.csv"), ("Run 2", f"closed_loop_run2_{c}.csv")):
            closed(L, c, run, os.path.join(RES, fn))
    out = os.path.join(RES, "shelm_v3_criteria.md")
    with open(out, "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
