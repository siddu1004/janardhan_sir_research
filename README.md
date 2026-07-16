# MAS-PSO Grid Congestion Management Platform

This repository implements a Multi-Agent System (MAS) coordinated with Particle Swarm Optimization (PSO) and cooperative Deep Reinforcement Learning (MAPPO) for real-time thermal congestion management on electrical transmission grids. It replicates and extends the state-of-the-art formulations described in Varghese et al. (2025).

---

## 1. Project Overview & Multi-Agent Architecture

Electrical grids are governed by non-linear physical constraints (AC power flows) where generator outputs must be dynamically adjusted to keep line loadings within thermal limits. This platform models this coordination problem as a 5-layer Multi-Agent hierarchy:

```
┌────────────────────────────────────────────────────────┐
│             Layer 1: Cognitive Orchestrator            │
│                 [LLM Manager Agent]                    │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│             Layer 2: Specialist Observers              │
│          [Line Agent]  <--->  [Forecast Agent]         │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│             Layer 3: Localized Pricing Workers         │
│          [MAPPO Workers (Dynamic Pricing Agents)]      │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│             Layer 4: Hard Safety Guardrail             │
│                 [Compliance Agent]                     │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│             Layer 5: Unconditional Failsafe            │
│                 [Fail-safe OPF Solver]                 │
└────────────────────────────────────────────────────────┘
```

*   **Layer 1: LLM Manager Agent (`llm_manager_agent.py`)**
    The cognitive core. Evaluates global grid conditions, selects the optimization algorithm, determines the sensitivity threshold ($\theta$), and computes deterministic, severity-scaled agent roles.
*   **Layer 2: Specialist Observers (`llm_manager_agent.py`, `evaluate_forecast_agent.py`)**
    *   **Line Agent**: Monitors branch currents, computes local overloads, and generates incident reports.
    *   **Forecast Agent**: Predicts future bus load profiles to identify potential congestion before it occurs.
*   **Layer 3: Pricing Workers (`grid_env.py`, `train_mappo.py`)**
    Cooperative Multi-Agent Proximal Policy Optimization (MAPPO) workers. Each generator is assigned a local pricing worker that dynamically adjusts local tariffs to drive congestion clearance cooperatively.
*   **Layer 4: Hard Safety Guardrail (`llm_manager_agent.py`)**
    Enforces regulatory constraints (e.g., capping dynamic tariffs at the Indian regulatory limit of 1.2x base price) and validates bounds.
*   **Layer 5: Fail-safe OPF (`validate_llm_decision.py`, `app_copilot.py`)**
    The ultimate safety check. Evaluates decisions using a fast, deterministic Newton-Raphson AC power flow check (Rule 5). If the optimization fails to converge within physical limits, it triggers fallback load-shedding or full-swarm OPF to prevent grid collapse.

---

## 2. Core Mathematical Formulations

The system merges grid physics with heuristic optimization and reinforcement learning:

### A. Power Injection & Mismatch (AC Newton-Raphson)
Power injections at bus $i$ are solved iteratively using the polar form of AC power flow equations:
$$P_i = \sum_{k} |V_i||V_k|(G_{ik} \cos \delta_{ik} + B_{ik} \sin \delta_{ik})$$
$$Q_i = \sum_{k} |V_i||V_k|(G_{ik} \sin \delta_{ik} - B_{ik} \cos \delta_{ik})$$
Where $\delta_{ik} = \delta_i - \delta_k$, and $Y_{ik} = G_{ik} + jB_{ik}$ represents the bus admittance matrix elements. The Jacobian-based mismatch $\begin{bmatrix} \Delta P \\ \Delta Q \end{bmatrix} = J \begin{bmatrix} \Delta \delta \\ \Delta |V| \end{bmatrix}$ is solved to $10^{-6}$ tolerance.

### B. Sensitivity-Based Scoping (Numerical PTDF)
Rather than optimizing all generators (which scales poorly to larger grids), we prune the optimization dimension to high-sensitivity generators using numerical Power Transfer Distribution Factors (PTDF):
$$M_{l, g} = \frac{F_l(P_g + \Delta P) - F_l(P_g)}{\Delta P}$$
Generators are selected for the active optimization scope if they exceed a sensitivity threshold $\theta$:
$$S = \left\{ g \ \middle|\ \exists l \in L_{\text{congested}} \text{ s.t. } \frac{|M_{l, g}|}{\max_k |M_{l, k}|} \ge \theta \right\}$$

### C. Severity-Scaled Primary Role Assignment
Within the active scope, generators are ranked by their physical capacity to reduce overload:
$$\text{Score}_g = |M_{l, g}| \times P_g$$
Primary roles are assigned to the top-$k$ generators, where $k$ scales with event severity (number of overloaded lines) up to a ceiling representing half the scoped team:
$$k = \min\left(n_{\text{congested\_lines}}, \max\left(1, \frac{|S|}{2}\right)\right)$$
All remaining generators in $S$ are designated as `Support`.

### D. Objective Function (Generation Cost & Overload Penalties)
$$\min_{P} \sum_{g \in S} \left( a_g P_g^2 + b_g P_g + c_g \right) + \lambda \sum_{l} \left( \max\left(0, |F_l| - F_l^{\max}\right) \right)^2$$
Where $\lambda$ represents the congestion penalty factor (default: $20.0$).

