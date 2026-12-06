# Immune-K: A Smart, Self-Learning Power Grid Controller Inspired by Your Immune System

> **Branch:** `hsb-congestion-management` — Complete **Immune-K** 5-level AI framework inside [`immune_k_congestion/`](immune_k_congestion/README.md). *(Looking for the earlier Saadat/Pandapower baseline? See branch [`main`](../../tree/main).)*

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![IEEE 30 & 57 Bus](https://img.shields.io/badge/IEEE%20Grids-30--Bus%20%7C%2057--Bus-0f766e)](immune_k_congestion/case30_pypower.py)
[![AC Newton-Raphson](https://img.shields.io/badge/Physics-Full%20AC--NR%20%2B%20Q--Limits-1d4ed8)](immune_k_congestion/loadflow_nr.py)
[![SQLite WAL](https://img.shields.io/badge/Memory%20DB-SQLite%20WAL%20(7%20Tables)-4b5563)](immune_k_congestion/lymph_node_server.py)
[![Tests](https://img.shields.io/badge/Tests-8%2F8%20Passing-16a34a)](immune_k_congestion/test_immune_k_suite.py)

> **What if a power grid could protect itself like the human body — catching traffic jams on power lines early, remembering past fixes, learning from every new outage, and solving emergencies before blackouts happen?**

Power lines overheat when too much electricity tries to squeeze through one wire (*grid congestion*). **Immune-K** fixes those overloads in **18 milliseconds and 4 physics checks**, **learns better shortcuts every time it runs**, **sees rising demand one step ahead**, and rescues extreme emergencies where standard optimizers (`SLSQP`, `PSO`, `GA`) fail completely.

### Headline Wins Over the Literature Paper & Baselines

| What We Measured | Reference Paper PSO *(Varghese et al., 2025)* / Standard Baselines | **`Immune-K`** (Ours) | Why It Matters |
|---|---|---|---|
| **Speed on IEEE 30-Bus (`S1`)** | `1,301` physics checks (`1,119.4 ms`) | **`4` physics checks (`18.1 ms` mean)** | **`325x` fewer checks · `61x` faster** |
| **Preventing Future Overloads (`S10`)** | `12.274 MW` overloaded while reacting late (`SLSQP`) | **`0.335 MW` overload (6 early interventions)** | **`97.3%` less future congestion** |
| **Learning New Load Patterns (`S11`)** | Starts from zero every run | **Prediction error drops `14.92 → 2.62 MW`** | **`82.4%` error cut in `<0.1 ms`** |
| **Surviving Extreme Crises (`S2, S5, S6`)** | Paper PSO, SLSQP, PSO, GA **ALL crash/fail** | **`100%` Safe (`0.000` overload, $V_{\min}=\text{0.9599 pu}$)** | **Only surviving controller** |
| **Bumpy Real-World Curves (`S7`)** | `$840.64/hr` (`PSO`), `$844.05` (`GA`), `$860.54` (`SLSQP`) | **`$825.61/hr`** (`135` checks, `66.1 ms`) | **Cheapest cost & `4.8x` faster** |

> **Choose Your Reading Path:**
> - **3-Minute Overview:** Read *How `Immune-K` Works in Plain English* + the *Simple Flowchart* right below.
> - **10-Minute Guided Walkthrough:** Follow the *Two Real Examples Step-by-Step* + *Plain-English Glossary* + *5-Minute Hands-On Lab*.
> - **20-Minute Researcher Deep Dive:** Expand the collapsible `<details>` engineering panels for full Mermaid wiring, 7-table SQLite schema, 22-endpoint LLM routing, and exact math equations.

---

## Tech Stack, Languages & Why Each Piece Was Chosen

**Immune-K** needs **no PyTorch, no TensorFlow, and no GPU**. Everything runs at millisecond speed on a standard CPU using clean, lightweight tools:

| What It Does | Tool / Language | Why We Chose It (Plain English) | Key File(s) |
|---|---|---|---|
| **Everything Glue & Logic** | **Python 3.10+** | Readable, modular agent classes and built-in `unittest` verification | `immune_k_congestion/*.py` |
| **Exact Grid Physics Math** | **NumPy** | Solves AC power-flow equations in fast vectorized $O(N^2)$ arrays instead of slow Python loops | [loadflow_nr.py](immune_k_congestion/loadflow_nr.py), [learning_layer.py](immune_k_congestion/learning_layer.py) |
| **Fast Dispatch Solvers** | **SciPy** (`HiGHS LP`, `SLSQP`) | Finds the cheapest legal generator moves using linear & quadratic approximations in `~1–3 ms` | [immune_cells.py](immune_k_congestion/immune_cells.py), [baselines.py](immune_k_congestion/baselines.py) |
| **Long-Term Memory & Logs** | **SQLite 3** (`WAL` mode) | Zero-setup disk database that remembers past solutions, learned ML weights, and decisions across restarts | [lymph_node_server.py](immune_k_congestion/lymph_node_server.py), [immune_memory.db](immune_k_congestion/results/immune_memory.db) |
| **Charts & Plots** | **Matplotlib** (`Agg`) | Renders clean 2x2 benchmark plots directly to PNG without opening GUI windows | [run_his_aco_ga_study.py](immune_k_congestion/run_his_aco_ga_study.py) |
| **AI Advisors (22 Endpoints)** | **`urllib.request`** (stdlib) | Zero external SDK bloat; talks to Local models (`:1234`/`:11434`), OmniRoute Free (`:20128`), and all 16 cloud keys safely | [llm_router.py](immune_k_congestion/llm_router.py), [ai_cortex.py](immune_k_congestion/ai_cortex.py) |
| **Automated Quality Check** | **`unittest` + JSON Baseline** | Verifies physics accuracy, safety locks, memory poisoning checks, learning, and routing in seconds | [test_immune_k_suite.py](immune_k_congestion/test_immune_k_suite.py), [immune_k_baseline.json](immune_k_congestion/.ecc/benchmarks/immune_k_baseline.json) |

---

## Architecture — Simple Language First

### How `Immune-K` Works in Plain English (The 60-Second Story)

Think of running an electrical grid like protecting a city highway network using a **5-layer smart immune system**:

1. **Level 1 — Eyes & Sensors (`LoadKalmanTracker` + Anomaly Guard):**
   Watches noisy smart-meter readings across all buses, smooths out jitter, and measures how fast demand is climbing (like checking a car's speed, not just its position). It also checks whether a load jump looks familiar or is a freak local spike (`Cosine >= 0.995`) so bad data never corrupts memory.
2. **Level 2 — Instant Reflex Map (`DendriticCell` + `NeutrophilCell`):**
   Traditional algorithms guess thousands of random generator changes to see what works. Instead, Level 2 reads the grid's exact physics matrix once to know immediately: *"Turning up Generator 2 by 1 MW relieves Line 15 by X MW at cost \$Y."* Using that map, it computes an optimal fix in `~1–3 ms`.
3. **Level 3 — Muscle Memory & Experience (`SQLite Vault` + `RLS` + `LinUCB`):**
   - If the grid saw **almost this exact load shape before**, it pulls the old winning plan out of SQLite memory instantly (`S4`, `S9`).
   - If the load is **brand new**, our online **RLS Policy Learner** uses patterns from past runs to predict a strong starting guess in `<0.1 ms` (`S11`), while a **LinUCB Bandit** picks the best solver strategy automatically based on what worked before.
4. **Level 4 — Foresight & Purpose-Bound Will (`RegimeMarkovChain` + `ConsciousnessCore`):**
   Combines the Kalman trend ("demand is rising fast") with a Markov risk score ("how likely are we to enter an emergency next?") and decides **on its own** to act *before* a line overheats (`S10`). Its autonomy is permanently locked to one mission charter: **Physical Safety > Low Cost > Proactive Action**.
5. **Level 5 — Safety Lock, Swarm Backup & Background LLM Advisors (`ThymusGate` + `B-Cell Swarm` + `CD8+` + `LLMRouter`):**
   - If the cost curve has bumpy valleys or forbidden generator zones (`S7`), it wakes up an adaptive **Queen-Ant + B-Cell Swarm** to explore multiple valleys cleanly.
   - If generation alone physically cannot stop a blackout (`S2`, `S5`, `S6`), the **CD8+ Virus Isolator** computes the tiniest surgical load cut needed to save grid voltage.
   - **Hard Safety Rule (`ThymusGate`):** No AI suggestion or learned guess can touch the grid until exact AC power-flow equations confirm `0` overloads and safe voltages.
   - **Zero-Delay Explanations:** While physics runs in milliseconds (**Timescale 1**), Local/Free LLMs run separately (**Timescale 2**) to audit compliance and explain why each decision was safe.

### Plain-English Workflow Diagram

```mermaid
flowchart LR
    S["0. Noisy Grid Sensors<br/>(Lines, Loads, Outages)"] --> L1["1. Watch & Clean<br/>(Kalman Filter + Spike Check)"]
    L1 --> L2["2. Physics Shortcut Map<br/>(Exact Grid Sensitivities + Fast QP)"]
    L1 --> L4["4. Predict & Act Early<br/>(Markov Risk + Consciousness)"]
    L4 -->|"Intervene BEFORE overload!"| L2
    L2 <--> L3["3. Recall & Learn Online<br/>(SQLite Memory + RLS + LinUCB)"]
    L2 -->|"Easy / Smooth Grid"| L5
    L2 -->|"Bumpy Cost Curve / Crisis"| SW["Swarm / CD8+ Surgeon<br/>(Ant Trails + Minimal Load Cut)"] --> L5
    L5["5. Hard AC Safety Lock<br/>(ThymusGate Exact Check)"] -->|"Save New Experience"| DB[("7-Table Memory DB")]
    L5 -.->|"Async Audit (No Slowdown)"| LLM["Local & Free Multi-LLM Advisors"]
```

---

### Interactive Learning Walkthrough: Watch `Immune-K` Solve 2 Real Problems

#### Example A — Curing an Immediate Overload (`S1`: Line `12–13` at `37 MW > 30 MW`)
1. **What's wrong?** Base power flow puts **`37.00 MW`** on Line `12–13` (`30.00 MW` limit, `7 MW` overloaded, costing `$862.04/hr`).
2. **L1 (`MacrophageAgent`):** Flags Branch `15` (`12–13`) as *infected* (`ratio = 1.233`), diagnoses `MODERATE` severity, and checks SQLite memory (cold miss).
3. **L2 + L3 (`DendriticCell` + `NeutrophilCell`):** Solves $J \Delta x = \text{RHS}$ **once** (`0` test guesses!), reads exact shift factors, runs a Trust-Region Surrogate-QP, and picks the `KINETIC_FAST` policy.
4. **L5 (`ThymusGate`):** Verifies the new generator settings with full AC Newton-Raphson (`4` total NR calls, `18.3 ms`!). Overload drops **`7.00 MW → 0.0000 MW`**, cost drops **`$862.04 → $806.46/hr`**, and the solution + `W, P` RLS weights save into `immune_memory.db`.

#### Example B — Stopping an Overload Before It Happens (`S10`: Load Climbing `1.14x → 1.20x`)
1. **Standard Reactive Solver (`SLSQP-OPF`):** Optimizes purely for *right now* (`1.14x`), parking critical lines right at `30.00 MW`. Seconds later, load climbs to `1.20x` $\rightarrow$ lines slam into **`5.715 MW` of real overload**.
2. **Predictive Conscious `Immune-K` (`predict_and_act`):**
   - **L1 (`LoadKalmanTracker`):** Sees positive ramp velocity and predicts demand reaching `230.5 MW` (`~1.20x`).
   - **L4 (`ConsciousnessCore`):** Fires intent `AUTONOMOUS_PREEMPTIVE_REDISPATCH` along a safe corridor $\beta \in \{1.0, 0.70, 0.40\}$ so generators move early **without** breaking `1.14x` limits.
   - **Result when `1.20x` hits:** Forward overload drops from **`5.715 MW` down to `0.132 MW`** (`-97.7%` on that step; `-97.3%` across all 7 transitions!).

---

### Deep Technical Architecture (Expand to Read)

<details>
<summary><strong>1. Full 5-Level Engineering Architecture Diagram & AI Stack Table</strong></summary>

#### Two-Timescale Separation
- **Timescale 1 (`10–290 ms`):** Exact AC-NR physics, L1 Kalman filtering, L2 Surrogate-QP, L3 online RLS + LinUCB learning, L4 Markov + Consciousness preemption, and `ThymusGate` hard AC verification run locally on CPU.
- **Timescale 2 (`seconds`, async):** Role-specialized LLM agents audit dispatch decisions, explain emergency CD8+ actions, and reflect on Consciousness rationales across Local / OmniRoute / Multi-Cloud chains.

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

| Level | Module(s) | Exact Mechanism & Timescale |
|---|---|---|
| **L1 — Sensory & Anomaly AI** | [predictive_cortex.py](immune_k_congestion/predictive_cortex.py), [lymph_node_server.py](immune_k_congestion/lymph_node_server.py) | 2-state per-bus `LoadKalmanTracker` (`<0.2 ms`) + `Cosine >= 0.995` spike blocker |
| **L2 — Physics Surrogate AI** | [loadflow_nr.py](immune_k_congestion/loadflow_nr.py), [immune_cells.py](immune_k_congestion/immune_cells.py), [learning_layer.py](immune_k_congestion/learning_layer.py) | Zero-probe AC Jacobian ($J \Delta x = \text{RHS}$), HiGHS LP, Surrogate-QP (`~1–3 ms`), `ResidualLossLearner` |
| **L3 — Online Learning Layer** | [learning_layer.py](immune_k_congestion/learning_layer.py) | 14-feature Sherman-Morrison RLS Policy Net (`<0.1 ms`) + 6-feature Contextual LinUCB Bandit |
| **L4 — Executive Consciousness** | [predictive_cortex.py](immune_k_congestion/predictive_cortex.py) | 4-state `RegimeMarkovChain` + `PurposeCharter`-bound `ConsciousnessCore` (4 drives, 5 intents) |
| **L5 — Veto & Multi-LLM Audit** | [queen_manager.py](immune_k_congestion/queen_manager.py), [ai_cortex.py](immune_k_congestion/ai_cortex.py), [llm_router.py](immune_k_congestion/llm_router.py) | Hard `ThymusGate` AC-NR check + async 22-endpoint Multi-LLM compliance audit |

</details>

<details>
<summary><strong>2. Biological-to-Engineering Mapping (All 10 Components)</strong></summary>

| Biological Component | Algorithmic Role in `Immune-K` |
|---|---|
| **Macrophage (`MacrophageAgent`)** | Classifies branch violations (`>100%` *infected*, `>=85%` *danger*), voltage health, and generates `AntigenDNA` signature. |
| **Dendritic Cell (`DendriticCell`)** | Extracts exact AC Jacobian sensitivities (`S_pf`, `S_pt`, `S_sf`, `S_st`, `dVm_dPg`, `dVm_dshed`, `dPslack`) with zero probe runs. |
| **Neutrophil (`NeutrophilCell`)** | First-responder bounded HiGHS LP (`all <=120` lines guarded) + Kinetic K-Cell Trust-Region Surrogate-QP. |
| **CD4+ Helper (`CD4HelperAgent`)** | Queries SQLite Memory Vault (`cos >= 0.995`), fuses Level-3 RLS learned policy seeds and quantized valve-point trough seeds. |
| **Queen Ant (`QueenAntManager`)** | Tracks directional stigmergic pheromones (`tau_up`, `tau_down`) weighted by merit $1/\text{MC}_g$ (eliminating scalar traps). |
| **Bone Marrow (`BoneMarrow`)** | Sizes B-cell populations dynamically (`NORMAL`..`VIRUS_EMERGENCY`) and culls redundant clones (`apoptosis_and_replenish`). |
| **B-Cell Swarm (`BCellWorkerSwarm`)** | Combines directional ACOR + DE + BLX crossover + hypermutation screened by a Top-40%/45% linearized surrogate. |
| **CD8+ Virus Killer (`CD8KillerAgent`)** | Last-resort emergency isolator solving joint generation + minimal constant-PF load shedding with voltage constraints. |
| **Thymus (`ThymusGate`)** | Hard self-tolerance $T_{\text{reg}}$ bounds/ramp/POZ projection and final exact AC Newton-Raphson gate. |
| **Lymph Node (`LymphNodeServer`)** | In-memory `CytokineBus` pub/sub event bus coupled with WAL-mode persistent SQLite storage. |

</details>

<details>
<summary><strong>3. Persistent SQLite WAL Database Schema (7 Tables in <code>immune_k_congestion/results/immune_memory.db</code>)</strong></summary>

1. `antigen_memories` — `(n_bus, n_gen, limit, outages, mode, cost_signature)`, `pd_norm_json`, optimal `pg_ctrl_json`, complex warm-start `(v_init_real_json, v_init_imag_json)`, `cost`, `vmin_pu`, `losses_mw`, `use_count`.
2. `immune_runs` — Audit log of every run (`feasible`, `cost`, `over_val`, `shed_mw`, `vmin_pu`, `nr_evals`, `time_ms`, `memory_hit`, `memory_cos`, `severity`).
3. `markov_transitions` — Empirical state transition matrix counts for `RegimeMarkovChain`.
4. `consciousness_log` — Executive telemetry (`perceived_regime`, `predicted_regime`, `escalation_risk`, `kalman_pred_mw`, `intent`, `purpose_alignment`, `rationale`).
5. `learned_policy_models` — Persisted Level-3A RLS weights `W`, covariance inverse `P`, `samples`, and `ema_mae_mw`.
6. `bandit_arms` — Persisted Level-3B Contextual LinUCB matrices `(A, b)`, `pulls`, and `total_reward`.
7. `learning_episodes` — Continuous training curve log (`arm_name`, `policy_mae_mw`, `reward`, `cost`, `nr_evals`, `feasible`).

</details>

<details>
<summary><strong>4. 22-Endpoint Multi-Tier LLM Routing Stack (<code>immune_k_congestion/llm_router.py</code>)</strong></summary>

Zero-dependency router unifying **local inference, OmniRoute (`:20128/api/v1`), free cloud tiers, and all 16 configured `.env` API keys** with loopback proxy bypass and automatic rate-limit cooldown:

| Priority Tier | Providers Wired (`REGISTRY`) | Biological Tiers Served |
|---|---|---|
| **Priority 1 — Local / Offline (`$0`)** | `local_llm` (`LM Studio :1234` / `Ollama :11434`), `sfp_router` (`SFP :8787`) | `edge`, `tactical`, `virus`, `auditor` |
| **Priority 2 — OmniRoute Gateway (`$0`)** | `omni_fast` (`antigravity/gemini-3.1-flash-lite`), `omni_free_web` (`ddgw/gpt-5.4-mini`, `gemma4-31b`, `mistral-small`), `omni_coding` (`auto/best-coding`), `omni_reasoning` (`cohere/command-a-03-2025`) | `edge`, `tactical`, `virus`, `auditor` |
| **Priority 3 — Free Direct Cloud** | `groq` (`GROQ_API_KEY`: `qwen/qwen3.8-27b`), `gemini` (`GEMINI_API_KEY`: `gemini-flash-lite-latest`), `cohere` (`COHERE_API_KEY`: `command-a-03-2025`) | `edge`, `tactical`, `virus`, `auditor` |
| **Priority 4 — 16-Key Multi-Cloud Failover** | `openai` (`OPENAI_API_KEY`: `gpt-4o-mini`/`gpt-4o`/`o4-mini`), `anthropic` (`ANTHROPIC_API_KEY`), `xai_grok` (`CURSOR_GROK_API_KEY`), `mistral` (`MISTRAL_API_KEY`), `ollama_cloud` (`OLLAMA_API_KEY`), `huggingface` (`HF_TOKEN`), `deepinfra`, `friendli`, `hyperbolic`, `featherless`, `arcee`, `morphllm`, plus `deepseek` (`DEEPSEEK_FREE_ONLY=1` guard) | Deep role-aligned fallback (template in [`.env.example`](immune_k_congestion/.env.example); raw keys never committed) |

</details>

---

## The `Immune-K` Algorithm & Verified Results

### Execution Pipeline in 4 Clear Stages (+ Predictive Control)

- **Stage 0 (Already Healthy?):** Run 1 check. If zero limits are violated, leave generators untouched (`1` NR call).
- **Stage 1 & 2 (Fast Analytical Path):** Recall SQLite memory ($\cos \ge 0.995$) or Level-3 RLS learned guess $\hat{P}_g$, then converge via Trust-Region Surrogate-QP along exact AC sensitivities (`4–5` NR calls on smooth & $N-1$ grids).
- **Stage 3 (Bumpy Curves & Fallback):** On non-smooth Valve-Point ripples or POZ exclusions (`S7`), activate `BCellWorkerSwarm` + `QueenAntManager` directional trails + vectorized Top-40%/45% cost screening + quantized sine-trough polish.
- **Stage 4 (Unsolvable Emergencies Only):** Run `CD8KillerAgent` joint LP + $dV_m$ voltage rescue (`S2`, `S5`, `S6`) strictly when no generation-only dispatch can clear the grid.
- **Predictive Closed Loop (`predict_and_act`):** Uses `LoadKalmanTracker` + `RegimeMarkovChain` + `ConsciousnessCore` over a safe ramp corridor $\beta \in \{1.0, 0.70, 0.40\}$ to cure tomorrow's overload today.

<details>
<summary><strong>Expand Core Mathematical Equations (AC-NR Jacobian, RLS, LinUCB, Kalman, Markov)</strong></summary>

- **Zero-Probe AC Sensitivity (`DendriticCell`):**
  $$J(V) \, \Delta x = \text{RHS}_{g,\text{shed}}, \quad S_{pf} = \text{Re}\left(\frac{\partial S_f}{\partial P_g}\right), \quad S_{sf} = \frac{P_f \frac{\partial P_f}{\partial P_g} + Q_f \frac{\partial Q_f}{\partial P_g}}{|S_f|}$$
- **Online Sherman-Morrison RLS (`DispatchPolicyLearner`, $\lambda = 0.992$):**
  $$k_t = \frac{P_{t-1}\phi_t}{\lambda + \phi_t^\top P_{t-1}\phi_t}, \quad W_t = W_{t-1} + k_t(P_{g,t}^* - \phi_t^\top W_{t-1}), \quad P_t = \frac{P_{t-1} - k_t \phi_t^\top P_{t-1}}{\lambda}$$
- **Contextual LinUCB (`BanditMetaController`):**
  $$a_t = \arg\max_{a \in \mathcal{A}_{\text{regime}}} \left(\hat{\theta}_a^\top c_t + \alpha \sqrt{c_t^\top A_a^{-1} c_t}\right), \quad \hat{\theta}_a = A_a^{-1} b_a$$
- **2-State Kalman Filter & 4-State Markov Chain:**
  $$F = \begin{bmatrix} 1 & \Delta t \\ 0 & 0.98 \end{bmatrix}, \quad P_{\text{esc}}(h) = \left(P^h\right)_{\text{cur},\,\text{SEVERE}} + \left(P^h\right)_{\text{cur},\,\text{VIRUS\_EMERGENCY}}$$

</details>

### Visual Benchmark Summary

![Immune-K Benchmark Summary](immune_k_congestion/results/immune_k_benchmark.png)

**How to Read This 4-Panel Chart:**
- **Panel (A) Execution Time (Top-Left):** Shorter bars = faster. Green (`Immune-K`) finishes in `15–66 ms` while `PSO-Valid` (red) and `GA-Valid` (purple) take `320–446 ms`.
- **Panel (B) Bumpy Cost Curve `S7` (Top-Right):** Lower bars = cheaper hourly fuel cost under non-smooth Valve-Point ripples + POZs (`Immune-K = $825.6/hr` beats every baseline).
- **Panel (C) Exact Power-Flow Calls on Log Scale (Bottom-Left):** Green (`Immune-K`) needs just **`4` calls** on S1, S3, S4 and **`4` calls** on 57-Bus S8 vs `169–310` for `SLSQP` and `477–901` for `PSO`.
- **Panel (D) Predictive Control `S10` (Bottom-Right):** Shows overload suffered *when demand jumps to the next step*. Reactive `SLSQP` (red) piles up **`12.27 MW`** total overload; Predictive `Immune-K` (green) stays nearly flat at **`0.33 MW`** (`-97.3%`).

### Verified Benchmark Tables

#### 1. Head-to-Head vs Literature Paper Algorithm *(Varghese et al., Franklin Open 12, 2025, 100303)*

| Scenario | Paper PSO (`pso_paper`) | **`Immune-K` (Ours)** | Speedup / Advantage |
|---|---|---|---|
| **S1 Base (`30 MW`) — Flawed Paper Metric** | Claimed `$637.60` (actual: `$817.45/hr`, **`False` feasible**, `0.0252 MW` receiving-end overload, unbilled slack, `1,301` evals / `1,083.2 ms`) | **`True` feasible, `$806.46/hr`, `0.0000` over, `4` evals / `18.3 ms`** (`18.1 ms` 5-seed mean) | Fixes 2 paper bugs · **`325x` fewer checks · `59x` faster** |
| **S1 Base (`30 MW`) — Corrected Paper PSO** | `True`, `$806.46/hr`, `1,301` evals / `1,119.4 ms` | **`True`, `$806.46/hr`, `4` evals / `18.3 ms`** | Same minimum cost · **`325x` fewer checks · `61x` faster** |
| **S3 `N-1` Outage (`12–13`)** | `True`, `$806.93/hr`, `1,301` evals / `1,229.4 ms` | **`True`, `$806.93/hr`, `4` evals / `43.0 ms`** | Identical optimum · **`325x` fewer checks · `28.6x` faster** |
| **S4 Peak (`1.15x`)** | `True`, `$924.10/hr`, `1,301` evals / `1,194.3 ms` | **`True`, `$923.94/hr`, `4` evals / `14.5 ms`, `cos=1.000` MemHit** | Cheaper cost · **`325x` fewer checks · `82x` faster** |
| **S6 Virus Crisis (`Out 12–13, 22 MW`)** | **`False` (`15.3436 MW` over remains, `$1,072.53`, `1,301` evals / `1,303.6 ms`)** | **`True` (`0.0000` over, `$1,029.09/hr`, `15.43 MW` CD8+ shed, `174.6 ms`)** | **ONLY surviving solver** |

#### 2. Multi-Seed S1 Statistical Comparison (`30 MW` Limit, 5 Seeds)

| Algorithm | Feasible | Mean Cost ± Std ($/hr) | Best Cost ($/hr) | Mean AC-NR Evals | Mean Time (ms) |
|---|---:|---:|---:|---:|---:|
| **Immune-K** | **5/5** | **$806.46 ± 0.00** | **$806.46** | **4.0** | **18.1** |
| **Immune-K (GA)** *(ablation)* | 5/5 | $806.46 ± 0.00 | $806.46 | 4.0 | 17.5 |
| SLSQP-OPF | 1/1 | $806.46 ± 0.00 | $806.46 | 205.0 | 84.6 |
| PSO-Valid | 5/5 | $806.48 ± 0.01 | $806.47 | 901.0 | 437.8 |
| GA-Valid | 5/5 | $807.97 ± 0.79 | $806.84 | 901.0 | 444.0 |

#### 3. Full Cross-Scenario Matrix (`S1`–`S9`, IEEE 30-Bus & IEEE 57-Bus)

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

#### 4. Dynamic Ramp (`S10`) & Online Learning Curve (`S11`)

- **`S10` Dynamic Load Ramp (`0.85x → 1.24x`, 7 transitions):** `6` autonomous preemptions cut next-step overload from **`12.274 MW` (Reactive)** to **`0.335 MW` (`-97.3%`)**.
- **`S11` Online Learning (`12` unseen regional shifts):** `DispatchPolicyLearner` cut prediction MAE from **`14.920 MW` (Ep `0–3`) → `2.622 MW` (Ep `8–11`)** (**`-82.4%`**; EMA `28.463 → 3.895 MW`), `12/12` feasible in `4` NR evals (`7.68–18.56 ms`).

> **Honest Caveats:** (1) On **IEEE 57-Bus (`S8`)**, `Immune-K` is `13.5x` faster and cheaper than `SLSQP-OPF` (`$42,019.38` vs `$42,023.09`) and `25x` faster than `PSO-Valid` (`786.8 ms` vs `19.9 s`), while `PSO-Valid` reached `$42,008.13` (`0.027%` lower) along the curved `140 MVA` reactive boundary. (2) During automated benchmarks without LM Studio/Ollama running locally, Timescale-2 calls routed via zero-token **OmniRoute (`:20128/api/v1`)**; with LM Studio running (`--test-tiers`), all 4 roles + low-limit failover ran locally (`1.4–2.4 s`).

---

## Plain-English Glossary ("Jargon → Simple Meaning")

| Term | Simple Meaning |
|---|---|
| **Power-Grid Congestion** | A power line carrying more electricity than its safe heat limit — like too many cars jamming one bridge. |
| **AC Newton-Raphson (`AC-NR`)** | The gold-standard physics equation solver computing exact voltages, losses, and wire flows across an AC grid. |
| **Slack Bus (`G1`)** | The "balancing tank" power plant that automatically absorbs losses and keeps total supply equal to total demand. *(Varghese et al. accidentally left this free in their math!)* |
| **`N-1` Contingency** | Testing whether the grid survives when 1 major transmission line suddenly trips offline. |
| **Valve-Point Ripple & POZ** | Real steam turbines have "sweet/bumpy spots" (`sin` cost ripples) and vibration dead zones (*Prohibited Operating Zones*) they must jump over cleanly. |
| **Kalman Filter** | A noise-cleaning tracker that estimates both *where* demand is now and *how fast* it is climbing. |
| **Markov Chain** | A transition table tracking probabilities like *"If we are in `MODERATE` stress now, what's the `%` chance we hit `SEVERE` next?"* |
| **Recursive Least Squares (`RLS`)** | A lightweight learning rule that updates a dispatch prediction matrix immediately after each solved scenario with zero retraining loop. |
| **Contextual LinUCB Bandit** | A smart strategy picker that tries solver settings, measures speed/cost rewards, and picks the best strategy for each situation. |
| **Cosine Poisoning Guard** | Compares demand vectors by angle (`cos >= 0.995`); blocks replaying old solutions when a local spike (`S4b`) hits a different bus. |

---

## Conclusion & Future Work

**Immune-K** demonstrates that pairing exact AC physics maps (`O(N^2)` Jacobians and Surrogate-QPs) with lightweight online learning (`RLS` + `LinUCB`), persistent SQLite memory, and Kalman–Markov predictive autonomy achieves **sub-20 ms speed**, **zero physical violations**, and **broad crisis resilience** — outperforming Varghese et al. (2025) Paper PSO, SQP, PSO, and GA across accuracy, feasibility, and runtime.

**Planned Next Steps:** Sparse CSC AC-NR scaling for **IEEE 118-Bus & 300-Bus**, multi-period storage ramp coupling, live Pandapower/SCADA streaming adapter, and journal submission.

---

## Complete Repository Files & What They Have (`immune_k_congestion/`)

### Core `Immune-K` Modules

| File | What It Contains |
|---|---|
| [loadflow_nr.py](immune_k_congestion/loadflow_nr.py) | Vectorized $O(N^2)$ AC Newton-Raphson solver (`run_pf`), network caching (`prepare_network`), Q-limits, $V_{\text{init}}$ warm start, and zero-probe exact sensitivities (`compute_ac_sensitivities`). |
| [bone_marrow.py](immune_k_congestion/bone_marrow.py) | Severity diagnoser, dynamic `ColonyPlan` allocator, and apoptotic clone pruning (`apoptosis_and_replenish`). |
| [queen_manager.py](immune_k_congestion/queen_manager.py) | `ThymusGate` ($T_{\text{reg}}$ bounds/ramp/POZ snap + AC-NR gate), `VerificationResult`, `evaluate_cost`, and `QueenAntManager` directional trails (`tau_up`/`tau_down`, $1/\text{MC}_g$). |
| [lymph_node_server.py](immune_k_congestion/lymph_node_server.py) | `AntigenDNA`, `CytokineBus` pub/sub backbone, and 7-table WAL-mode `SQLiteMemoryVault` with `Cosine >= 0.995` recall gate. |
| [predictive_cortex.py](immune_k_congestion/predictive_cortex.py) | Level-1 `LoadKalmanTracker`, Level-4 `RegimeMarkovChain`, immutable `PurposeCharter`, and autonomous `ConsciousnessCore`. |
| [learning_layer.py](immune_k_congestion/learning_layer.py) | Level-2 `ResidualLossLearner`, Level-3A `DispatchPolicyLearner` (RLS), Level-3B `BanditMetaController` (LinUCB), and `ImmuneLearningEngine`. |
| [immune_cells.py](immune_k_congestion/immune_cells.py) | `ImmuneKSolver` orchestrator (`MacrophageAgent`, `DendriticCell`, `NeutrophilCell`, `CD4HelperAgent`, `BCellWorkerSwarm`, `CD8KillerAgent`), Timescale-2 LLM advisory, and `predict_and_act()`. |
| [ai_cortex.py](immune_k_congestion/ai_cortex.py) | Pluggable L5 advisory contracts (`BaseAICortex`, `DeterministicExpertCortex`, `OpenAICompatibleCortex`, `UnifiedLLMRouterCortex`). |
| [llm_router.py](immune_k_congestion/llm_router.py) | 22-endpoint Multi-Tier LLM Router (`REGISTRY`, `TIER_CHAINS`, `configured_inventory()`, `--probe`, `--test-tiers`) connecting Local, SFP, OmniRoute, Free Cloud, & all 16 `.env` keys. |

### Benchmarks, Grid Cases, Tests & Config

| File | What It Contains |
|---|---|
| [baselines.py](immune_k_congestion/baselines.py) | Shared-`ThymusGate` `SLSQP-OPF`, `PSO-Valid`, and `GA-Valid` baselines plus `VALVE_TERMS_30` & `POZ_ZONES_30`. |
| [case30_pypower.py](immune_k_congestion/case30_pypower.py) | Exact PyPower `case30()` IEEE 30-bus data matching Varghese et al. (2025). |
| [case57_pypower.py](immune_k_congestion/case57_pypower.py) | PyPower `case57()` IEEE 57-bus data + generator cost coefficients. |
| [run_his_aco_ga_study.py](immune_k_congestion/run_his_aco_ga_study.py) | Master benchmark script (S1 5-seed, S1–S9, S10 Consciousness, S11 Learning Curve, Paper PSO comparison, OmniRoute audit). |
| [test_immune_k_suite.py](immune_k_congestion/test_immune_k_suite.py) | 8-test `unittest` suite covering NR/FD physics, POZ, SQLite + poisoning, Kalman+Markov+Consciousness, S1/S6/S7/S8, `predict_and_act()`, RLS/LinUCB learning, and router wiring. |
| [`.env.example`](immune_k_congestion/.env.example) & [`.gitignore`](immune_k_congestion/.gitignore) | Secret-free `.env` template (all 19 vars) and git ignore rules excluding `.env` & caches. |
| [immune_k_baseline.json](immune_k_congestion/.ecc/benchmarks/immune_k_baseline.json) | Machine-readable JSON benchmark baseline for regression tracking. |

### Literature Reproduction & Earlier Prototypes

| File | What It Contains |
|---|---|
| [ac_loadflow_5bus_original.py](immune_k_congestion/ac_loadflow_5bus_original.py) & [ac_loadflow_v2.py](immune_k_congestion/ac_loadflow_v2.py) | Original Stagg & El-Abiad 5-bus NR script & formatted IEEE 30-bus NR reporter. |
| [compare_paper_30bus.py](immune_k_congestion/compare_paper_30bus.py) | Table 3 / Table 4 / Fig. 3a verification script reproducing Varghese et al. (2025) inputs. |
| [congestion.py](immune_k_congestion/congestion.py) | `DispatchProblem`, `pso_paper` (`bill_slack=False/True`), `ga_baseline`, and initial `ImmuneCongestionManager`. |
| [mas_immune_agents.py](immune_k_congestion/mas_immune_agents.py) & [run_immune_benchmark.py](immune_k_congestion/run_immune_benchmark.py) | Earlier pure-CLONALG Two-Way MAS prototype & 5-scenario study kept for traceability. |

### Generated Artifacts in `immune_k_congestion/results/`

| File(s) | Contents |
|---|---|
| [immune_k_report.md](immune_k_congestion/results/immune_k_report.md), [immune_k_results.csv](immune_k_congestion/results/immune_k_results.csv), [immune_k_benchmark.png](immune_k_congestion/results/immune_k_benchmark.png) | Latest full `S1`–`S11` + Paper PSO Markdown report, CSV table, and 2x2 plot. |
| [immune_memory.db](immune_k_congestion/results/immune_memory.db) | Populated WAL SQLite DB (`21` memories, `31` runs, `31` learning episodes, `7` consciousness events, `30` recalls). |
| [mas_llm_trace.json](immune_k_congestion/results/mas_llm_trace.json), [llm_probe_results.json](immune_k_congestion/results/llm_probe_results.json) | Live multi-LLM audit trace and provider probe table. |
| [paper_vs_ours.md](immune_k_congestion/results/paper_vs_ours.md), [line_flows_30bus.csv](immune_k_congestion/results/line_flows_30bus.csv), [fig3_before_ours.png](immune_k_congestion/results/fig3_before_ours.png) | Base IEEE 30-bus verification table & Fig. 3a comparison against Varghese et al. (2025). |
| `results/his_aco_ga_*`, `results/immune_benchmark_report.md`, `results/fig_*.png`, `results/mas_message_log.json` | Historical benchmark logs & plots preserved for comparison. |

---

## How to Run Everything (5-Minute Hands-On Learning Lab + CLI)

### Step 1: Enter Folder & Install Core Math Dependencies

```bash
cd immune_k_congestion
pip install numpy scipy matplotlib
```

*(Optional for LLM Agents)* Copy `.env.example` to `.env` (gitignored) or launch LM Studio (`:1234`), Ollama (`:11434`), SFP Router (`:8787`), or OmniRoute (`:20128/api/v1`).

### Step 2: 5-Minute Hands-On Learning Lab (See Every Piece Work!)

1. **See all 8 guarantees pass in ~2–4 seconds** *(Physics, POZ safety, SQLite anti-poisoning, Kalman/Markov, Learning curve, and 22-endpoint Router)*:
   ```bash
   python -m unittest test_immune_k_suite.py -v
   ```
2. **See the overloaded grid problem directly** *(prints Line 15 at `37.00 MW > 30 MW` and matches Paper Table 4)*:
   ```bash
   python compare_paper_30bus.py
   ```
3. **Watch `Immune-K` fix it in 4 power-flow calls & print all 5 AI levels:**
   ```python
   from loadflow_nr import load_case30
   from lymph_node_server import LymphNodeServer
   from immune_cells import ImmuneKSolver

   case = load_case30()
   vault = LymphNodeServer(db_path="results/immune_memory.db", load_existing=True)
   solver = ImmuneKSolver(ln_server=vault, use_learning=True)

   # Fix live congestion + run online RLS & LinUCB update
   rep = solver.solve(case, scenario_id="QuickLab", line_limit=30.0, limit_mode="MW")
   print(f"Feasible={rep.feasible}, Cost=${rep.cost:.2f}/hr, NR Evals={rep.nr_evals}")
   print("5 AI Layers:", rep.extra["ai_layers"])

   # Test Level-4 Predictive Consciousness on a +5% load ramp
   dec, next_rep = solver.predict_and_act(case, case["bus"][:, 2] * 1.05, case["bus"][:, 3] * 1.05)
   print(f"Autonomous Intent={dec.intent}, EscRisk={dec.escalation_risk:.2f}")
   vault.vault.close()
   ```

### Step 3: Run Full Study, LLM Probes & Inspect SQLite Memory

```bash
# Run full S1-S11 benchmark, Paper PSO head-to-head & refresh plots/SQLite DB
python run_his_aco_ga_study.py

# Probe local / OmniRoute / free cloud LLM tiers (--all tests paid keys too)
python llm_router.py --probe --test-tiers

# Check SQLite memory, RLS sample count & Consciousness stats
python -c "from lymph_node_server import LymphNodeServer; ln=LymphNodeServer('results/immune_memory.db'); print(ln.vault.stats()); ln.vault.close()"
```
