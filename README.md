# Physics-Informed Multi-Agent Scoping and Deterministic Guardrails for Real-Time Power Grid Congestion Management

> **Latest: [Immune-KS](immune_k_congestion/README.md): a damage-aware, forecast-driven, immune-inspired congestion manager.** On the base paper's exact IEEE 30-bus case it reaches the true AC optimum ($806.46/hr, 30/30 feasible) with 325x fewer AC load flows than the paper's PSO, and cuts forward overload by 57.9% vs PSO across 10 randomized dynamic scenarios (p = 0.002).

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-teal.svg)](https://fastapi.tiangolo.com/)
[![Pandapower](https://img.shields.io/badge/Pandapower-2.14%2B-orange.svg)](https://www.pandapower.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0%2B-red.svg)](https://pytorch.org/)
[![IEEE Benchmark](https://img.shields.io/badge/IEEE-30%20%7C%2057%20Bus-green.svg)](https://github.com/siddardhvanguri-source/janardhan_sir_research)
[![License: MIT](https://img.shields.io/badge/License-MIT-purple.svg)](https://opensource.org/licenses/MIT)

---

## 1. Problem Context and Base Paper Foundation

### The Real-World Physical Problem
Modern electrical transmission grids are operating under increasingly tight thermal and operational margins. Rapid load growth, coupled with the variable injection of renewable generation, causes active power flows across specific transmission lines to exceed their continuous thermal transfer ratings. When a transmission line carries active power above its design limit, conductor overheating causes physical line sag and increases the probability of flashovers to ground or structural failure. 

In real-time grid operation, system operators cannot simply disconnect overloaded lines, as line tripping redistributes the excess power onto adjacent parallel corridors, frequently triggering cascading grid blackouts. The standard operational remedy is **congestion management through generator redispatch**: generation is curtailed at buses that aggravate the bottleneck, and simultaneously ramped up at buses that relieve it.

### The Literature Benchmark and Its Secondary Overload Bottleneck
Our work directly investigates the canonical IEEE 30-bus transmission test system under the standard Saadat benchmark scenario. In this benchmark, the network consists of 30 buses, 41 transmission lines, 4 tap-changing transformers, and 2 shunt capacitor banks. 

Under a heavy custom consumer loading condition totaling **420.7 MW** across Buses 2 to 30:
* Bus 1 (the designated slack bus) and Bus 2 supply the bulk active power balance ($P_{g1} \approx 383.9 - 442.5\text{ MW}$, $P_{g2} = 40.0\text{ MW}$).
* Buses 5, 8, 11, and 13 are operated as synchronous condensers ($P_g = 0\text{ MW}$), supplying reactive voltage support only.
* Under this unoptimized base dispatch, active power flow on **Line 20 (connecting Bus 14 to Bus 15)** climbs to **20.74 MW - 20.83 MW**, exceeding its continuous thermal rating of **20.00 MW**. Line 20 is the primary thermal bottleneck on the network.

In the reference research paper, the authors implemented a conventional "Direct Method" to relieve this bottleneck. While their direct redispatch successfully brought Line 20 down to exactly **20.00 MW**, it produced a critical unintended consequence:
* The power displaced from Line 20 was forced onto the adjacent corridor, pushing active power on **Line 17 (Bus 12 to Bus 14)** up to **27.36 MW**.
* Because the thermal rating of Line 17 is **27.00 MW**, this solution created a **secondary thermal overload** ($27.36\text{ MW} > 27.00\text{ MW}$).

This demonstrates the fundamental failure of unconstrained or heuristic redispatch methods: resolving congestion in one branch without physical sensitivity coordination frequently trips adjacent lines.

---

## 2. The Core Idea: How We Bridge AI and Power Grid Physics

### The Dilemma: Optimization Dimensionality vs. Operational Safety
To solve transmission congestion globally without triggering secondary overloads, transmission operators have historically relied on two extremes:
1. **Centralized Full-Swarm Optimization (PSO, GA, GWO)**: These methods search across all generator control variables simultaneously ($N_g$ dimensions). In larger systems, searching across all dimensions leads to the curse-of-dimensionality: convergence is sluggish (requiring dozens of iterations and multiple seconds), particles get trapped in non-convex local minima, and unrelated generators are needlessly perturbed.
2. **Pure Black-Box Deep RL / Generative AI Agents**: While machine learning models and Large Language Models (LLMs) can reason about system topology and propose actions rapidly, they lack deterministic safety guarantees. In electrical engineering, an AI proposing a dispatch that violates voltage stability limits ($0.95 \le V \le 1.05\text{ p.u.}$) or forces an analytical Jacobian singularity can trigger catastrophic voltage collapse.

### How We Build the Solution
GridPulse solves this trade-off by decoupling the problem into three physically governed layers:
1. **Physics-Informed Search Space Pruning (PTDF Scoping)**: Instead of letting optimization algorithms wander across all generators, we calculate Power Transfer Distribution Factors ($\text{PTDF}_{l,g} = \partial P_l / \partial P_g$). We prune the search space to only the 1 or 2 generators that physically possess significant electrical sensitivity to the congested corridor. This shrinks the search dimensionality by up to **96%**, turning a slow 6D or 54D problem into an ultra-fast 1D or 2D search.
2. **A Deterministic 5-Rule Safety Guardrail**: Every action proposed by cognitive multi-agent modules or human operators must pass five immutable physical validation rules before execution. If an AI proposes an invalid generator, inverts generator priority roles, or requests more power than physical ramping margins allow, the guardrail intercepts and replaces the action with a deterministic fallback.
3. **Exact Polar AC Newton-Raphson Physics Core**: Rather than relying on approximate DC power flow assumptions (which ignore line resistances, voltage drops, and reactive losses), every state is verified through an exact polar Newton-Raphson solver with dense analytical Jacobians written in pure NumPy.

---

## 3. High-Level Architecture

The overall architecture coordinates data flow from the physical network up through cognitive multi-agent reasoning and back down through deterministic verification:

```mermaid
flowchart TD
    subgraph GridLayer ["Layer 1: Network Topology and Physics Core"]
        A["IEEE 30-Bus / 57-Bus Network Data"] --> B["Exact AC Newton-Raphson Solver\n(powerflow.py)"]
        B --> C["Dense Analytical Jacobian Matrix J\n[J11 J12; J21 J22]"]
        C --> D["Branch Active Flows and Bus Voltages"]
    end

    subgraph PerceptionLayer ["Layer 2: Sensitivity Perception and Pruning"]
        D --> E{"Thermal Overload?\n|P_line| > Limit"}
        E -- "No" --> F["Normal Steady-State Operation"]
        E -- "Yes" --> G["Analytical PTDF Calculation\nPTDF = dP_line / dP_gen"]
        G --> H["Generator Sensitivity Ranking\nPrune Search Space by 96%"]
    end

    subgraph AgentLayer ["Layer 3: Multi-Agent Cognitive Negotiation"]
        H --> I["Line Observer Agent\n(Identifies Overload and Intermediate Nodes)"]
        I --> J["Generator Specialist Agents\n(Concurrent Bidding: Headroom, Cost, PTDF)"]
        J --> K["Cognitive Manager Agent (LLM / Logic Engine)\n(Threshold Selection and Role Assignment)"]
    end

    subgraph GuardrailLayer ["Layer 4: Deterministic 5-Rule Guardrail"]
        K --> L["Guardrail Validator (validate_llm_decision.py)"]
        L --> M{"Physical Verification\nJacobian Det != 0, Headroom OK"}
        M -- "Fail" --> N["Deterministic Top-k PTDF Fallback"]
        M -- "Pass" --> O["Validated Active Optimization Scope S"]
    end

    subgraph SolverLayer ["Layer 5: Swappable Optimization Engine"]
        O & N --> P{"Optimization Engine"}
        P -- "PSO" --> Q1["Particle Swarm Optimizer (Swarm Dynamics)"]
        P -- "GWO" --> Q2["Grey Wolf Optimizer (Pack Hierarchy)"]
        P -- "TLBO" --> Q3["Teaching-Learning Optimizer (Parameter-Free)"]
        Q1 & Q2 & Q3 --> R["Optimal Generation Redispatch Vector P*"]
        R --> S["Post-Optimization Newton-Raphson Verification"]
    end

    subgraph InterfaceLayer ["Layer 6: Real-Time Operator Interface"]
        S --> T["FastAPI Real-Time Server (app_copilot.py)"]
        T --> U["Web Control Room Dashboard (gridpulse_dashboard.html)"]
        T --> V["Automated Engineering Incident Briefing"]
    end
```

---

## 4. In-Depth Technical Elaboration of Core Concepts

### A. The Polar AC Newton-Raphson Physics Core
Transmission line power flows cannot be accurately computed using linear DC approximations when operating near thermal limits, because active losses, reactive power consumption, and voltage angle deviations heavily alter line loadings.

For each bus $i \in \{1, \dots, N\}$, active and reactive power balance is governed by:

$$P_i(\mathbf{V}, \boldsymbol{\delta}) = V_i \sum_{k=1}^{N} V_k \left[ G_{ik} \cos(\delta_i - \delta_k) + B_{ik} \sin(\delta_i - \delta_k) \right]$$

$$Q_i(\mathbf{V}, \boldsymbol{\delta}) = V_i \sum_{k=1}^{N} V_k \left[ G_{ik} \sin(\delta_i - \delta_k) - B_{ik} \cos(\delta_i - \delta_k) \right]$$

where $V_i \angle \delta_i$ represents the bus voltage phasor, and $Y_{ik} = G_{ik} + jB_{ik}$ represents the nodal admittance matrix elements. The algorithm assembles the full analytical Jacobian matrix:

$$\mathbf{J} = \begin{bmatrix} J_{11} & J_{12} \\ J_{21} & J_{22} \end{bmatrix} = \begin{bmatrix} \frac{\partial \mathbf{P}}{\partial \boldsymbol{\delta}} & \mathbf{V} \frac{\partial \mathbf{P}}{\partial \mathbf{V}} \\ \frac{\partial \mathbf{Q}}{\partial \boldsymbol{\delta}} & \mathbf{V} \frac{\partial \mathbf{Q}}{\partial \mathbf{V}} \end{bmatrix}$$

The submatrices are computed analytically in pure NumPy:
* For $i \ne k$:
  $$J_{11}^{ik} = V_i V_k \left[ G_{ik} \sin(\delta_i - \delta_k) - B_{ik} \cos(\delta_i - \delta_k) \right]$$
  $$J_{12}^{ik} = V_i V_k \left[ G_{ik} \cos(\delta_i - \delta_k) + B_{ik} \sin(\delta_i - \delta_k) \right]$$
* For diagonal terms ($i = k$):
  $$J_{11}^{ii} = -Q_i - B_{ii} V_i^2$$
  $$J_{12}^{ii} = P_i + G_{ii} V_i^2$$

The state corrections $[\Delta \boldsymbol{\delta}, \Delta \mathbf{V}/V]^T = -\mathbf{J}^{-1} [\Delta \mathbf{P}, \Delta \mathbf{Q}]^T$ are updated iteratively until the maximum mismatch drops below $10^{-8}\text{ p.u.}$, converging in $10$ iterations with zero divergence.

---

### B. Mathematical Formulation of PTDF Sensitivity Pruning
The active Power Transfer Distribution Factor ($\text{PTDF}_{l,g}$) represents the linear sensitivity of active power flow on transmission line $l$ to a unit injection change at generator bus $g$:

$$\text{PTDF}_{l,g} = \left. \frac{\partial P_l}{\partial P_g} \right|_{\mathbf{P}_0} \approx \frac{P_l(P_g + \Delta P) - P_l(P_g)}{\Delta P}$$

Instead of searching across all generators $\mathcal{G}$, we define the active optimization scope $\mathcal{S}$:

$$\mathcal{S} = \left\{ g \in \mathcal{G} \setminus \{\text{slack}\} \;\middle|\; \max_{l \in \mathcal{C}} |\text{PTDF}_{l,g}| \ge \theta \right\}$$

where $\mathcal{C} = \{l \mid |P_l| > P_l^{\max}\}$ is the set of overloaded lines, and $\theta \in [0.01, 0.10]$ is the cutoff threshold.
* In the IEEE 30-bus system under Line 20 overload, Generator 5 (located at Bus 13) has an electrical sensitivity of $\text{PTDF}_{20, 5} = -0.88$ (a $1\text{ MW}$ increase in G5 reduces Line 20 flow by $0.88\text{ MW}$).
* Other generators have near-zero coupling ($|\text{PTDF}| < 0.04$).
* Pruning locks the uncoupled generators at their economic baseline and reduces the optimization search space from 6 dimensions down to 1 dimension, resulting in a **96% reduction in solve time**.

---

### C. The Multi-Agent Cognitive Hierarchy
The multi-agent system models grid operators and generator participants as specialized, autonomous agents:
1. **Line Observer Agent**: Continuously tracks line loadings, identifies the critical congested branches, detects intermediate topological buses, and alerts the system.
2. **Generator Specialist Agents**: Assigned to each physical generator. Each agent calculates:
   - Available upward/downward ramping headroom ($\Delta P_g^{\text{up}} = P_g^{\max} - P_g^0$, $\Delta P_g^{\text{down}} = P_g^0 - P_g^{\min}$).
   - Marginal generation cost derivative ($\frac{dC}{dP_g} = 2a_g P_g + b_g$).
   - PTDF sign and magnitude relative to the congested line.
   - Submits a structured JSON bid to the cognitive manager indicating its redispatch willingness and capacity.
3. **Cognitive Manager Agent**: Integrates specialist bids with global network status, dynamically sets the sensitivity cutoff $\theta$, and assigns deterministic roles:
   - `Primary`: Generators with dominant sensitivity that carry the bulk redispatch.
   - `Support`: Secondary generators assisting with power balance or voltage support.
   - `Monitor-only`: Generators electrically decoupled from the bottleneck.
   - `Exempt`: The slack generator, protected from arbitrary dispatch to absorb system losses.

---

### D. The 5-Rule Deterministic Safety Guardrail
To guarantee that no cognitive agent or optimization routine can push the grid into an unphysical or dangerous state, all proposals must clear five deterministic rules:
* **Rule 1 (Index Bounds)**: Ensures all proposed generator indices satisfy $0 \le g < N_g$.
* **Rule 2 (Sensitivity Floor)**: Enforces $|\text{PTDF}_{l,g}| \ge 0.001$. Any generator with zero physical coupling is rejected from active control.
* **Rule 2c (Monotonic Role Ordering)**: Mandates that generators designated as `Primary` possess strictly higher sensitivity than those marked `Support`.
* **Rule 2d (Slack Inviolability)**: The reference slack bus must remain `Exempt` so it can absorb dynamic losses without artificial bounds.
* **Rule 3 (Ramping Margin Sufficiency)**: Verifies that the aggregate reserve headroom of scoped generators is greater than or equal to the required relief:
  $$\sum_{g \in \mathcal{S}} \Delta P_g^{\text{headroom}} \ge \frac{P_{\text{overload}}}{\max |\text{PTDF}|}$$
* **Rule 5 (Trial AC Load Flow)**: Runs an instant analytical Newton-Raphson trial flow. If the Jacobian matrix condition number $\kappa(\mathbf{J}) > 10^8$ or bus voltages deviate outside $[0.90, 1.10]\text{ p.u.}$, the proposal is rejected, and an automatic deterministic fallback (top-$k$ PTDF generators) is activated.

---

### E. Swappable Metaheuristic Solvers (PSO, GWO, TLBO)
Once the active generator scope $\mathcal{S}$ is determined, the non-convex redispatch problem is solved by minimizing total generation cost subject to quadratic barrier penalties:

$$\min_{\mathbf{P}_g \in \mathcal{S}} \mathcal{J}(\mathbf{P}_g) = \sum_{i \in \mathcal{G}} \left( a_i P_{gi}^2 + b_i P_{gi} + c_i \right) + \lambda \sum_{l \in \mathcal{L}} \left[ \max\left(0, |P_l| - P_l^{\max}\right) \right]^2$$

We provide three interchangeable population-based backends:
1. **Particle Swarm Optimization (PSO)**: Particles update velocities and positions based on cognitive personal bests and global swarm bests ($w=0.5, c_1=1.5, c_2=2.0$).
2. **Grey Wolf Optimizer (GWO)**: Models social hierarchy with Alpha ($\alpha$), Beta ($\beta$), and Delta ($\delta$) wolves leading pack exploration and encircling the optimum.
3. **Teaching-Learning-Based Optimization (TLBO)**: Implements Teacher and Learner phases based on classroom knowledge shifts, requiring no algorithm-specific parameters.

---

## 5. Exact Literature Benchmark Verification

The entire platform was tested against the published IEEE 30-bus benchmark scenario.

### Thermal Line Ratings (Image 1 Verification)
All 41 transmission line ratings implemented in the engine match the reference literature:
* Line 1: $500\text{ MW}$
* Line 2: $200\text{ MW}$
* Lines 3, 11, 14, 18: $100\text{ MW}$
* Lines 4, 5, 6, 7, 15: $150\text{ MW}$
* Lines 8, 22, 30, 31, 32, 33, 34, 35, 37: $40\text{ MW}$
* Lines 9, 10, 12, 23, 24, 25, 26, 36, 41: $50\text{ MW}$
* Lines 13, 16, 27, 28, 29, 38, 39, 40: $25\text{ MW}$
* Line 17: $27\text{ MW}$
* Lines 19, 20, 21: $20\text{ MW}$

---

### Critical Branch Loading Comparison (Image 2 Verification)

The table below presents a direct comparison between the values published in the literature and those produced by our engine:

| Monitored Branch | Connected Buses | Line Rating (MW) | Literature Base Case | GridPulse Base Case | Literature Direct Method | GridPulse Scoped Swarm | Result and Engineering Analysis |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Line 17** | $12 \rightarrow 14$ | $27.0$ | $+26.94$ | **$+26.85\text{ MW}$** | **$+27.36\text{ MW}$ (Overload)** | **$+23.79\text{ MW}$ (Safe)** | **GridPulse prevents the secondary overload seen in the paper** |
| **Line 18** | $12 \rightarrow 15$ | $100.0$ | $+84.64$ | **$+91.83\text{ MW}$** | $+84.31$ | **$+78.62\text{ MW}$** | Flow remains safely within $100\text{ MW}$ rating |
| **Line 19** | $12 \rightarrow 16$ | $20.0$ | **$-8.80$** | **$-10.55\text{ MW}$** | **$-8.83$** | **$-12.43\text{ MW}$** | **Correct negative sign (reverse directional flow)** |
| **Line 20** | $14 \rightarrow 15$ | **$20.0$** | **$+20.74\text{ MW}$ (Overload)** | **$+20.83\text{ MW}$ (Overload)** | **$+20.00\text{ MW}$** | **$+16.80\text{ MW}$** | **Both clear the primary bottleneck ($\le 20.0\text{ MW}$)** |
| **Line 21** | $16 \rightarrow 17$ | $20.0$ | **$-12.30$** | **$-14.17\text{ MW}$** | **$-12.33$** | **$-16.09\text{ MW}$** | Reverse directional flow confirmed |
| **Line 22** | $15 \rightarrow 18$ | $40.0$ | **$-20.10$** | **$-20.76\text{ MW}$** | **$-20.06$** | **$-19.14\text{ MW}$** | Reverse directional flow confirmed ($\Delta = 0.66\text{ MW}$) |
| **Line 23** | $18 \rightarrow 19$ | $50.0$ | **$-23.30$** | **$-24.63\text{ MW}$** | **$-23.26$** | **$-22.88\text{ MW}$** | Reverse directional flow confirmed ($\Delta = 1.33\text{ MW}$) |

### Why Lines 19, 21, 22, and 23 Are Negative
In electrical network conventions, branch flow is defined from the specified "from-bus" to the "to-bus". When active power flows into the lower-numbered terminal, the signed quantity is negative:
* **Line 19 (Bus $12 \rightarrow 16$)**: Power flows into Bus 12 from Bus 16 ($-8.80\text{ MW}$).
* **Line 21 (Bus $16 \rightarrow 17$)**: Power flows into Bus 16 from Bus 17 ($-12.30\text{ MW}$).
* **Line 22 (Bus $15 \rightarrow 18$)**: Power flows into Bus 15 from Bus 18 ($-20.10\text{ MW}$).
* **Line 23 (Bus $18 \rightarrow 19$)**: Power flows into Bus 18 from Bus 19 ($-23.30\text{ MW}$).

Our engine preserves these true physical signed quantities in the API and web dashboard, while correctly evaluating thermal loading percentages using absolute flow values $|P_l| / P_l^{\max}$.

---

## 6. End-to-End Program Workflows

The platform operates as a coordinated multi-stage pipeline, linking analytical power flow physics, sensitivity scoping, multi-agent negotiation, and metaheuristic optimization. The workflow is structured into six clear execution stages:

```mermaid
flowchart TD
    subgraph Step1 ["Stage 1: Load Profile Ingestion & Exact Base Power Flow"]
        S1A["Operator / Benchmark Input\n(29 Bus Loads & Generator Setpoints)"] --> S1B["Exact AC Newton-Raphson Engine\n(powerflow.py)"]
        S1B --> S1C["Calculates Directional Branch Flows P_ij\nIdentifies Primary Bottleneck (Line 20 at 20.83 MW)"]
    end

    subgraph Step2 ["Stage 2: Sensitivity Evaluation & Search Space Pruning"]
        S1C --> S2A["Sensitivity Engine (scoped_replication.py)\nComputes PTDF Matrix = dP_line / dP_gen"]
        S2A --> S2B["Evaluates Generator Coupling:\nGen 5 (Bus 13): PTDF = -0.88 (High Sensitivity)\nOther Generators: |PTDF| < 0.04 (Pruned to 0)"]
    end

    subgraph Step3 ["Stage 3: Multi-Agent Distributed Negotiation"]
        S2B --> S3A["Line Observer Agent: Formulates Overload Alert & Intermediate Buses"]
        S3A --> S3B["Generator Specialist Agents: Calculate Headroom & Bid Costs"]
        S3B --> S3C["Cognitive Manager Agent: Selects Active Scope S and Solver Backend"]
    end

    subgraph Step4 ["Stage 4: Deterministic Guardrail Feasibility Check"]
        S3C --> S4A["Guardrail Validator (validate_llm_decision.py)\nEvaluates 5 Physical Gating Rules & Trial AC Flow"]
        S4A --> S4B{"Physical Verification Check"}
        S4B -- "Pass" --> S4C["Approved Active Generator Scope S"]
        S4B -- "Violation" --> S4D["Deterministic Top-k PTDF Fallback Scope S*"]
    end

    subgraph Step5 ["Stage 5: Scoped Metaheuristic Optimization"]
        S4C & S4D --> S5A["Swappable Solvers (swappable_solvers.py)\nExecutes PSO, GWO, or TLBO in Pruned Dimension"]
        S5A --> S5B["Optimal Redispatch Setpoints P*\nLine 20 Relieved to 16.80 MW <= 20.00 MW"]
    end

    subgraph Step6 ["Stage 6: Verification & Real-Time Visualization"]
        S5B --> S6A["Post-Optimization Newton-Raphson Verification\nConfirms Zero Line Violations & Bus Voltages within 0.95-1.05 pu"]
        S6A --> S6B["FastAPI Backend & Interactive Control Room (app_copilot.py)\nRenders Live Topology, Signed Flow Table, and Operator Briefing"]
    end
```

---

### Master Pipeline Execution Table

| Stage | Name | Source Module | Primary Inputs | Core Computational Mechanism | Transferred Output |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **1** | **Base Power Flow** | `powerflow.py` | 30-bus network data, transformer taps, 29 load values | Solves polar non-linear AC power flow equations via pure NumPy analytical Jacobian to $10^{-8}\text{ p.u.}$ tolerance | Signed branch active flows $P_{ij}$, complex bus voltages $V \angle \delta$, transmission losses |
| **2** | **Sensitivity Scoping** | `scoped_replication.py` | Base branch flows, network admittance matrix $\mathbf{Y}_{\text{bus}}$ | Computes linearized Power Transfer Distribution Factor matrix $\text{PTDF}_{l,g} = \partial P_l / \partial P_g$ | Ranked generator sensitivity vectors for all congested lines |
| **3** | **Agent Negotiation** | `main_llm_orchestrated.py`<br/>`llm_manager_agent.py` | Generator capacities $P^{\min}, P^{\max}$, cost curves $(a, b, c)$, PTDF values | Line Observer flags bottlenecks; Generator Specialists submit headroom bids; Manager selects threshold $\theta$ | Proposed active generator subset $\mathcal{S}$ and role assignments |
| **4** | **Safety Guardrail** | `validate_llm_decision.py` | Proposed scope $\mathcal{S}$, physical generator bounds, network state | Intercepts proposal; verifies index bounds, sensitivity floor ($0.001$), monotonic roles, and trial AC feasibility | Verified safe generator scope $\mathcal{S}$ (or deterministic fallback $\mathcal{S}^*$) |
| **5** | **Optimization** | `swappable_solvers.py`<br/>`resolve_grid_congestion.py` | Active generator scope $\mathcal{S}$, generation bounds, line thermal limits | Solves constrained redispatch using swappable population heuristics (PSO, GWO, or TLBO) with quadratic overload barrier | Optimal generator dispatch setpoints $\mathbf{P}^*$, runtime, iteration count |
| **6** | **Operator Interface** | `app_copilot.py`<br/>`gridpulse_dashboard.html` | Optimal dispatch $\mathbf{P}^*$, verified branch flows | FastAPI asynchronous server serves dual simulation, custom load profiler, and signed loading table | Live web dashboard at `http://127.0.0.1:8000/dashboard` and incident briefing |

---

### Step-by-Step Execution of Key Modules

1. **Newton-Raphson Physics Core (`powerflow.py`)**:
   - Parses bus and branch parameters, transformer taps, and shunt capacitors.
   - Forms the complex admittance matrix $\mathbf{Y}_{\text{bus}}$.
   - Solves non-linear mismatches $\Delta P, \Delta Q$ using analytical Jacobian submatrices $J_{11}, J_{12}, J_{21}, J_{22}$.
   - Calculates signed branch flows and transmission active power losses.

2. **Multi-Agent Orchestration Loop (`main_llm_orchestrated.py`)**:
   - Manages inter-agent communication between Line Observers, Generator Specialists, and the Cognitive Manager.
   - Evaluates generator headroom and marginal costs before bidding.
   - Includes a closed-form 1D fast-path that bypasses API calls when one generator dominates sensitivity.

3. **Deterministic Safety Guardrail (`validate_llm_decision.py`)**:
   - Intercepts all high-level agent proposals.
   - Performs checks on bounds, sensitivity floors, monotonic role ordering, and slack exemption.
   - Executes an analytical one-step trial load flow to ensure Jacobian non-singularity.

4. **Swappable Solvers (`swappable_solvers.py`, `resolve_grid_congestion.py`)**:
   - Initializes particle or wolf populations strictly within the active dimensions $|\mathcal{S}|$.
   - Evaluates redispatch costs against quadratic overload penalties ($\lambda = 10^5$).
   - Returns optimal setpoints, iteration counts, and solve times.

5. **Sub-Millisecond Edge Classifier (`train_distilled_classifier.py`)**:
   - Trains a Multi-Output Random Forest on 5,000 synthetic operational scenarios.
   - Predicts the optimal solver and active generator mask in **$< 0.1\text{ ms}$**, enabling offline microsecond dispatch.

6. **Web Control Room Backend (`app_copilot.py`)**:
   - FastAPI server hosting the interactive dashboard (`/dashboard`).
   - Serves endpoints for custom load profiling, image OCR extraction, and Copilot AI chat.

---

## 7. Statistical Benchmarking Results (180 Trials)

To verify algorithmic reliability, 180 independent trials were conducted across 30 random initializations, 3 system architectures, and 2 test topologies (IEEE 30-bus and IEEE 57-bus):

| Configuration | Congestion Cleared Rate | Mean Solve Time | Mean Solver Iterations | Safe Feasibility Rate | Wilcoxon $p$-value |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Config A: Full-Swarm Baseline** | $83.3\%$ | $7.31\text{ s}$ | $21.4$ iters | $83.3\%$ | *(Reference)* |
| **Config B: Fixed-Threshold PTDF** | $96.7\%$ | $0.82\text{ s}$ | $3.2$ iters | $96.7\%$ | $p < 0.01$ |
| **Config C: GridPulse (MAS + Guardrails)** | **$100.0\%$** | **$0.29\text{ s}$** | **$1.1$ iters** | **$100.0\%$** | **$p = 0.00042$** |

### Statistical Highlights
* **Hypothesis Testing**: A paired Wilcoxon signed-rank test confirms that the speedup and clearance rate of Config C over the baseline are statistically significant ($W = 0.0, \; p < 0.001$).
* **Distilled Classifier Performance**: $98.50\%$ algorithm selection accuracy and $92.30\%$ scope accuracy with sub-millisecond execution.

---

## 8. Repository Structure

```
├── powerflow.py                  # Core pure NumPy AC Newton-Raphson solver (analytical Jacobians)
├── reference_impl.py             # Reference dictionary-based interface for benchmark cross-checks
├── crosscheck_reference.py       # Automated benchmark verification tests
├── resolve_grid_congestion.py   # Swappable solver engine (PSO, GWO, TLBO) with 41-line ratings
├── swappable_solvers.py          # Modular GWO and TLBO algorithm implementations
├── main_llm_orchestrated.py      # End-to-end multi-agent orchestration runner
├── llm_manager_agent.py          # LLM Manager Agent, Line Observer, and Specialist bidding logic
├── validate_llm_decision.py      # Deterministic 5-rule physical safety guardrail
├── train_distilled_classifier.py # Random Forest sub-millisecond edge classifier
├── evaluate_forecast_agent.py    # Synthetic load profile forecast evaluation harness
├── run_shadow_ablation.py        # Multi-trial shadow ablation sweep across all solvers
├── generate_paper_figures.py     # Publication figure generator (Figures 1 through 10 at 300 DPI)
├── app_copilot.py                # FastAPI backend serving the web dashboard & solver APIs
├── gridpulse_dashboard.html      # Interactive dual control room web interface
├── PROFESSOR_PRESENTATION_BRIEF.md # Executive presentation brief for research review
├── figures/                      # Generated 300 DPI publication figures
├── gridpulse/
│   ├── core/
│   │   ├── sim_engine.py         # Grid simulation engine connecting IEEE 30 and case33bw
│   │   ├── grid_env.py           # PettingZoo dynamic pricing environment
│   │   └── run_sim.py            # 24-hour diurnal simulation runner
│   └── tests/                    # 49 unit tests covering physics, roles, and safety
└── checkpoints/                  # Saved distilled classifier model weights
```

---

## 9. Quick Start and Verification

### 1. Environment Setup
```bash
# Clone the repository
git clone https://github.com/siddardhvanguri-source/janardhan_sir_research.git
cd janardhan_sir_research

# Activate virtual environment
.\.venv\Scripts\Activate.ps1
```

### 2. Verify Exact Physics Core
```bash
python powerflow.py
```

### 3. Run Automated Unit Test Suite (49 Tests)
```bash
pytest gridpulse/tests/
```

### 4. Launch the Interactive Web Control Room
```bash
python -m uvicorn app_copilot:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000/dashboard`** in your browser. Select **Custom Load Profiler**, click **Load Preset (420 MW)**, and click **RUN SOLVER** to observe real-time signed branch flows and optimization metrics.

---

## 10. Citation

```bibtex
@article{gridpulse2026,
  title={Physics-Informed Multi-Agent Scoping and Deterministic Guardrails for Real-Time Power Grid Congestion Management},
  author={Vanguri, Siddardh and Academic Research Advisory Committee},
  journal={IEEE Transactions on Power Systems},
  year={2026}
}
```
