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

## Submission material

`submission/`: cover letters and highlights for each journal.

## Not part of either paper

Earlier, separate work kept for the record. It is not used in either manuscript and its claims are not those of the papers:
`GRIDPULSE.md`, `gridpulse/`, `gridpulse_dashboard.html`, `PROFESSOR_PRESENTATION_BRIEF.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_STATUS.md`, `STATUS.md`, `PAPER_MATERIAL.md`, `limitations.md`, `train_mappo.py`, `train_distilled_classifier.py`, `checkpoints/`, `llm/`, `llm_manager_agent.py`, `main_llm_orchestrated.py`, `app_copilot.py`, `validate_llm_decision.py`, the other top-level `*.py` and `*.csv` files, `archive/`, `scratch/`, `config/`, `figures/`, and `immune_k_congestion/*PROMPT*.md`.

---

# Immune-KS: A Damage-Aware, Forecast-Driven, Immune-Inspired Framework for Real-Time Power-Grid Congestion Management

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![IEEE 30 & 57 Bus](https://img.shields.io/badge/IEEE%20Grids-30--Bus%20%7C%2057--Bus-0f766e)](immune_k_congestion/case30_pypower.py)
[![Tests](https://img.shields.io/badge/Tests-10%2F10%20Passing-16a34a)](immune_k_congestion/test_immune_k_suite.py)

> A power grid that protects itself like the human body. It catches overloaded lines instantly, checks every cure against real physics, puts protection only where the tissue is weak, and heals **before** the next overload arrives.

**Immune-KS** is benchmarked against **Varghese et al., "Congestion management in power grids using MAS and PSO", *Franklin Open* 12 (2025) 100303**, on the paper's exact system and values, plus a second, harder IEEE 57-bus case.

| What we measured | Paper (MAS + PSO) | **Immune-KS** |
|---|---|---|
| Real cost on the paper's own case (true AC physics, 30 seeds) | $818.36/hr (the paper reports $639.87) | **$806.46/hr** |
| Feasible runs, 30-bus / 57-bus | 17/30 / **0/10** | **30/30 / 10/10** |
| Power-flow solves per dispatch | 1301 | **4–5** |
| Time per dispatch (30-bus / 57-bus) | 0.66 s / 8.7 s | **14 ms / 24 ms** |
| Overload if load grows +5% after the cure | 9.35 MW | **0 MW** (+$0.42/hr) |
| Overload in real-time operation (10 random scenarios) | 25.08 MW | **10.56 MW (−57.9%, p = 0.002)** |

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
