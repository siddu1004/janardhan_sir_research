# System Architecture and Codebase Documentation

This document describes the design, relationships, mathematical foundations, and end-to-end execution flow of the Multi-Agent System (MAS) and Particle Swarm Optimization (PSO) congestion management platform.

---

## 1. File-by-File Technical Specification

### `baseline_replication.py`
* **What it does**: Implements the baseline congestion management method described in Varghese et al. (2025). It runs a full-swarm PSO over all available PV generators on the IEEE 30-bus grid to resolve congestion on a specific line without any dimensionality reduction (scoping).
* **Dependencies**: 
  - `pandapower` (grid physics solver & load flows)
  - `pyswarms.single.GlobalBestPSO` (optimization backend)
  - `config/env.py` (configuration parameters)
* **Mathematical Formulas**:
  - **Generation Cost (Objective term)**: $C(P_i) = a_i P_i^2 + b_i P_i + c_i$ (Paper Eq. 1)
  - **Thermal Penalty**: $\text{Penalty} = \lambda \sum_{j} (\max(0, |F_j| - F_j^{\max}))^2$
  - **ATC (Available Transfer Capability)**: $ATC_j = F_j^{\max} - |F_j|$
* **Deviations**:
  - **Squared Penalty**: Uses a squared overload penalty ($\sum (\Delta F)^2$) instead of a linear penalty ($\sum \Delta F$) to penalize large thermal violations quadratically.
  - **Early Stopping**: Terminates optimization when the cost does not improve by more than $0.02 $/h for 3 steps, which was not documented in the paper but prevents idle iterations.
* **Limitations/TODOs**:
  - Hardcoded for `case30` with fixed generator bounds.
  - Cannot scale to case57 due to search dimension explosion.

---

### `scoped_replication.py`
* **What it does**: Implements a heuristic PTDF-scoped version of the PSO. Instead of optimizing all generators, it uses numerical Power Transfer Distribution Factors (PTDF) to prune the optimization scope to only generators with high sensitivity to the congested line.
* **Dependencies**: 
  - `pandapower`, `pyswarms`
  - `config/env.py`
* **Mathematical Formulas**:
  - **Numerical PTDF**: $M_{l, g} = \frac{F_l(P_g + \Delta P) - F_l(P_g)}{\Delta P}$
  - **Subspace PSO**: Restricts the search space to a subset $S \subset G$ where $\frac{|M_{l, g}|}{\max_k |M_{l, k}|} \ge \theta$ (Threshold $\theta = 0.3$).
* **Deviations**:
  - Uses numerical finite differences ($\Delta P = 5$ MW) to calculate PTDF sensitivities rather than analytical Jacobian-based sensitivity matrices, ensuring compatibility with nonlinear AC power flow.
* **Limitations/TODOs**:
  - Scopes only against the **single primary congested line** by default, leading to failures on case57 where multiple secondary lines overload.

---

### `llm_manager_agent.py`
* **What it does**: Implements the Multi-Agent System (MAS) orchestrating layer. Defines the central coordinator `LLMManagerAgent` and five specialist worker agents (`LineAgent`, `ForecastAgent`, `DERAgent`, `StorageAgent`, `ComplianceAgent`) that communicate via structured prompt payloads to coordinate scoping.
* **Dependencies**:
  - `llm/client.py` (LLM communication gateway)
  - `config/env.py`
* **Mathematical Formulas**:
  - Implements **Union Scoping**: The LLM forms the active agent scope by selecting agents that satisfy $g \in \{g \mid \exists l \in L_{\text{congested}} \text{ s.t. } \frac{|M_{l, g}|}{\max_k |M_{k}|} \ge \theta\}$.
* **Deviations**:
  - Leverages generative AI (Gemini/Nemotron) to dynamically adjust optimizer hyperparameters ($\lambda$, threshold $\theta$, and algorithm choice) based on natural language reasoning.
* **Limitations/TODOs**:
  - Relies on structured JSON response constraints; prompt structure changes can break parsers if schema validation is bypassed.

