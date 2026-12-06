# Immune-K: 5-Level Bio-Inspired & Online-Learning AI Architecture for Real-Time Power-Grid Congestion Management

> **Branch:** `hsb-congestion-management` (Full **Immune-K** 5-level AI solver, SQLite vault, online learning, Kalman–Markov consciousness & 22-endpoint Multi-LLM integration inside [`immune_k_congestion/`](immune_k_congestion/README.md) — see branch [`main`](../../tree/main) for the earlier Saadat/Pandapower baseline.)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![IEEE 30 & 57 Bus](https://img.shields.io/badge/IEEE%20Grids-30--Bus%20%7C%2057--Bus-0f766e)](immune_k_congestion/case30_pypower.py)
[![AC Newton-Raphson](https://img.shields.io/badge/Physics-Full%20AC--NR%20%2B%20Q--Limits-1d4ed8)](immune_k_congestion/loadflow_nr.py)
[![SQLite WAL](https://img.shields.io/badge/Memory%20DB-SQLite%20WAL%20(7%20Tables)-4b5563)](immune_k_congestion/lymph_node_server.py)
[![Tests](https://img.shields.io/badge/Tests-8%2F8%20Passing-16a34a)](immune_k_congestion/test_immune_k_suite.py)

> **What happens when an electrical grid borrows the defense loop of the human immune system, the pheromone trails of queen ants, Kalman–Markov foresight, online least-squares learning, and a purpose-bound autonomous consciousness?**

**Immune-K** is a sub-20 ms real-time AC Optimal Power Flow (AC-OPF) and predictive congestion-management engine that **solves steady-state congestion in 4 exact AC power-flow calls**, **learns generalized dispatch policies online**, **prevents dynamic ramp overloads before they occur**, and **rescues emergency N-1 / voltage-collapse crises** where classical SQP, PSO, and Genetic Algorithms fail.

### Headline Wins Over Literature & Standard Baselines

| Benchmark Metric | Literature Paper PSO *(Varghese et al., 2025)* / Baselines | **`Immune-K`** (Ours) | Margin |
|---|---|---|---|
| **IEEE 30-Bus S1 Speed & Calls** | `1,301` AC-NR evals (`1,119.4 ms`) | **`4.0` AC-NR evals (`18.1 ms` mean)** | **`325x` fewer NR calls · `61x` faster** |
| **Dynamic Ramp Prevention (`S10`)** | `12.274 MW` overload (Reactive SLSQP) | **`0.335 MW` overload (6 preemptions)** | **`97.3%` overload reduction** |
| **Online Generalization (`S11`)** | No cross-episode learning (`cold` every run) | **`14.920 MW → 2.622 MW` MAE** (`12/12` feas) | **`82.4%` error drop (`<0.1 ms` inference)** |
| **Emergency Survival (`S2, S5, S6`)** | Paper PSO, SLSQP, PSO, GA **ALL Fail** (`Vmin = 0.830 pu`) | **`100%` Feasible** (`0.000` over, $V_{\min}=\text{0.9599 pu}$) | **Only surviving solver** |
| **Valve-Point + POZ (`S7`)** | `$840.64/hr` (`PSO`), `$844.05` (`GA`), `$860.54` (`SLSQP`) | **`$825.61/hr`** (`135` evals, `66.1 ms`) | **`$15.03/hr` cheaper & `4.8x` faster** |

---

## Tech Stack, Languages & Engineering Foundations

**Immune-K** runs on standard CPUs with **zero heavy deep-learning framework bloat** (no PyTorch or CUDA needed in the real-time loop):

| Layer | Language / Tooling | Purpose in `Immune-K` | Key File(s) |
|---|---|---|---|
| **Core Language** | **Python 3.10+** | Type-annotated dataclasses, modular multi-agent actors, unit test suite | `immune_k_congestion/*.py` |
| **Linear Algebra & Physics** | **NumPy** | Vectorized $O(N^2)$ AC Newton-Raphson Jacobian builder, PV→PQ Q-limit enforcement, $J\Delta x = \text{RHS}$ sensitivity solves, Kalman matrices, Sherman-Morrison RLS updates | [loadflow_nr.py](immune_k_congestion/loadflow_nr.py), [learning_layer.py](immune_k_congestion/learning_layer.py) |
| **Convex & Non-Linear Opt.** | **SciPy** (`linprog` HiGHS, `minimize` SLSQP) | Bounded fast innate LP (`NeutrophilCell`), Trust-Region Surrogate-QP, and fair `SLSQP-OPF` yardstick | [immune_cells.py](immune_k_congestion/immune_cells.py), [baselines.py](immune_k_congestion/baselines.py) |
| **Persistent Database** | **SQLite 3** (`PRAGMA journal_mode=WAL`) | ACID cross-session vault with 7 tables storing dispatches, complex warm voltages, runs, Markov matrices, Consciousness logs, RLS policy weights, and LinUCB matrices | [lymph_node_server.py](immune_k_congestion/lymph_node_server.py), [immune_memory.db](immune_k_congestion/results/immune_memory.db) |
| **Visualization** | **Matplotlib** (`Agg` backend) | Headless 160-DPI 2x2 publication benchmark figures and line-flow plots | [run_his_aco_ga_study.py](immune_k_congestion/run_his_aco_ga_study.py) |
| **Multi-LLM Routing** | **`urllib.request`** (zero-dependency HTTP/JSON) | Loopback proxy bypass + OpenAI/Anthropic-compatible client uniting Local (`:1234`, `:11434`), SFP (`:8787`), OmniRoute (`:20128/api/v1`), Free Cloud, & full 16-key failover | [llm_router.py](immune_k_congestion/llm_router.py), [ai_cortex.py](immune_k_congestion/ai_cortex.py) |
| **Verification & Benchmarks** | **`unittest`** + `.ecc` JSON baseline | Automated 8-test physics/memory/learning/router verification + reproducible S1–S11 & Paper PSO harness | [test_immune_k_suite.py](immune_k_congestion/test_immune_k_suite.py), [immune_k_baseline.json](immune_k_congestion/.ecc/benchmarks/immune_k_baseline.json) |

---

## Full System Architecture

### Two-Timescale Real-Time Separation

Power-grid emergency stabilization cannot wait for cloud LLM latency. **Immune-K** strictly isolates:
- **Timescale 1 (Physical Fast Path — `10–290 ms`):** Deterministic AC-NR physics, L1 Kalman filtering, L2 Surrogate-QP, L3 online RLS + LinUCB adaptation, L4 Markov + Consciousness preemption, and `ThymusGate` exact verification run completely locally without waiting on network APIs.
- **Timescale 2 (Advisory & Compliance MAS — Asynchronous `seconds`):** Role-specialized LLM agents audit dispatch decisions, justify emergency CD8+ load-shedding actions, and validate `ConsciousnessCore` rationales over Local / Zero-Token OmniRoute / Multi-Cloud fallback chains.

### End-to-End 5-Level Architecture Diagram

```mermaid
flowchart TB
    SCADA["Noisy SCADA Telemetry (Pd, Qd, N-1 Outages, Tap/Shunt)"] --> L1
    subgraph L1["Level 1 — Sensory & Predictive State AI (<0.2 ms)"]
        KAL["LoadKalmanTracker (2-state/bus [level, ramp])<br/>+ MacrophageAgent + Cosine >= 0.995 Anomaly / Poisoning Guard"]
    end

    L1 --> L2
    L1 --> L4

    subgraph L2["Level 2 — Physics Surrogate & Sensitivity AI (~1-3 ms)"]
        DC["DendriticCell: O(N^2) AC-NR Jacobian (S_pf, S_pt, S_sf, S_st, dVm, dPs)<br/>NeutrophilCell: Bounded HiGHS LP & Trust-Region Surrogate-QP + ResidualLossLearner"]
    end

    subgraph L3["Level 3 — Online Learning Layer (<0.5 ms, SQLite-Persisted)"]
        RLS["3A. DispatchPolicyLearner: 14-Feature Sherman-Morrison RLS Policy Predictor<br/>3B. BanditMetaController: 6-Feature Contextual LinUCB Hyper-Policy Selector"]
    end

    subgraph L4["Level 4 — Cognitive Executive & Autonomous Will (~1 ms)"]
        MIND["RegimeMarkovChain (4-State P^k Escalation Model)<br/>+ ConsciousnessCore (PurposeCharter, 4 Homeostatic Drives, 5 Autonomous Intents)"]
    end

    L2 <--> L3
    L4 -->|"predict_and_act() Autonomous Preemption"| L2

    L2 -->|"Smooth & LP-Feasible (4-5 NR calls)"| GATE
    L2 -->|"Non-Smooth VP+POZ or Kinetic Infeasible"| BCELL["Stage 3: BCellWorkerSwarm + BoneMarrow Apoptosis<br/>QueenAntManager (tau_up/tau_down, 1/MCg) + Top-40/45% Surrogate Screen + Sine-Trough Polish"]
    BCELL -->|"Generation Physically Insufficient (S2, S5, S6)"| CD8["Stage 4: Confirmed CD8+ Virus Isolator<br/>Jacobian (S_f, dVm) Constant-PF Emergency Load Shedding"]

    BCELL --> GATE
    CD8 --> GATE

    subgraph L5["Level 5 — Hard Physics Veto & Distributed Multi-LLM Audit"]
        GATE["ThymusGate: Hard Treg Box/Ramp/POZ Snap & Exact AC-NR Verification"]
        MAS["Timescale-2 Role MAS: GeneratorAgent, CD4Helper, CD8Killer, ComplianceAuditor<br/>Priority: Local (:1234/:11434) -> SFP (:8787) -> OmniRoute (:20128) Free -> 16 Cloud Keys"]
    end

    GATE -->|"Certified State + V_init + Episode Reward"| DB[("SQLite WAL DB: immune_k_congestion/results/immune_memory.db<br/>7 Persistent Tables")]
    GATE -.->|"Non-Blocking Compliance Audit"| MAS
    DB --> L3
    DB --> L4
```

### The 5 AI Levels at Proper Granularity

| Level | Cognitive Function | Concrete Mechanism & Math | File(s) |
|---|---|---|---|
| **Level 1** | **Sensory & Anomaly Filtering** | `LoadKalmanTracker` denoises bus $(P_D, Q_D)$ and tracks per-bus ramp velocity; `Cosine >= 0.995` rejects localized load spikes (`S4b`) to block memory poisoning. | [predictive_cortex.py](immune_k_congestion/predictive_cortex.py), [lymph_node_server.py](immune_k_congestion/lymph_node_server.py) |
| **Level 2** | **Differentiable Physics Surrogate** | `DendriticCell` extracts exact shift & voltage factors ($J \Delta x = \text{RHS}$) with zero probe evaluations; `NeutrophilCell` solves bounded HiGHS LP & quadratic-cost Surrogate-QP; `ResidualLossLearner` tracks AC loss bias. | [loadflow_nr.py](immune_k_congestion/loadflow_nr.py), [immune_cells.py](immune_k_congestion/immune_cells.py), [learning_layer.py](immune_k_congestion/learning_layer.py) |
| **Level 3** | **Online Continuous Learning** | **3A (`DispatchPolicyLearner`)**: Sherman-Morrison Recursive Least Squares learns $\hat{P}_{g,\text{ctrl}} = W \phi(P_D, \text{state})$ in `~0.03 ms` to warm-start unseen load distributions.<br>**3B (`BanditMetaController`)**: Contextual LinUCB selects solver hyper-policies (`KINETIC_FAST`, `BALANCED_IMMUNE`, `EXPLORATORY_IMMUNE`, `NONSMOOTH_ELITE`) from feasibility/cost/eval rewards. | [learning_layer.py](immune_k_congestion/learning_layer.py), [immune_cells.py](immune_k_congestion/immune_cells.py) |
| **Level 4** | **Executive Consciousness & Foresight** | `RegimeMarkovChain` tracks (`NORMAL`, `MODERATE`, `SEVERE`, `VIRUS_EMERGENCY`) transitions; `ConsciousnessCore` balances 4 homeostatic drives (`security_threat`, `predictive_foresight`, `economic_stewardship`, `memory_curiosity`) under an immutable `PurposeCharter` over 5 autonomous intents. | [predictive_cortex.py](immune_k_congestion/predictive_cortex.py) |
| **Level 5** | **Safety Veto & Multi-LLM MAS** | `ThymusGate` guarantees every dispatch obeys exact nonlinear AC power flow, generator bounds, POZ exclusion zones, voltage limits, and slack limits before actuation; `UnifiedLLMRouterCortex` + `LLMRouter` provide asynchronous multi-provider explanations and compliance checks. | [queen_manager.py](immune_k_congestion/queen_manager.py), [ai_cortex.py](immune_k_congestion/ai_cortex.py), [llm_router.py](immune_k_congestion/llm_router.py) |

### Biological-to-Engineering Mapping

| Biological Component | Algorithmic Role in `Immune-K` |
|---|---|
| **Macrophage (`MacrophageAgent`)** | Classifies branch violations (`>100%` *infected*, `>=85%` *danger*), voltage health, and generates `AntigenDNA` telemetry signature. |
| **Dendritic Cell (`DendriticCell`)** | Extracts exact AC Jacobian sensitivities (`S_pf`, `S_pt`, `S_sf`, `S_st`, `dVm_dPg`, `dVm_dshed`, `dPslack`) without extra NR runs. |
| **Neutrophil (`NeutrophilCell`)** | First-responder bounded HiGHS LP (`all <=120` lines guarded) + Kinetic K-Cell Trust-Region Surrogate-QP. |
| **CD4+ Helper (`CD4HelperAgent`)** | Queries SQLite Memory Vault (`cos >= 0.995`), fuses Level-3 RLS learned policy seeds and quantized valve-point trough seeds. |
| **Queen Ant (`QueenAntManager`)** | Maintains directional stigmergic pheromone vectors (`tau_up`, `tau_down`) weighted by economic merit $1/\text{MC}_g$ (preventing scalar pheromone traps). |
| **Bone Marrow (`BoneMarrow`)** | Dynamically sizes B-cell populations per regime (`NORMAL`..`VIRUS_EMERGENCY`) and performs programmed cell death (`apoptosis_and_replenish`) on redundant clones. |
| **B-Cell Swarm (`BCellWorkerSwarm`)** | Hybrid ACOR + Differential Evolution + BLX crossover + clonal hypermutation filtered via a vectorized Top-40%/45% exact-cost surrogate screen. |
| **CD8+ Virus Killer (`CD8KillerAgent`)** | Confirmed last-resort emergency isolator solving joint generation + minimal constant-PF load shedding with voltage-floor constraints. |
| **Thymus (`ThymusGate`)** | Hard self-tolerance $T_{\text{reg}}$ bounds/ramp/POZ projection and final AC Newton-Raphson negative-selection gate. |
| **Lymph Node (`LymphNodeServer`)** | In-memory `CytokineBus` pub/sub event backbone coupled with persistent SQLite WAL storage. |

### Persistent SQLite WAL Database Schema (`immune_k_congestion/results/immune_memory.db`)

All runtime knowledge persists across Python sessions inside 7 indexed SQLite tables (`PRAGMA journal_mode=WAL`):
1. `antigen_memories` — `(n_bus, n_gen, limit, outages, mode, cost_signature)`, L2-normalized `pd_norm_json`, optimal `pg_ctrl_json`, warm-start complex voltages `(v_init_real_json, v_init_imag_json)`, `cost`, `vmin_pu`, `losses_mw`, `use_count`.
2. `immune_runs` — Audit trail of every solver invocation (`feasible`, `cost`, `over_val`, `shed_mw`, `vmin_pu`, `nr_evals`, `time_ms`, `memory_hit`, `memory_cos`, `severity`).
3. `markov_transitions` — Cumulative regime transition counts powering `RegimeMarkovChain`.
4. `consciousness_log` — Step-by-step executive telemetry (`perceived_regime`, `predicted_regime`, `escalation_risk`, `kalman_pred_mw`, `intent`, `purpose_alignment`, `rationale`).
5. `learned_policy_models` — Serialized Level-3A RLS weights `W`, covariance inverse `P`, `samples`, and `ema_mae_mw` per `(n_bus, n_ctrl)`.
6. `bandit_arms` — Level-3B Contextual LinUCB matrices `(A, b)`, `pulls`, and `total_reward` per `(n_bus, arm_id)`.
7. `learning_episodes` — Per-episode online training trace (`arm_name`, `policy_mae_mw`, `reward`, `cost`, `nr_evals`, `feasible`).

### 22-Endpoint Multi-Tier LLM Architecture (`immune_k_congestion/llm_router.py`)

Zero-dependency router integrating **local inference, OmniRoute (`:20128/api/v1`), free cloud tiers, and all 16 configured API keys** with automatic low-limit cooldown and loopback proxy bypass:

| Priority Tier | Providers Wired (`REGISTRY`) | Role Assignment in `TIER_CHAINS` |
|---|---|---|
| **Priority 1 — Local / Offline** | `local_llm` (`LM Studio :1234` / `Ollama :11434`), `sfp_router` (`SFP :8787`) | First stop in all 4 chains (`edge`, `tactical`, `virus`, `auditor`) — `$0` cost |
| **Priority 2 — OmniRoute Gateway** | `omni_fast` (`antigravity/gemini-3.1-flash-lite`), `omni_free_web` (`ddgw/gpt-5.4-mini`, `gemma4-31b`, `mistral-small`), `omni_coding` (`auto/best-coding`), `omni_reasoning` (`cohere/command-a-03-2025`) | Free web & combo failover via `http://localhost:20128/api/v1` |
| **Priority 3 — Free Direct Cloud** | `groq` (`GROQ_API_KEY`: `qwen/qwen3.8-27b`), `gemini` (`GEMINI_API_KEY`: `gemini-flash-lite-latest`), `cohere` (`COHERE_API_KEY`: `command-a-03-2025`) | Fast sub-second direct free cloud fallback |
| **Priority 4 — Full 16-Key Multi-Cloud Pool** | `openai` (`OPENAI_API_KEY`: `gpt-4o-mini`/`gpt-4o`/`o4-mini`), `anthropic` (`ANTHROPIC_API_KEY`: Claude 3.5 Haiku/Sonnet), `xai_grok` (`CURSOR_GROK_API_KEY`: `grok-3-mini`), `mistral` (`MISTRAL_API_KEY`), `ollama_cloud` (`OLLAMA_API_KEY`), `huggingface` (`HF_TOKEN`), `deepinfra` (`DEEPINFRA_API_KEY`), `friendli` (`FRIENDLI_API_KEY`), `hyperbolic` (`HYPERBOLIC_API_KEY`), `featherless` (`FEATHERLESS_API_KEY`), `arcee` (`ARCEE_API_KEY`), `morphllm` (`MORPHLLM_API_KEY`) + `deepseek` (`DEEPSEEK_API_KEY` guarded under `DEEPSEEK_FREE_ONLY=1`) | Deep automatic failover across all 4 biological tiers; keys live strictly in gitignored `.env` (template in [`.env.example`](immune_k_congestion/.env.example)) |

---

## The `Immune-K` Algorithm, Mathematical Core & Verified Benchmarks

### Multi-Stage Execution Flow (`ImmuneKSolver.solve` & `predict_and_act`)

1. **Stage 0 — Self-Tolerance Check:** Evaluate initial dispatch on exact AC-NR. If zero violations exist, exit immediately in **`1` NR call** (prevents autoimmunity / unnecessary generator movement).
2. **Stage 1 & 2 — Kinetic Surrogate-QP Convergence:** Extract AC Jacobian sensitivities (`DendriticCell`), check SQLite `MemoryVault` ($\cos \ge 0.995$), and consult Level-3 `ImmuneLearningEngine` for a LinUCB solver arm + warm-start RLS prediction $\hat{P}_g$. Solve Trust-Region Quadratic Programs along a shrinking schedule (`trust_schedule`) using warm-start $V_{\text{init}}$ — converging smooth and $N-1$ contingencies (`S1`, `S3`, `S4`, `S4b`, `S8`, `S9`, `S11`) in **only `4–5` AC-NR evaluations**.
3. **Stage 3 — Adaptive Swarm & Sine-Trough Polish (Non-Smooth / Crisis Escalation):** If Valve-Point ripples / POZs (`S7`) are active or Stage 2 is infeasible, escalate to `BCellWorkerSwarm` combining `QueenAntManager` directional ACOR sampling, Differential Evolution (`current-to-best`), BLX-alpha crossover, and rank-inversed hypermutation, retaining only the Top-40%/45% via linearized exact-cost screening, followed by coordinate sine-trough polishing ($\lfloor P_{\min,i} + j \pi / f_i \rfloor$).
4. **Stage 4 — Confirmed CD8+ Containment:** Triggered **strictly** when generation alone cannot satisfy physical grid limits (`S2`, `S5`, `S6`). Solves a joint linearized LP minimizing $1500 \sum \Delta L_b + \text{cost}(\Delta P_g)$ subject to thermal and linearized voltage-floor constraints (`dVm >= Vmin + 0.002 - Vm0`), with targeted low-voltage bus isolation if needed.
5. **Closed-Loop Predictive Control (`predict_and_act`):** `LoadKalmanTracker` blends velocity state with live ramp delta to forecast $(P_{D,t+1}, Q_{D,t+1})$; `ConsciousnessCore` evaluates Markov escalation risk + `PurposeCharter` drives; on `AUTONOMOUS_PREEMPTIVE_REDISPATCH`, tests a graduated horizon corridor $\beta \in \{1.0, 0.70, 0.40\}$ between $P_{D,t}$ and $\hat{P}_{D,t+1}$ so preemptive moves eliminate future overloads without ever violating step-$t$ security.

### Core Equations

- **Exact Zero-Probe AC Sensitivity (`DendriticCell`):**
  $$J(V) \, \Delta x = \text{RHS}_{g,\text{shed}}, \quad S_{pf} = \text{Re}\left(\frac{\partial S_f}{\partial P_g}\right), \quad S_{sf} = \frac{P_f \frac{\partial P_f}{\partial P_g} + Q_f \frac{\partial Q_f}{\partial P_g}}{|S_f|}$$
- **Online Sherman-Morrison RLS Dispatch Policy (`DispatchPolicyLearner`, $\lambda = 0.992$):**
  $$k_t = \frac{P_{t-1}\phi_t}{\lambda + \phi_t^\top P_{t-1}\phi_t}, \quad W_t = W_{t-1} + k_t(P_{g,t}^* - \phi_t^\top W_{t-1}), \quad P_t = \frac{P_{t-1} - k_t \phi_t^\top P_{t-1}}{\lambda}$$
- **Contextual LinUCB Hyper-Policy (`BanditMetaController`):**
  $$a_t = \arg\max_{a \in \mathcal{A}_{\text{regime}}} \left(\hat{\theta}_a^\top c_t + \alpha \sqrt{c_t^\top A_a^{-1} c_t}\right), \quad \hat{\theta}_a = A_a^{-1} b_a$$
- **2-State Vectorized Per-Bus Kalman Filter & 4-State Markov Chain:**
  $$F = \begin{bmatrix} 1 & \Delta t \\ 0 & 0.98 \end{bmatrix}, \quad P_{\text{esc}}(h) = \left(P^h\right)_{\text{cur},\,\text{SEVERE}} + \left(P^h\right)_{\text{cur},\,\text{VIRUS\_EMERGENCY}}$$

### Benchmark Results & Comparative Evidence

![Immune-K Benchmark Summary](immune_k_congestion/results/immune_k_benchmark.png)

#### 1. Direct Head-to-Head vs Reference Paper Algorithm *(Varghese et al., Franklin Open 12, 2025, 100303)*

| Scenario | Paper PSO (`pso_paper`) | **`Immune-K` (Ours)** | Speedup / Advantage |
|---|---|---|---|
| **S1 Base (`30 MW`) — Flawed Paper Claim** | Claimed `$637.60` (actual: `$817.45/hr`, **`False` feasible**, `0.0252 MW` receiving-end overload, unbilled slack, `1,301` evals / `1,083.2 ms`) | **`True` feasible, `$806.46/hr`, `0.0000` over, `4` evals / `18.3 ms`** (`18.1 ms` 5-seed mean) | Exposes & fixes 2 paper bugs · **`325x` fewer NR calls · `59x` faster** |
| **S1 Base (`30 MW`) — Corrected Paper PSO** | `True`, `$806.46/hr`, `1,301` evals / `1,119.4 ms` | **`True`, `$806.46/hr`, `4` evals / `18.3 ms`** | Same global floor · **`325x` fewer NR calls · `61x` faster** |
| **S3 `N-1` Outage (`12–13`)** | `True`, `$806.93/hr`, `1,301` evals / `1,229.4 ms` | **`True`, `$806.93/hr`, `4` evals / `43.0 ms`** | Identical optimum · **`325x` fewer NR calls · `28.6x` faster** |
| **S4 Peak (`1.15x`)** | `True`, `$924.10/hr`, `1,301` evals / `1,194.3 ms` | **`True`, `$923.94/hr`, `4` evals / `14.5 ms`, `cos=1.000` MemHit** | Cheaper cost · **`325x` fewer evals · `82x` faster** |
| **S6 Virus Crisis (`Out 12–13, 22 MW`)** | **`False` (`15.3436 MW` over remains, `$1,072.53`, `1,301` evals / `1,303.6 ms`)** | **`True` (`0.0000` over, `$1,029.09/hr`, `15.43 MW` CD8+ shed, `174.6 ms`)** | **ONLY feasible solver** — rescues grid cleanly |

#### 2. Multi-Seed S1 Statistical Comparison (`30 MW` Limit, 5 Seeds)

| Algorithm | Feasible | Mean Cost ± Std ($/hr) | Best Cost ($/hr) | Mean AC-NR Evals | Mean Time (ms) |
|---|---:|---:|---:|---:|---:|
| **Immune-K** | **5/5** | **$806.46 ± 0.00** | **$806.46** | **4.0** | **18.1** |
| **Immune-K (GA)** *(ablation)* | 5/5 | $806.46 ± 0.00 | $806.46 | 4.0 | 17.5 |
| SLSQP-OPF | 1/1 | $806.46 ± 0.00 | $806.46 | 205.0 | 84.6 |
| PSO-Valid | 5/5 | $806.48 ± 0.01 | $806.47 | 901.0 | 437.8 |
| GA-Valid | 5/5 | $807.97 ± 0.79 | $806.84 | 901.0 | 444.0 |

#### 3. Full Cross-Scenario Suite (`S1`–`S9`, IEEE 30-Bus & IEEE 57-Bus)

| Scenario | `Immune-K` / `+CD8` Result | Baselines (`SLSQP-OPF` / `PSO-Valid` / `GA-Valid`) |
|---|---|---|
| `S1_Base_30MW` | `True` \| `$806.46` \| `0.000` over \| `4` evals \| `18.3 ms` | SLSQP `$806.46` (`65.8 ms`), PSO `$806.47` (`412.3 ms`), GA `$809.24` (`388.1 ms`) |
| `S2_Base_30MVA` | **`True` (`+CD8`)** \| `$933.43` \| `0.000` over \| `2.74 MW` shed \| `115.3 ms` | **All `False`** (`SLSQP 6.74`, `PSO 2.46`, `GA 2.49 MVA` over) |
| `S3_Outage_12_13` | `True` \| `$806.93` \| `0.000` over \| `4` evals \| `43.0 ms` | SLSQP `$806.93` (`96.2 ms`), PSO `$806.94` (`423.7 ms`), GA `$809.20` |
| `S4_Peak_1.15x_MemHit` | `True` \| `$923.94` \| **`mem_hit=True (cos=1.000)`** \| `4` evals \| `14.5 ms` | SLSQP `$923.91` (`63.4 ms`), PSO `$924.15` (`445.6 ms`), GA `$927.34` |
| `S4b_LocalSpike_Bus12` | `True` \| `$948.02` \| **`mem_hit=False (cos=0.874)`** \| `5` evals \| `17.9 ms` | Poisoning blocked cleanly; SLSQP `$947.99` (`74.3 ms`), PSO `$948.22` (`428.3 ms`) |
| `S5_Outage_6_8_Peak1.20x` | **`True` (`+CD8`)** \| `$953.19` \| $V_{\min}=\text{0.9599 pu}$ \| `27.25 MW` shed \| `108.3 ms` | **All `False`** (`Vmin` collapses to `0.830–0.833 pu`, `8.20–14.97 MW` over) |
| `S6_Virus_Out12_13_22MW` | **`True` (`+CD8`)** \| `$1029.09` \| `0.000` over \| `15.43 MW` shed \| `174.6 ms` | **All `False`** (`15.38–27.60 MW` overload remains) |
| `S7_ValvePoint_POZ` | **`True` \| `$825.61`** (`GA` `$825.61`) \| `135` evals \| `66.1 ms` (`53.9 ms`) | PSO `$840.64` (`320.3 ms`), GA `$844.05` (`326.4 ms`), SLSQP `$860.54` (`90.8 ms`) |
| `S8_IEEE57_140MVA` | `True` \| `$42,019.38` \| **`4` evals \| `786.8 ms`** | SLSQP `$42,023.09` (`10,649.9 ms`), PSO `$42,008.13` (`19,917.2 ms`), GA `$42,651.86` (`24,878.2 ms`) |
| `S9_SQLite_DB_Replay_1.08x` | `True` \| `$867.50` \| **`mem_hit=True (cos=1.00000)`** \| `4` evals \| `63.7 ms` | Verified across closed & reopened `SQLiteMemoryVault` session |

#### 4. Dynamic Predictive Consciousness (`S10`) & Online Learning Curve (`S11`)

- **`S10` Dynamic Load Ramp (`0.85x → 1.24x`, 7 transitions):** `ConsciousnessCore` executed **`6` autonomous preemptive redispatches**, slashing cumulative next-step overload from **`12.274 MW` (Reactive `SLSQP-OPF`)** to **`0.335 MW` (`-97.3%`)** (`t=0..6`: `0.000, 0.000, 0.155, 0.000, 0.048, 0.132, 0.000 MW`).
- **`S11` Online Learning Layer (`12` unseen regional load shifts where cosine lookup misses):** `DispatchPolicyLearner` cut prediction MAE from **`14.920 MW` (Ep `0–3`)** down to **`2.622 MW` (Ep `8–11`)** (**`-82.4%`**; EMA `28.463 → 3.895 MW`), staying `12/12` feasible in `4` NR evals (`7.68–18.56 ms`) while LinUCB settled cleanly onto `KINETIC_FAST` / `BALANCED_IMMUNE`.

> **Transparent Engineering Notes:** (1) On **IEEE 57-Bus (`S8`)**, `Immune-K` is `13.5x` faster and cheaper than `SLSQP-OPF` (`$42,019.38` vs `$42,023.09`) and `25x` faster than `PSO-Valid` (`786.8 ms` vs `19.9 s`), while `PSO-Valid` found a `$11.25/hr` (`0.027%`) lower point along the curved `140 MVA` reactive loss boundary. (2) During automated runs on a host with Ollama/LM Studio offline, Timescale-2 calls routed cleanly via local zero-token **OmniRoute (`:20128/api/v1`)** (`antigravity/gemini-3.1-flash-lite`, `ddgw/gpt-5.4-mini`, `auto/best-coding`).

---

## Conclusion & Future Work

**Immune-K** proves that embedding domain-exact physics (`O(N^2)` AC-NR Jacobians and Surrogate-QPs) underneath incremental statistical learning (RLS + LinUCB), persistent immune memory (SQLite WAL + cosine gating), and Kalman–Markov predictive agency yields both **real-time sub-20 ms speed** and **strict AC feasibility** across normal, contingency, non-smooth, and unsolvable crisis operating regimes — beating standard SQP, evolutionary baselines, and Varghese et al. (2025) by wide margins.

**Next Extensions:**
- Sparse CSC / `scipy.sparse.linalg` AC-NR scaling for **IEEE 118-Bus and 300-Bus** systems.
- Multi-period unit commitment + storage ramp coupling inside `ThymusGate` & `Predict_and_Act`.
- Live streaming SCADA / Pandapower adapter and journal manuscript submission.

---

## Complete Repository Files & What They Contain (`immune_k_congestion/`)

### Core `Immune-K` Architecture Modules

| File | Summary of Contents |
|---|---|
| [loadflow_nr.py](immune_k_congestion/loadflow_nr.py) | Vectorized $O(N^2)$ AC Newton-Raphson solver (`run_pf`), network caching (`prepare_network`), Q-limit enforcement, $V_{\text{init}}$ warm start, and zero-probe exact AC sensitivity extractor (`compute_ac_sensitivities`). |
| [bone_marrow.py](immune_k_congestion/bone_marrow.py) | Dynamic regime severity diagnoser, `ColonyPlan` allocator (`NORMAL`, `MODERATE`, `SEVERE`, `VIRUS_EMERGENCY`), and apoptotic clone pruning/replenishment (`apoptosis_and_replenish`). |
| [queen_manager.py](immune_k_congestion/queen_manager.py) | `ThymusGate` ($T_{\text{reg}}$ limits, ramp, POZ snapping, exact AC-NR verifier), `VerificationResult`, `evaluate_cost`, and `QueenAntManager` directional stigmergic pheromone trails (`tau_up`, `tau_down`) with $1/\text{MC}_g$ merit. |
| [lymph_node_server.py](immune_k_congestion/lymph_node_server.py) | `AntigenDNA`, `CytokineBus` pub/sub event bus, and WAL-mode `SQLiteMemoryVault` managing 7 persistent tables (`antigen_memories`, `immune_runs`, `markov_transitions`, `consciousness_log`, `learned_policy_models`, `bandit_arms`, `learning_episodes`) plus `Cosine >= 0.995` recall gate. |
| [predictive_cortex.py](immune_k_congestion/predictive_cortex.py) | Level-1 `LoadKalmanTracker` (per-bus 2-state filter + $h$-step forecast), Level-4 `RegimeMarkovChain` (4-state transition matrix), immutable `PurposeCharter`, and autonomous `ConsciousnessCore`. |
| [learning_layer.py](immune_k_congestion/learning_layer.py) | Level-2 `ResidualLossLearner` + Level-3A `DispatchPolicyLearner` (14-feature Sherman-Morrison RLS) + Level-3B `BanditMetaController` (6-feature Contextual LinUCB) + unified `ImmuneLearningEngine`. |
| [immune_cells.py](immune_k_congestion/immune_cells.py) | Complete `ImmuneKSolver` orchestrator (`MacrophageAgent`, `DendriticCell`, `NeutrophilCell`, `CD4HelperAgent`, `BCellWorkerSwarm`, `CD8KillerAgent`), 3-stage solver, Timescale-2 LLM advisory, and closed-loop `predict_and_act()`. |
| [ai_cortex.py](immune_k_congestion/ai_cortex.py) | Pluggable L5 advisory contracts (`BaseAICortex`, `DeterministicExpertCortex`, `OpenAICompatibleCortex`, `UnifiedLLMRouterCortex`) with strict bounds validation. |
| [llm_router.py](immune_k_congestion/llm_router.py) | 22-endpoint Multi-Tier LLM Router (`REGISTRY`, `TIER_CHAINS`) connecting Local (`:1234`, `:11434`), SFP (`:8787`), OmniRoute (`:20128/api/v1`), Free Cloud, and all 16 `.env` provider keys with cooldowns, CLI `--probe` & `--test-tiers`. |

### Benchmarks, Grid Cases, Tests & Configuration

| File | Summary of Contents |
|---|---|
| [baselines.py](immune_k_congestion/baselines.py) | Fair shared-`ThymusGate` implementations of `SLSQP-OPF`, `PSO-Valid`, and `GA-Valid`, plus `VALVE_TERMS_30` & `POZ_ZONES_30`. |
| [case30_pypower.py](immune_k_congestion/case30_pypower.py) | Exact PyPower `case30()` IEEE 30-bus dataset matching Varghese et al. (2025). |
| [case57_pypower.py](immune_k_congestion/case57_pypower.py) | PyPower `case57()` IEEE 57-bus dataset with quadratic generator cost table. |
| [run_his_aco_ga_study.py](immune_k_congestion/run_his_aco_ga_study.py) | Master benchmark runner executing S1 5-seed statistics, S1–S9 scenarios, S10 Kalman–Markov Consciousness loop, S11 online learning curve, Varghese et al. (2025) head-to-head comparison, and OmniRoute LLM audit. |
| [test_immune_k_suite.py](immune_k_congestion/test_immune_k_suite.py) | 8-test automated `unittest` suite verifying NR/FD Jacobian physics, POZ clamping, SQLite persistence & poisoning block, Kalman+Markov+Consciousness charter, S1/S6/S7/S8, `predict_and_act()`, RLS/LinUCB learning, and 22-endpoint router wiring. |
| [`.env.example`](immune_k_congestion/.env.example) | Secret-free configuration template for all 19 environment variables across Local, OmniRoute, Free Cloud, and Paid Cloud failover tiers. |
| [`.gitignore`](immune_k_congestion/.gitignore) | Excludes `.env`, `__pycache__/`, `*.pyc`, and `.pytest_cache/` from version control. |
| [immune_k_baseline.json](immune_k_congestion/.ecc/benchmarks/immune_k_baseline.json) | Machine-readable JSON performance baseline recording verified metrics across all suites. |

### Literature Reproduction & Early Research Prototypes (Preserved Untouched)

| File | Summary of Contents |
|---|---|
| [ac_loadflow_5bus_original.py](immune_k_congestion/ac_loadflow_5bus_original.py) | Original Stagg & El-Abiad 5-bus AC Newton-Raphson reference script (`6.122 MW` loss validation). |
| [ac_loadflow_v2.py](immune_k_congestion/ac_loadflow_v2.py) | IEEE 30-bus Newton-Raphson validation & formatted bus/branch report printer (`summarize`, `print_report`). |
| [compare_paper_30bus.py](immune_k_congestion/compare_paper_30bus.py) | Exact Table 3 / Table 4 / Fig. 3a verification comparing our AC-NR power flow against Varghese et al. (2025). |
| [congestion.py](immune_k_congestion/congestion.py) | Literature reproduction (`DispatchProblem`, `pso_paper` with `bill_slack=False`/`True`, `ga_baseline`, `ImmuneCongestionManager`). |
| [mas_immune_agents.py](immune_k_congestion/mas_immune_agents.py) & [run_immune_benchmark.py](immune_k_congestion/run_immune_benchmark.py) | Earlier pure-CLONALG Two-Way MAS prototype & 5-scenario study preserved for regression traceability. |

### Generated Outputs in `immune_k_congestion/results/`

| File(s) | Contents |
|---|---|
| [immune_k_report.md](immune_k_congestion/results/immune_k_report.md), [immune_k_results.csv](immune_k_congestion/results/immune_k_results.csv), [immune_k_benchmark.png](immune_k_congestion/results/immune_k_benchmark.png) | Latest full `S1`–`S11` + Paper PSO Markdown report, raw CSV metrics, and 2x2 publication figure. |
| [immune_memory.db](immune_k_congestion/results/immune_memory.db) | Populated WAL SQLite database (`21` memories, `31` runs, `31` learning episodes, `7` consciousness events, `30` recalls). |
| [mas_llm_trace.json](immune_k_congestion/results/mas_llm_trace.json), [llm_probe_results.json](immune_k_congestion/results/llm_probe_results.json) | Multi-LLM agent reasoning logs & endpoint probe diagnostics. |
| [paper_vs_ours.md](immune_k_congestion/results/paper_vs_ours.md), [line_flows_30bus.csv](immune_k_congestion/results/line_flows_30bus.csv), [fig3_before_ours.png](immune_k_congestion/results/fig3_before_ours.png) | Paper IEEE 30-bus base-case physics validation outputs from `compare_paper_30bus.py`. |
| `results/his_aco_ga_*`, `results/immune_benchmark_report.md`, `results/fig_*.png`, `results/mas_message_log.json` | Earlier baseline study outputs retained for historical reproducibility. |

---

## How to Run Everything

### 1. Prerequisites & Environment Setup

```bash
cd immune_k_congestion
pip install numpy scipy matplotlib
```

*(Optional for Timescale-2 LLM Agents)* Copy `.env.example` to `.env` (gitignored) and add any desired keys, or start Ollama (`:11434`), LM Studio (`:1234`), SFP Router (`:8787`), or OmniRoute (`http://localhost:20128/api/v1`).

```bash
cp .env.example .env
```

### 2. Run the Automated Unit, Learning & Security Test Suite (8 Tests, ~2–4s)

```bash
python -m unittest test_immune_k_suite.py -v
```

### 3. Run the Full `S1`–`S11` + Literature Paper PSO + Free/OmniRoute Study

```bash
python run_his_aco_ga_study.py
```

Refreshes `results/immune_memory.db`, `results/immune_k_results.csv`, `results/immune_k_report.md`, `results/immune_k_benchmark.png`, and `results/mas_llm_trace.json`.

### 4. Verify Base Case Physics vs Varghese et al. (2025) & Probe LLMs

```bash
# Reproduces exact IEEE 30-bus line flows & Table 4 match against Varghese et al. (2025)
python compare_paper_30bus.py

# Safely probe all free/local/OmniRoute LLM providers (--all includes paid failover pool)
python llm_router.py --probe --test-tiers
```

### 5. Use `Immune-K` Directly in Python

```python
from loadflow_nr import load_case30
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver

case = load_case30()
vault = LymphNodeServer(db_path="results/immune_memory.db", load_existing=True)
solver = ImmuneKSolver(ln_server=vault, use_learning=True)

# 1. Instant Congestion Cure / AC-OPF (~4 AC-NR calls, ~15 ms)
rep = solver.solve(case, scenario_id="Live_30MW", line_limit=30.0, limit_mode="MW")
print(f"Feasible={rep.feasible}, Cost=${rep.cost:.2f}/hr, Evals={rep.nr_evals}, Layers={rep.extra['ai_layers']}")

# 2. Predictive Kalman + Markov + Autonomous Consciousness Closed-Loop Step
dec, next_rep = solver.predict_and_act(case, case["bus"][:, 2] * 1.05, case["bus"][:, 3] * 1.05)
print(f"Intent={dec.intent}, PredRegime={dec.predicted_regime}, EscRisk={dec.escalation_risk:.2f}")
vault.vault.close()
```

### 6. Inspect the Persistent SQLite Vault

```bash
python -c "from lymph_node_server import LymphNodeServer; ln=LymphNodeServer('results/immune_memory.db'); print(ln.vault.stats()); ln.vault.close()"
```
