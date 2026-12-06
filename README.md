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