---

### `main_llm_orchestrated.py`
* **What it does**: The main orchestrator script executing the end-to-end agentic dispatch loop. It sets up the grid, runs power flow, calls `llm_manager_agent.py` to scope, validates the decision via `validate_llm_decision.py`, runs the scoped PSO, and logs results.
* **Dependencies**:
  - `pandapower`
  - `llm_manager_agent.py`
  - `validate_llm_decision.py`
  - `config/env.py`
* **Mathematical Formulas**:
  - **Warm-start PSO Seeding**: Seeds 20% of the initial PSO particles in a normal distribution centered on the Worker Agents' proposed adjustments ($\mu = P_{\text{base}} + \Delta P_{\text{bid}}$) to accelerate optimization convergence.
* **Deviations**:
  - Dynamically prunes the PTDF matrix sent to the LLM to only include columns for congested lines, cutting prompt token overhead by 75%.
* **Limitations/TODOs**:
  - Logging is serial and synchronous, blocking between time steps.

---

### `validate_llm_decision.py`
* **What it does**: Implements a deterministic physical safety gate that validates the LLM Manager's proposed generator scope and penalty weight parameters prior to PSO execution.
* **Dependencies**:
  - `pandapower`
* **Mathematical Formulas / Rules**:
  - **Rule 1**: Reject empty scopes.
  - **Rule 2**: Reject invalid generator IDs.
  - **Rule 3**: Reject if the generator with the maximum absolute PTDF sensitivity to the primary congested line is excluded.
  - **Rule 4 (Newton-Raphson Feasibility)**: Computes a fast deterministic O(1) power flow step using PTDF sensitivity linear approximation to check if the scope is physically capable of resolving the congestion.
* **Deviations**:
  - Replaced the slow 50-iteration PSO dry-run validation (originally planned) with the O(1) linear PTDF feasibility check, reducing validation overhead from ~50s to <0.5s (99% reduction).
* **Limitations/TODOs**:
  - Linear PTDF feasibility check does not account for reactive power limits (Q-bounds).

---

### `compare_results.py`
* **What it does**: Runs head-to-head performance comparisons between the baseline and scoped PSO configurations on both `case30` and `case57` grids and saves comparative plots (`comparison_30bus.png` and `comparison_57bus.png`).
* **Dependencies**:
  - `pandapower`, `pyswarms`
  - `matplotlib` (graphing library)
* **Mathematical Formulas**:
  - **ATC Improvement**: $\text{Improvement \%} = \frac{ATC_{\text{after}} - ATC_{\text{before}}}{F^{\max}} \times 100\%$
* **Deviations**:
  - Implements **Early Stopping** in the core PSO loops.
* **Limitations/TODOs**:
  - Single-seed evaluation; does not run multi-trial monte-carlo statistical tests natively.

---

### `evaluate_forecast_agent.py`
* **What it does**: Evaluates the predictive accuracy (Precision, Recall, F1-score) of the `ForecastAgent` across synthetic grid demand profiles.
* **Dependencies**:
  - `numpy`, `sklearn.metrics`
* **Mathematical Formulas**:
  - $F_1 = 2 \times \frac{\text{Precision} \times \text{Recall}}{\text{Precision} + \text{Recall}}$
* **Limitations/TODOs**:
  - Uses static synthetic demand curves rather than live time-series forecasting models (GNNs/LSTMs).

---

### `gridpulse_dashboard.html`
* **What it does**: Provides an interactive browser control room visualizer demonstrating the performance differences between Config A (Baseline Full-Swarm) and Config C (PTDF-Scoped LLM-Orchestrated) on the IEEE 30-bus grid.
* **Dependencies**:
  - Embedded CSS & Javascript logic.
* **Mathematical Formulas**:
  - Re-dispatch engine mimics active power flows on Buses 1, 2, 11, 12, 13, 22, 23, 27 and Line 16.
* **Limitations/TODOs**:
  - Client-side physics approximations are simplified to keep animations fluid in real-time.

---

