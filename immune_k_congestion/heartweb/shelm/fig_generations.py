"""Generate IEEE two-column generations comparison figure (fig:gen).

Usage (from `immune_k_congestion/`):
    PYTHONPATH=. python -m heartweb.shelm.fig_generations
"""
from __future__ import annotations

import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.abspath(os.path.join(HERE, "..", "results"))
OUT_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", "paper2", "figures"))

CASES = [
    ("case30", "IEEE 30-bus"),
    ("case57", "IEEE 57-bus"),
    ("case118", "IEEE 118-bus"),
]

POLICIES = [
    ("ED only", "ED only", "#999999", 0.55, "none", 0.0),
    ("PSO reactive (1% margin)", "Base paper (PSO)", "#56B4E9", 0.68, "none", 0.0),
    ("Reactive Immune-KS (1% margin)", "Paper 1 (Immune-KS)", "#0072B2", 0.72, "none", 0.0),
    ("SHELM early dispatch + memory", "Paper 2 (Immune-KS + HLM)", "#D55E00", 0.90, "#111111", 1.1),
    ("Oracle (actual next hour)", "Oracle", "#009E73", 0.68, "none", 0.0),
]


def _read_case_rows(case_name: str) -> dict[tuple[str, str], float] | None:
    paths = []
    for tag in ("", "_fresh", "_fresh_A", "_fresh_B", "_fresh_C", "_fresh_L", "_fresh_K", "_fresh_O"):
        for stem in ("closed_loop_run3_", "generations_"):
            pth = os.path.join(RES_DIR, f"{stem}{case_name}{tag}.csv")
            if os.path.exists(pth):
                paths.append(pth)
    if not paths:
        return None
    data: dict[tuple[str, str], float] = {}
    for path in paths:
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("case") == case_name:
                    data[(row["policy"], row["seed"])] = float(row["overload_MWh"])
    return data


def build_figure() -> tuple[str, str]:
    available = []
    for cname, title in CASES:
        d = _read_case_rows(cname)
        if d is not None:
            available.append((cname, title, d))
    if not available:
        raise RuntimeError("No complete closed_loop_run3 + generations CSV pairs found.")

    plt.rcParams.update({
        "font.size": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.family": "serif",
    })

    n_panels = len(available)
    fig, axes = plt.subplots(1, n_panels, figsize=(7.16, 3.05), sharey=False)
    if n_panels == 1:
        axes = [axes]

    p1_key = POLICIES[2][0]
    p2_key = POLICIES[3][0]

    for ax_idx, (ax, (_cname, title, data)) in enumerate(zip(axes, available)):
        seeds = sorted({sd for (_pol, sd) in data.keys()}, key=lambda s: int(s))
        n_s = max(len(seeds), 1)
        offsets = {
            sd: (-0.14 + 0.28 * (i / max(n_s - 1, 1)))
            for i, sd in enumerate(seeds)
        }

        means = []
        for idx, (raw_pol, _lbl, color, alpha, ec, lw) in enumerate(POLICIES):
            vals = [data[(raw_pol, sd)] for sd in seeds if (raw_pol, sd) in data]
            mean_v = sum(vals) / len(vals) if vals else 0.0
            means.append(mean_v)
            ax.bar(
                idx,
                mean_v,
                width=0.62,
                color=color,
                alpha=alpha,
                edgecolor=ec,
                linewidth=lw,
                zorder=2,
            )

        # Thin grey paired lines between Paper 1 and Paper 2 per seed
        for sd in seeds:
            if (p1_key, sd) in data and (p2_key, sd) in data:
                dx = offsets[sd]
                ax.plot(
                    [2 + dx, 3 + dx],
                    [data[(p1_key, sd)], data[(p2_key, sd)]],
                    color="#555555",
                    alpha=0.55,
                    linewidth=0.75,
                    zorder=3,
                )

        # Jittered seed dots on top
        for idx, (raw_pol, _lbl, color, _alpha, _ec, _lw) in enumerate(POLICIES):
            xs = [idx + offsets[sd] for sd in seeds if (raw_pol, sd) in data]
            ys = [data[(raw_pol, sd)] for sd in seeds if (raw_pol, sd) in data]
            dot_col = "#8C2D04" if raw_pol == p2_key else "#222222"
            ax.scatter(
                xs,
                ys,
                s=14,
                color=dot_col,
                edgecolors="#FFFFFF",
                linewidths=0.35,
                alpha=0.88,
                zorder=4,
            )

        ax.set_xticks(range(len(POLICIES)))
        ax.set_xticklabels(
            [p[1] for p in POLICIES],
            fontsize=6.8,
            rotation=24,
            ha="right",
            rotation_mode="anchor",
        )
        ax.set_title(title, fontsize=9, fontweight="bold")
        ax.grid(axis="y", alpha=0.28, linestyle="--", zorder=0)
        if ax_idx == 0:
            ax.set_ylabel("Overload (MWh per week)", fontsize=8.5)

    fig.tight_layout(pad=0.65)
    os.makedirs(OUT_DIR, exist_ok=True)
    pdf_path = os.path.join(OUT_DIR, "generations.pdf")
    png_path = os.path.join(OUT_DIR, "generations.png")
    fig.savefig(pdf_path)
    fig.savefig(png_path, dpi=300)
    plt.close(fig)
    return pdf_path, png_path


if __name__ == "__main__":
    pdf_p, png_p = build_figure()
    print(f"Saved {pdf_p} and {png_p}")