---

## 3. Technology Stack & Frameworks

*   **Grid Simulation & Physics Backend**: `pandapower` (leveraging PyPower under the hood for power flows, admittance matrix construction, and Newton-Raphson solvers).
*   **Optimization Solvers**: `pyswarms` (Particle Swarm Optimization) and custom state-of-the-art heuristic backends (Grey Wolf Optimizer `GWO` and Teaching-Learning-Based Optimization `TLBO` in `swappable_solvers.py`).
*   **Reinforcement Learning**: PyTorch implementation of MAPPO (Multi-Agent PPO) for training cooperative dynamic pricing policies.
*   **Web Framework**: `FastAPI` (backend service API) & `Uvicorn` (ASGI web server).
*   **Machine Learning**: `scikit-learn` for training a distilled RandomForest classifier that bypasses LLM latency.
*   **Generative AI Orchestration**: Google Gemini 2.5 Flash and NVIDIA NIM (Nemotron-70B) with automatic failover fallback capabilities.
*   **Control Room Dashboard**: HTML5, Vanilla CSS Grid, and custom SVG animations displaying interactive grid topologies, active scopes, and KPIs in real time.

---

## 4. Repository Directory Index

*   **`llm/`**: LLM API wrappers (`client.py`) supporting automatic fallback mechanisms between Gemini and NVIDIA Nemotron APIs, caching, and token logs.
*   **`gridpulse/`**: Core library files.
    *   `tests/`: Unit test suite (elasticity, validators, physics, and role assignments).
*   **`llm_manager_agent.py`**: Implementation of the orchestrator agent, worker agents, and the deterministic role assignment method.
*   **`validate_llm_decision.py`**: Implements the 6 physical rules (Math Filter) and Newton-Raphson safety gate.
*   **`main_llm_orchestrated.py`**: Runs the live, coordinated multi-agent re-dispatch simulation loops.
*   **`app_copilot.py`**: Web API server exposing solvers, custom load analyzers, and OCR image-to-grid ingestion endpoints.
*   **`gridpulse_dashboard.html`**: Browser control room dashboard.
*   **`swappable_solvers.py`**: High-performance implementations of PSO, GWO, and TLBO.
*   **`train_mappo.py`**: Training pipeline for cooperative multi-agent pricing workers.
*   **`grid_env.py`**: Custom PettingZoo ParallelEnv wrapping the power system.
*   **`train_distilled_classifier.py`**: Trains the RandomForest model to bypass LLM inference overhead.
*   **`compare_results.py`**: Performs baseline vs scoped comparison runs and logs stats.
*   **`scoped_replication.py`**: Implements PTDF-based scope reduction PSO.
*   **`baseline_replication.py`**: Implements baseline full-swarm PSO.
*   **`ARCHITECTURE.md`**: Complete file relationships and mathematical details.
*   **`STATUS.md`**: Current verified contribution checklist.
*   **`PAPER_MATERIAL.md`**: Extracted results, tables, and latex summaries.

---

## 5. Installation & Setup

### A. Clone and Prepare Environment
```powershell
# Clone repo
git clone https://github.com/siddardhvanguri-source/janardhan_sir_research.git
cd janardhan_sir_research

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
```

### B. Configure Environment Variables
Create a `.env` file in the root directory:
```env
GEMINI_API_KEY=your_gemini_api_key_here
NVIDIA_API_KEY=your_nvidia_api_key_here
LLM_MODE=ambiguous_only
```
*Note: Setting `GEMINI_API_KEY=mock` runs the agents in offline mock mode using verified canned decision templates.*

---

## 6. Running Simulations & Verifications

### A. Launch the Live Control Room Dashboard
```powershell
# Start the FastAPI server
.venv\Scripts\python -m uvicorn app_copilot:app --host 127.0.0.1 --port 8000
```
Open [http://127.0.0.1:8000/dashboard](http://127.0.0.1:8000/dashboard) in your browser. Here you can run live simulations, toggle algorithms (PSO/GWO/TLBO), and input custom loads or upload line images for OCR extraction.

### B. Execute Head-to-Head Solver Comparisons
```powershell
.venv\Scripts\python compare_results.py
```

### C. Run the Pytest Verification Suite
```powershell
.venv\Scripts\pytest gridpulse\tests\ -v --tb=short
```

---

## 7. Key Research Findings

1.  **Newton-Raphson Speedups**: Integrating the mid-point NR validation step (Rule 5) inside the validator reduced the validation time of LLM decisions by **99%** compared to traditional 50-iteration PSO dry-runs.
2.  **Scoping Efficiency**: Pruning active optimization dimensions from $N \rightarrow K$ (based on PTDF thresholds) concentrates the PSO particles on highest-impact variables, yielding a **2x optimization speedup** and avoiding localized trapping.
3.  **Union-Scoping Collapse**: Against the high-severity Case57 grid (16 simultaneous overloads), both full-scope and scoped PSO fail to fully clear the congestion. Because all generators have high sensitivity to at least one of the many congested lines, the active scope expands to include the entire grid. This union-scoping collapse confirms that scoping alone is not sufficient under high grid stress; cooperative multi-agent policies (MAPPO) are required to maintain stability.
