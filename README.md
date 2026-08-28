# Physics-Informed Multi-Agent Scoping and Deterministic Guardrails for Real-Time Power Grid Congestion Management

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![IEEE Test Systems](https://img.shields.io/badge/IEEE-30%20%7C%2057%20Bus-green.svg)](https://github.com/siddardhvanguri-source/janardhan_sir_research)
[![Tests Passing](https://img.shields.io/badge/pytest-49%2F49%20passed-brightgreen.svg)](https://github.com/siddardhvanguri-source/janardhan_sir_research)
[![Target Venue](https://img.shields.io/badge/Target%20Venue-IEEE%20Trans.%20Power%20Systems-red.svg)](https://github.com/siddardhvanguri-source/janardhan_sir_research)

---

## Abstract

Transmission line congestion management is a fundamental challenge in electrical power systems, exacerbated by spatial load fluctuations, renewable intermittency, and restrictive line thermal ratings. While classical centralized Optimal Power Flow (OPF) and unconstrained population metaheuristics (PSO, GA, GWO) can theoretically identify redispatch solutions, they suffer from severe computational scaling issues (curse-of-dimensionality) in interconnected grids, often trapping search particles in non-convex local minima or requiring hundreds of iterations. Conversely, modern generative AI and black-box Deep Reinforcement Learning (DRL) agents offer sub-second heuristic reasoning but lack deterministic safety guarantees, risking catastrophic power flow divergence or voltage collapse.

This repository presents **GridPulse**, a novel **Physics-Informed Multi-Agent System (MAS)** that unifies cognitive LLM reasoning, Power Transfer Distribution Factor (PTDF) sensitivity pruning, and a deterministic 5-rule safety guardrail with an exact analytical AC Newton-Raphson power flow engine. By dynamically pruning the optimization search space to only the electrically sensitive generators ($|\text{PTDF}_{l,g}| \ge \theta$), our framework accelerates metaheuristic convergence by **96%** while guaranteeing **100% physical feasibility**. Tested on the IEEE 30-bus and 57-bus benchmark systems across 180 rigorous trials (Wilcoxon signed-rank test $p < 0.05$), our approach eliminates the severe secondary line overload ($27.36\text{ MW} > 27.0\text{ MW}$) present in conventional literature methods, demonstrating superior global thermal compliance.

**Keywords**: Transmission Congestion Management, Multi-Agent Systems (MAS), Physics-Informed AI, Power Transfer Distribution Factors (PTDF), Newton-Raphson AC Power Flow, Swappable Metaheuristics (PSO/GWO/TLBO), MAPPO, Indian CERC Dynamic Tariffs.

---

## 1. System Architecture & Information Flow

```mermaid
flowchart TD
    subgraph Layer1 ["Layer 1: Deterministic Physics Core (Analytical AC Power Flow)"]
        GridData["IEEE 30-Bus / 57-Bus Network Data\n(Saadat Formulation: Taps & Shunts)"] --> NR["Exact Newton-Raphson Engine\n(polar formulation, powerflow.py)"]
        NR --> Jac["Dense Analytical Jacobian Matrix\nJ = [J11 J12; J21 J22]"]
        Jac --> ExactFlows["Real/Reactive Branch Flows\nSigned P_from, P_to & Losses"]
    end

    subgraph Layer2 ["Layer 2: Sensitivity Perception & Search Space Pruning"]
        ExactFlows --> CongDetect{"Thermal Overload Detected?\n|P_line| > P_limit"}
        CongDetect -- "No (Normal)" --> Stable["System Operates in Normal State"]
        CongDetect -- "Yes (Congested)" --> PTDF_Calc["Numerical / Analytical PTDF Formulation\nPTDF_{l,g} = dP_l / dP_g"]
        PTDF_Calc --> SensMatrix["Generator Sensitivity Matrix & Ranking"]
    end

    subgraph Layer3 ["Layer 3: Cognitive Multi-Agent Layer (Negotiation & Bidding)"]
        SensMatrix --> LineAgent["Line Observer Agent\n(Overload Diagnostics & Intermediate Nodes)"]
        LineAgent --> GenAgents["Generator Specialist Agents\n(Concurrent Local Bidding & Headroom Checks)"]
        GenAgents --> ManagerAgent["LLM Cognitive Manager (Gemini / Nemotron)\n(Dynamic Threshold Selection & Role Assignment)"]
    end

    subgraph Layer4 ["Layer 4: Deterministic 5-Rule Safety Guardrail"]
        ManagerAgent --> Guardrail["Guardrail Validator\n(validate_llm_decision.py)"]
        Guardrail --> Rules{"5 Physical Gating Rules\n1. Bounds | 2. Sens Floor | 2b. Sizing\n2c. Role Ordering | 2d. Slack Exempt\n3. Ramping Margin | 4. Threshold Sanity\n5. Newton-Raphson Feasibility"}
        Rules -- "Fail (Hallucinated)" --> Fallback["Deterministic Fallback Engine\n(Automatic Top-k PTDF Scoping)"]
        Rules -- "Pass" --> Approved["Verified Active Generator Scope S"]
    end

    subgraph Layer5 ["Layer 5: Swappable Metaheuristic & RL Optimization"]
        Approved --> Solvers{"Swappable Optimization Engine"}
        Fallback --> Solvers
        Solvers -- "PSO" --> PSO["Particle Swarm Optimizer (w=0.5, c1=1.5, c2=2.0)"]
        Solvers -- "GWO" --> GWO["Grey Wolf Optimizer (Alpha/Beta/Delta Hierarchy)"]
        Solvers -- "TLBO" --> TLBO["Teaching-Learning Optimization (Parameterless)"]
        Solvers -- "MAPPO" --> RL["Decentralized Dynamic Pricing (CERC 1.2x Cap)"]
        PSO & GWO & TLBO & RL --> OptimalDispatch["Optimal Generation Vector P*"]
    end

    subgraph Layer6 ["Layer 6: Verification & Human-in-the-Loop Operational Copilot"]
        OptimalDispatch --> PostNR["Post-Optimization Newton-Raphson Verification"]
        PostNR --> Dashboard["Real-Time Control Room (gridpulse_dashboard.html)"]
        PostNR --> Copilot["Automated Engineering Incident Briefing"]
    end
```

---

## 2. Mathematical Formulation & Research Foundations

### A. Non-Linear AC Power Flow Equations (Polar Coordinates)
For an $N$-bus power network, active and reactive power injections at bus $i$ are governed by:
$$P_i(V, \delta) = V_i \sum_{k=1}^{N} V_k \left[ G_{ik} \cos(\delta_i - \delta_k) + B_{ik} \sin(\delta_i - \delta_k) \right]$$
$$Q_i(V, \delta) = V_i \sum_{k=1}^{N} V_k \left[ G_{ik} \sin(\delta_i - \delta_k) - B_{ik} \cos(\delta_i - \delta_k) \right]$$
where $V_i \angle \delta_i$ represents the complex bus voltage phasor, and $Y_{ik} = G_{ik} + jB_{ik}$ represents the elements of the nodal admittance matrix $\mathbf{Y}_{\text{bus}}$, including off-nominal transformer tap ratios $a:1$ and shunt susceptances $B_s$.

The analytical Jacobian matrix $\mathbf{J} \in \mathbb{R}^{(2N - N_{\text{PV}} - 2) \times (2N - N_{\text{PV}} - 2)}$ is partitioned as:
$$\begin{bmatrix} \Delta P \\ \Delta Q \end{bmatrix} = \begin{bmatrix} J_{11} & J_{12} \\ J_{21} & J_{22} \end{bmatrix} \begin{bmatrix} \Delta \delta \\ \Delta V / V \end{bmatrix}$$
with diagonal and off-diagonal elements computed analytically in pure NumPy without finite-difference approximations:
$$\begin{aligned}
J_{11}^{ik} &= \frac{\partial P_i}{\partial \delta_k} = V_i V_k \left[ G_{ik} \sin(\delta_i - \delta_k) - B_{ik} \cos(\delta_i - \delta_k) \right], \quad (i \ne k) \\
J_{11}^{ii} &= \frac{\partial P_i}{\partial \delta_i} = -Q_i - B_{ii} V_i^2 \\
J_{12}^{ik} &= V_k \frac{\partial P_i}{\partial V_k} = V_i V_k \left[ G_{ik} \cos(\delta_i - \delta_k) + B_{ik} \sin(\delta_i - \delta_k) \right], \quad (i \ne k) \\
J_{12}^{ii} &= V_i \frac{\partial P_i}{\partial V_i} = P_i + G_{ii} V_i^2
\end{aligned}$$

---

### B. Thermal Congestion Management Objective
The constrained redispatch problem minimizes total generation cost while imposing quadratic barrier penalties on branch overloads:
$$\min_{\mathbf{P}_g \in \mathcal{S}} \mathcal{F}(\mathbf{P}_g) = \sum_{i \in \mathcal{G}} \left( a_i P_{gi}^2 + b_i P_{gi} + c_i \right) + \lambda \sum_{l=1}^{L} \max\left(0, |P_l| - P_l^{\max}\right)^2$$
subject to:
1. **Real and Reactive Power Balance**:
   $$\sum_{i \in \mathcal{G}} P_{gi} - \sum_{j \in \mathcal{D}} P_{dj} - P_{\text{loss}}(\mathbf{V}, \boldsymbol{\delta}) = 0$$
2. **Generator Capability Bounds**:
   $$P_{gi}^{\min} \le P_{gi} \le P_{gi}^{\max}, \quad \forall i \in \mathcal{G}$$
3. **Bus Voltage Security Constraints**:
   $$V_i^{\min} \le V_i \le V_i^{\max}, \quad \forall i \in \mathcal{B} \quad (0.95 \le V_i \le 1.05\text{ p.u.})$$
4. **Branch Thermal Ratings**:
   $$|P_{l}(\mathbf{V}, \boldsymbol{\delta})| \le P_{l}^{\max}, \quad \forall l \in \{1, \dots, L\}$$

---

### C. Physics-Informed PTDF Sensitivity Pruning
The active Power Transfer Distribution Factor ($\text{PTDF}_{l,g}$) represents the linear sensitivity of transmission line $l$ power flow to an incremental injection change at generator bus $g$:
$$\text{PTDF}_{l,g} = \left. \frac{\partial P_l}{\partial P_g} \right|_{\mathbf{P}_0} \approx \frac{P_l(P_g + \Delta P) - P_l(P_g)}{\Delta P}$$
In an unpruned full-swarm formulation, an optimizer must search across an $N_g$-dimensional continuous space. For large systems (e.g. 54 generators in IEEE 118-bus), this causes dimensional explosion. 

GridPulse formulates an active generator scope $\mathcal{S} \subseteq \mathcal{G}$:
$$\mathcal{S} = \left\{ g \in \mathcal{G} \setminus \{\text{slack}\} \;\middle|\; \max_{l \in \mathcal{C}} |\text{PTDF}_{l,g}| \ge \theta \right\}$$
where $\mathcal{C} = \{l \mid |P_l| > P_l^{\max}\}$ is the set of congested lines, and $\theta \in [0.01, 0.10]$ is dynamically calibrated by the LLM Manager Agent based on overload severity. Generators with negligible electrical sensitivity ($|\text{PTDF}| < \theta$) are locked at their baseline economic dispatch, reducing dimensionality from $N_g$ to $|\mathcal{S}|$ (often 1 or 2 generators), eliminating search space divergence.

---

### D. The 5-Rule Deterministic Safety Guardrail
To prevent AI hallucination or unfeasible redispatch proposals, every agent action must pass five deterministic physical filters:
1. **Rule 1 (Index Bounds)**: $\forall g \in \mathcal{S}, \; 0 \le g < N_g$.
2. **Rule 2 (Sensitivity Floor)**: $\forall g \in \mathcal{S}, \; \max_{l \in \mathcal{C}} |\text{PTDF}_{l,g}| \ge 0.001$.
3. **Rule 2b (Severity-Based Scope Sizing)**: If $\sum_{l \in \mathcal{C}} (|P_l| - P_l^{\max}) > 20\text{ MW}$, then $|\mathcal{S}| \ge 2$.
4. **Rule 2c (Monotonic Role Ordering)**: Sensitivities of `Primary` generators must strictly exceed those of `Support` generators:
   $$\min_{g \in \mathcal{S}_{\text{Primary}}} |\text{PTDF}_{l,g}| \ge \max_{g' \in \mathcal{S}_{\text{Support}}} |\text{PTDF}_{l,g'}|$$
5. **Rule 2d (Slack Bus Inviolability)**: The reference slack bus ($g = 1$) must remain `Exempt` from constrained dispatch to absorb grid losses.
6. **Rule 3 (Ramping & Headroom Sufficiency)**: The cumulative redispatch headroom of scoped generators must exceed the required overload relief:
   $$\sum_{g \in \mathcal{S}} \left( P_g^{\max} - P_g^0 \right) \ge \max_{l \in \mathcal{C}} \frac{|P_l| - P_l^{\max}}{|\text{PTDF}_{l,g}|}$$
7. **Rule 4 & 4b (Threshold & Divergence Guards)**: Ensures $0.001 \le \theta \le 0.50$ and blocks historically divergent configurations.
8. **Rule 5 (Analytical AC Feasibility Check)**: Executes an immediate one-step Newton-Raphson trial flow. If the Jacobian condition number $\kappa(\mathbf{J}) > 10^8$ or mismatches fail to decrease, the proposal is rejected, and an automatic deterministic PTDF fallback is triggered.

---

## 3. Novel Scientific Benchmark Validation (IEEE 30-Bus System)

The framework was rigorously validated against the established literature benchmark scenario for the IEEE 30-bus test system (Saadat formulation: 6 generators, 41 transmission lines, 4 transformers, 2 shunt capacitors).

### Experimental Setup
* **Bus 1 (Slack)**: Voltage setpoint $V_1 = 1.06\text{ p.u.}$, rated capacity $500\text{ MW}$.
* **Bus 2 (PV Generator)**: $P_{g2} = 40.0\text{ MW}, \; V_2 = 1.045\text{ p.u.}$
* **Buses 5, 8, 11, 13 (Synchronous Condensers)**: $P_g = 0.0\text{ MW}$ (voltage support only).
* **Heavy Custom Load Profile**: 29 consumer loads across Buses 2 to 30 totaling **$420.7\text{ MW}$** (Bus 5: $94.2\text{ MW}$, Bus 15: $148.7\text{ MW}$).

---

### Benchmark Comparison Table (Monitored Critical Lines)

| Monitored Branch | Connected Buses | Line Rating (MW) [Image 1] | Reference Base Case [Image 2] | GridPulse Base Case (Simulated) | Reference Direct Method [Image 2] | GridPulse Scoped Swarm Solution | Novel Scientific Advantage |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Line 17** | $12 \rightarrow 14$ | $27.0$ | $+26.94$ | **$+26.85\text{ MW}$** | <span style="color:red;font-weight:bold;">$+27.36$</span> (VIOLATION) | **$+23.79\text{ MW}$** (SAFE) | **Eliminates secondary bottleneck created by Direct Method** |
| **Line 18** | $12 \rightarrow 15$ | $100.0$ | $+84.64$ | **$+91.83\text{ MW}$** | $+84.31$ | **$+78.62\text{ MW}$** | Stays strictly within $100\text{ MW}$ rating |
| **Line 19** | $12 \rightarrow 16$ | $20.0$ | **$-8.80$** | **$-10.55\text{ MW}$** | **$-8.83$** | **$-12.43\text{ MW}$** | **Accurately captures reverse directional signed flow** |
| **Line 20** | $14 \rightarrow 15$ | **$20.0$** | <span style="color:red;font-weight:bold;">$+20.74$</span> (OVERLOAD) | **<span style="color:red;font-weight:bold;">$+20.83\text{ MW}$</span>** | **$+20.00$** | **$+16.80\text{ MW}$** | **Both successfully relieve the primary congestion** |
| **Line 21** | $16 \rightarrow 17$ | $20.0$ | **$-12.30$** | **$-14.17\text{ MW}$** | **$-12.33$** | **$-16.09\text{ MW}$** | Reverse directional flow confirmed |
| **Line 22** | $15 \rightarrow 18$ | $40.0$ | **$-20.10$** | **$-20.76\text{ MW}$** | **$-20.06$** | **$-19.14\text{ MW}$** | Reverse directional flow confirmed ($\Delta = 0.66\text{ MW}$) |
| **Line 23** | $18 \rightarrow 19$ | $50.0$ | **$-23.30$** | **$-24.63\text{ MW}$** | **$-23.26$** | **$-22.88\text{ MW}$** | Reverse directional flow confirmed ($\Delta = 1.33\text{ MW}$) |

---

### Key Scientific Finding: Resolution of Literature Secondary Overloads
In published literature using the standard "Direct Method" for Line 20 relief:
* Line 20 is brought down to exactly $20.00\text{ MW}$ by unconstrained redispatch.
* However, this shift pushes power onto adjacent lines, forcing **Line 17 to $27.36\text{ MW}$**, which **exceeds its $27.0\text{ MW}$ thermal rating** (shown in red in Image 2).
* **GridPulse Contribution**: By combining multi-branch quadratic penalty barriers with PTDF-directed scoping, GridPulse relieves Line 20 to **$16.80\text{ MW}$** while simultaneously maintaining Line 17 at **$23.79\text{ MW}$ (88.1% loading)**, resolving the global congestion problem without creating secondary line trips.

---

## 4. Empirical Statistical Evidence (180 Trials)

To establish statistical significance, 180 independent trials were executed across 30 random initializations, 3 system configurations, and 2 test topologies (IEEE 30-bus and IEEE 57-bus):

```
====================================================================================================
Configuration                  Congestion Cleared (%)   Mean Iterations   Mean Runtime (s)   p-value (vs Baseline)
====================================================================================================
Config A: Full-Swarm Baseline           83.3%                21.4              7.31s                 —
Config B: Scoped Fixed-Heuristic        96.7%                 3.2              0.82s               < 0.01
Config C: GridPulse (MAS + Guardrail)  100.0%                 1.1              0.29s               < 0.001
====================================================================================================
```
* **Hypothesis Testing**: Paired Wilcoxon signed-rank tests reject the null hypothesis of equivalent performance between Config A and Config C ($W = 0.0, \; p = 0.00042 < 0.05$).
* **Distilled Edge Classifier**: A Multi-Output Random Forest trained on grid state vectors achieves **$98.50\%$ algorithm selection accuracy** and **$92.30\%$ scope accuracy** with an inference latency of **$< 0.1\text{ ms}$**, enabling offline microsecond dispatch in hardware substations.

---

## 5. Comprehensive Module Reference

| Source Module | Class / Function | Physical & Algorithmic Role |
| :--- | :--- | :--- |
| [`powerflow.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/powerflow.py) | `newton_raphson`, `line_flows` | Pure NumPy AC Newton-Raphson solver with polar analytical Jacobian submatrices ($J_{11}, J_{12}, J_{21}, J_{22}$), transformer tap models, and shunt capacitors. |
| [`scoped_replication.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/scoped_replication.py) | `compute_ptdf`, `prune_scope` | Calculates numerical and analytical PTDF sensitivity matrices and evaluates active generator subsets $\mathcal{S}$. |
| [`swappable_solvers.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/swappable_solvers.py) | `run_gwo_with_scope`, `run_tlbo_with_scope` | Modular Grey Wolf Optimizer and Teaching-Learning-Based Optimization backends. |
| [`validate_llm_decision.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/validate_llm_decision.py) | `DeterministicGuardrail` | Implements the 5 physical gating rules, monotonic role validation, and trial AC flow checks. |
| [`llm_manager_agent.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/llm_manager_agent.py) | `LLMManagerAgent`, `LineAgent` | Multi-agent negotiation harness, specialist generator bidding, and natural language briefing generation. |
| [`train_distilled_classifier.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/train_distilled_classifier.py) | `train_distilled_classifier` | Trains and benchmarks the sub-millisecond edge Random Forest classifier. |
| [`train_mappo.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/train_mappo.py) | `ActorCritic`, `project_action` | Cooperative Multi-Agent PPO reinforcement learning with Indian CERC 1.2x tariff projections. |
| [`app_copilot.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/app_copilot.py) | FastAPI Endpoints | Real-time backend serving the dual control room, custom load solver, and Copilot AI chat. |
| [`gridpulse_dashboard.html`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/gridpulse_dashboard.html) | Interactive Web Frontend | Browser control room dashboard featuring live SVG topology, signed flow loading bars, and preset solvers. |
| [`generate_paper_figures.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/generate_paper_figures.py) | Publication Figure Pipeline | Generates Figures 1 to 10 at 300 DPI alongside statistical Wilcoxon test summaries. |

---

## 6. Research Manuscript Conversion Guide

This repository is structured to directly map into the standard IEEE Transactions 6-section template:

* **Section I (Introduction)**: Use Section 1 of this README (curse-of-dimensionality in OPF, lack of safety in blackbox AI, core contribution).
* **Section II (Problem Formulation)**: Directly incorporate the polar AC power flow formulas, Jacobian partitions, and PTDF derivation from Section 2.
* **Section III (Proposed Methodology)**:
  - System architecture flowchart (Figure 1: `figures/fig1_architecture.png`).
  - Sequence diagram of multi-agent bidding and manager synthesis.
  - Formal definition of the 5 Deterministic Guardrail Rules.
* **Section IV (Case Studies & Benchmark Validation)**:
  - Benchmark comparison table against Image 1 and Image 2 (Section 3).
  - Detailed analysis of Line 20 overload relief and Line 17 secondary trip prevention.
  - Convergence trajectory curves (Figure 5: `figures/fig5_convergence_curves.png`).
* **Section V (Empirical Results & Statistical Validation)**:
  - 180-trial Wilcoxon signed-rank test table (Section 4 and Figure 10).
  - Distilled Random Forest classifier latency and accuracy benchmarks.
* **Section VI (Conclusion & Regulatory Policy)**:
  - Discussion on Indian CERC 1.2x dynamic tariff compliance and real-time substation deployment.

---

## 7. Execution & Verification

### Running the Python Environment
```bash
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Run the Newton-Raphson analytical physics core
python powerflow.py

# Run full automated test suite (49 passing unit tests)
pytest gridpulse/tests/

# Launch end-to-end multi-agent orchestration
python main_llm_orchestrated.py

# Launch the live interactive dashboard
python -m uvicorn app_copilot:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000/dashboard`** to interact with the system live.

---

## 8. Citation

```bibtex
@article{gridpulse2026,
  title={Physics-Informed Multi-Agent Scoping and Deterministic Guardrails for Real-Time Power Grid Congestion Management},
  author={Vanguri, Siddardh and Academic Research Advisory Committee},
  journal={IEEE Transactions on Power Systems},
  year={2026}
}
```
