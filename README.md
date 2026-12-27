# Repository guide for reviewers

This repository holds the code and data for two manuscripts by Sai Siddardh V. S. and N. Janarthanan.
Only the folders listed under each paper belong to it. Everything else is earlier, separate work (see the last list).
All data are synthetic except the recorded England & Wales demand named in each paper.

## Paper 1: Immune-KS (sensitivity-based re-dispatch with AC verification)

| Path | What it holds |
|---|---|
| `paper/` | Manuscript source (`main_q1.tex`), figures, bibliography, Elsevier versions |
| `immune_k_congestion/*.py` (top level of that folder) | Solver, load flow, IEEE cases, baselines and study scripts: `paper_headtohead.py`, `baseline_acopf.py`, `dynamic_study.py`, `q1_dynamic.py`, `q1_extras.py`, `healing_study.py`, `ablation.py`, `case2_ieee57.py` |
| `immune_k_congestion/test_immune_k_suite.py` | Unit tests |
| `immune_k_congestion/results/` | Stored results, including `immune_k_report.md` |
| Commit cited in the paper | `d9884382d810d97dabdaa871351c914143661ded` |

## Paper 2: Early dispatch under ramp limits, with an optional learned congestion alarm (HLM, HLM-A)

| Path | What it holds |
|---|---|
| `paper2/` | Manuscript source (`main2.tex`), figures, `ML_WRITEUP.md`, Elsevier versions |
| `immune_k_congestion/heartweb/` | Synthetic grid generator, closed-loop runs and statistics |
| `immune_k_congestion/heartweb/shelm/` | Closed loops (`closed_loop2.py`, `closed_loop3.py`), MPC baseline (`mpc_baseline.py`), HLM-A gate (`agent_gate.py`), stats (`table_vi_holm.py`, `hlma_stats.py`), figures |
| `immune_k_congestion/heartweb/PROTOCOL_*.md` | Pre-declared protocols, including `PROTOCOL_MPC_BASELINE.md` with its amendment and correction |
| `immune_k_congestion/heartweb/test_closed_loop3.py` | Tests for the ramp and early-dispatch rules |
| Commit cited in the paper | `fb2eb046b048441b7592132bead9ebb1e84f015c` |

## Reproduction targets

Reproduce each paper from the commit it cites, not from `main`, which may change: Paper 1 `d9884382d810d97dabdaa871351c914143661ded`, Paper 2 `fb2eb046b048441b7592132bead9ebb1e84f015c` (`git checkout <commit>`).

## License

The code is released under the MIT License (see `LICENSE`).
Result files, figures, pre-declared protocols and documentation are released under CC BY 4.0 (see `LICENSE-CC-BY-4.0`, which lists the folders): reuse them freely with credit to the authors and the relevant paper.
The manuscript text (`paper/*.tex`, `paper2/*.tex` and their PDFs) is covered by neither license.

**Third-party material keeps its own license and is not covered by our MIT License:**
- `immune_k_congestion/case30_pypower.py` and `case57_pypower.py`: PYPOWER case files, copyright PSERC, BSD-style license (notice kept in each file).
- `immune_k_congestion/case118_pypower.py` and `case300_pypower.py`: IEEE test cases converted with pandapower (BSD license).
- England and Wales demand series (Taylor, 2003): not stored here; the code loads it from the `pmdarima` package (MIT license).
- `archive/app/` and `archive/client/`: depend on npm packages under their own licenses, as listed in `package-lock.json`.

## Submission material

`submission/`: cover letters and highlights for each journal.

## Not part of either paper

Earlier, separate work kept for the record. It is not used in either manuscript and its claims are not those of the papers:
`GRIDPULSE.md`, `gridpulse/`, `gridpulse_dashboard.html`, `IEEE_30_Bus_Power_Flow_Report.docx`, `PROFESSOR_PRESENTATION_BRIEF.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_STATUS.md`, `STATUS.md`, `PAPER_MATERIAL.md`, `limitations.md`, `train_mappo.py`, `train_distilled_classifier.py`, `checkpoints/`, `llm/`, `llm_manager_agent.py`, `main_llm_orchestrated.py`, `app_copilot.py`, `validate_llm_decision.py`, the other top-level `*.py` and `*.csv` files, `archive/` (including an archived writing-style guide, `archive/claude_skills/plain-academic-writing/`), `scratch/`, `config/`, `figures/`, and `immune_k_congestion/*PROMPT*.md`.

---

# Immune-KS: A Damage-Aware, Forecast-Driven, Immune-Inspired Framework for Real-Time Power-Grid Congestion Management

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![IEEE 30 & 57 Bus](https://img.shields.io/badge/IEEE%20Grids-30%20%7C%2057%20%7C%20118%20%7C%20300--Bus-0f766e)](immune_k_congestion/case30_pypower.py)
[![Tests](https://img.shields.io/badge/Tests-14%2F14%20Passing-16a34a)](immune_k_congestion/test_immune_k_suite.py)

> A power grid that protects itself like the human body. It catches overloaded lines instantly, checks every cure against real physics, puts protection only where the tissue is weak, and heals **before** the next overload arrives.

**Immune-KS** is benchmarked against **Varghese et al., "Congestion management in power grids using MAS and PSO", *Franklin Open* 12 (2025) 100303**, on the paper's exact system and values, plus a second, harder IEEE 57-bus case.

| What we measured | Paper (MAS + PSO) | **Immune-KS** |
|---|---|---|
| Real cost on the paper's own case (true AC physics, 30 seeds) | $818.36/hr (the paper reports $639.87) | **$806.46/hr** |
| Feasible runs, 30-bus / 57-bus | 17/30 / **0/10** | **30/30 / 10/10** |
| Power-flow solves per dispatch (30-bus / 57-bus two-congested-line case) | 1301 | **5 / 13** |
| Median time per dispatch, Immune-KS (30-bus / 57-bus two-congested-line case) | see paper tables | **13.9 ms / 57.6 ms** |
| Overload if load grows +5% after the cure | 9.35 MW | **0 MW** (+$0.42/hr) |
| Real hourly demand (England & Wales), 30 fresh seeds, generators not ramp-limited | reactive re-dispatch | **forward overload halved (p < 10⁻⁸)**; a forecast-equipped SLP with a 5% margin is level (5.66 vs 6.10 MW, Holm p = 0.055) |

> Numbers here summarise the manuscripts. Where anything in this repository differs from a manuscript, the manuscript and its cited commit are authoritative.


**[Full Immune-KS documentation →](immune_k_congestion/README.md)** It has the results, the plain-English story, worked examples, architecture, glossary, the 5-minute lab and honest limitations.

```bash
pip install numpy scipy matplotlib pytest
cd immune_k_congestion
python -m pytest test_immune_k_suite.py -q     # 10 tests
python paper_headtohead.py                     # reproduce Case 1 vs the paper
```

---

## Also in this repository: GridPulse

Before Immune-KS, this repository developed **GridPulse**: *Physics-Informed Multi-Agent Scoping and Deterministic Guardrails for Real-Time Power Grid Congestion Management*. It combines LLM-orchestrated multi-agent scoping with deterministic physics guardrails, MAPPO and distilled-classifier agents, literature replication and a 180-trial statistical study.

**[GridPulse documentation →](GRIDPULSE.md)** Its code lives at the repository root ([`gridpulse/`](gridpulse/), `main_llm_orchestrated.py`, `run_experiments.py`, `resolve_grid_congestion.py`, …).