### `swappable_solvers.py`
* **What it does**: Implements Grey Wolf Optimizer (GWO) and Teaching-Learning-Based Optimization (TLBO) as drop-in swappable alternative solver backends to PySwarms PSO, sharing the same optimization interface.
* **Dependencies**:
  - `pandapower`
  - `numpy`

---

### `train_mappo.py`
* **What it does**: Implements shared-policy Actor-Critic MAPPO (Multi-Agent PPO) training on a cooperative dynamic tariff-setting PettingZoo environment, featuring standard deviation clamping and reward scaling to prevent numeric instability.
* **Dependencies**:
  - `torch` (PyTorch)
  - `pettingzoo`
  - `gridpulse.core.grid_env`

---

### `train_distilled_classifier.py`
* **What it does**: Trains a distilled random forest classifier mapping grid states directly to recommended algorithms and scopes, bypassing expensive LLM Manager coordinator calls for a 95.7% latency reduction.
* **Dependencies**:
  - `scikit-learn`

---

### `app_copilot.py`
* **What it does**: Implements the FastAPI Grid Copilot API server, providing incident logging, unsafe direct LLM controller comparison, Hindi and Telugu dynamic pricing notifications, and query reasoning.
* **Dependencies**:
  - `fastapi`, `uvicorn`

---

## 2. End-to-End Pipeline Execution Trace

The trace of a single grid congestion event proceeds through the pipeline as follows:

```mermaid
graph TD
    A[Grid Demand Surge] --> B[main_llm_orchestrated.py: Load case / Run base power flow]
    B --> C[main_llm_orchestrated.py: Detect congestion / Compute numerical PTDF]
    C --> D[llm_manager_agent.py: Workers check status & submit bids]
    D --> E[llm_manager_agent.py: Manager decides scope & penalty weight]
    E --> F[validate_llm_decision.py: Deterministic physical safety gate checks feasibility]
    F -- Approved --> G[main_llm_orchestrated.py: Run scoped warm-started PSO with Early Stopping]
    F -- Rejected --> H[main_llm_orchestrated.py: Fall back to deterministic PTDF threshold scope]
    H --> G
    G --> I[main_llm_orchestrated.py: Execute final AC load flow & log results]
```

1. **Grid Physics Trigger**: A simulated load spike or renewable drop occurs. [`main_llm_orchestrated.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/main_llm_orchestrated.py) runs an initial AC Newton-Raphson power flow on the grid base case and detects line loading exceeding `LINE_LIMIT_MW` (30 MW).
2. **Sensitivity Calculation**: [`main_llm_orchestrated.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/main_llm_orchestrated.py) runs finite differences on all generators, incrementing output by +5 MW, solving load flows, and populating the numerical PTDF matrix column-by-column.
3. **Agent Bid Coordination**: The `LLMManagerAgent` instantiates worker agents for active buses. The `LineAgent` reports overload percentages, and the `ComplianceAgent` checks generator ramp/operating bounds. Worker agents submit proposed MW bids to the manager.
4. **LLM Scoping Decision**: The LLM Manager processes the summarized PTDF sensitivity matrix (pruned to congested lines only) and the workers' bids. It outputs a `ManagerDecision` JSON payload containing the proposed generator active scope, penalty weight, and operator reasoning.
5. **Safety Gate Validation**: [`validate_llm_decision.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/validate_llm_decision.py) intercepts the LLM output and executes 4 physical guardrail checks. If a check fails, it forces a fallback to the offline deterministic PTDF-threshold scope.
6. **PSO Optimization**: [`main_llm_orchestrated.py`](file:///c:/Users/saisi/OneDrive/Desktop/janardhan_sir_grid_pricing_agent_reserch/main_llm_orchestrated.py) runs PSO on the active generator subset, initializing 20% of particles around the workers' proposed bids. Early stopping terminates the solver immediately once cost convergence criteria are met.
7. **Execution & Reporting**: The final dispatch is updated in the pandapower network, a final AC verification load flow is executed, and logs are saved.
