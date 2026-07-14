# MAS-PSO Grid Congestion Management

This repository contains an agentic, sensitivity-scoped Particle Swarm Optimization (PSO) framework for power system congestion management. It replicates and extends the Multi-Agent System (MAS) formulation from Varghese et al. (2025).

---

## 1. Project Directory Structure
* **`baseline_replication.py`**: Runs full-swarm PSO over all generators on the IEEE 30-bus grid.
* **`scoped_replication.py`**: Runs PTDF sensitivity-scoped PSO (dim reduction) on the primary congested line.
* **`llm/`**: Contains the agent LLM client backend with automatic **NVIDIA Nemotron NIM fallback** support and token logging.
* **`llm_manager_agent.py`**: Defines the `LLMManagerAgent` and worker agents (Line, Forecast, DER, Storage, Compliance).
* **`validate_llm_decision.py`**: Deterministic physical safety validator (Loop 5 guardrail) running O(1) feasibility checks.
* **`main_llm_orchestrated.py`**: End-to-end orchestrator of the agentic re-dispatch loop.
* **`compare_results.py`**: Compares baseline vs scoped PSO on both IEEE 30-bus and 57-bus networks.
* **`evaluate_forecast_agent.py`**: Measures predictive flagging accuracy of the `ForecastAgent`.
* **`gridpulse_dashboard.html`**: Interactive control room browser visualizer (IEEE 30-bus simulation).
* **`ARCHITECTURE.md`**: In-depth description of files, dependencies, mathematical models, and traces.
* **`PAPER_MATERIAL.md`**: Curated extraction of results, gaps, and statistics for writing the paper.

---

## 2. Setup & Installation

### Prerequisites
- Python 3.10+
- A virtual environment (`.venv`) with dependencies installed.

```bash
# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
```

### Environment Configuration
Copy `.env.example` to `.env` and populate your API keys:
```env
GEMINI_API_KEY=your-gemini-api-key-here
NVIDIA_API_KEY=your-nvidia-api-key-here
LLM_MODE=ambiguous_only
```
*Note: Setting `GEMINI_API_KEY=mock` enables offline development mode, bypasses API calls, and queries local canned responses.*

---

## 3. Running Simulations and Comparisons

To run a head-to-head baseline vs scoped comparison and output the performance plots (`comparison_30bus.png` and `comparison_57bus.png`), execute:
```bash
python compare_results.py
```

To run the end-to-end agent-guided and LLM-orchestrated re-dispatch loop:
```bash
python main_llm_orchestrated.py
```

To evaluate the predictive performance of the Forecast Agent:
```bash
python evaluate_forecast_agent.py
```
