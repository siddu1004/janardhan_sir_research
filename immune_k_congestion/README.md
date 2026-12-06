# Immune-K: 5-Level Hierarchical AI & Bio-Inspired Immune Framework for Power-Grid Congestion Management

**Immune-K** is a real-time AC Optimal Power Flow (AC-OPF), online-learning, and predictive autonomous control framework inspired by the **Human Adaptive Immune System**, **Queen Ant Stigmergy**, **Recursive Least Squares + Contextual LinUCB Learning**, **Kalman + Markov Foresight**, and a **Purpose-Bound Consciousness Core**, backed by a WAL-mode **SQLite Immune Memory Vault** and zero-token **Local / OmniRoute Free LLM MAS**.

Across IEEE 30-Bus (`S1`–`S7`, `S9`–`S11`), IEEE 57-Bus (`S8`), and direct head-to-head comparison against the reference literature algorithm (**Varghese et al., *Franklin Open* 12 (2025) 100303 PSO**), **Immune-K** delivers:

- **325x fewer AC-NR evaluations & ~28x–61x faster convergence than Paper PSO (`Varghese et al. 2025`)**: `4` exact AC-NR calls (`18.1 ms` mean) vs `1,301` calls (`1,119.4 ms`) on `S1`, while exposing and eliminating Varghese et al.'s unbilled-slack + single-end flow flaws (`$637.60` claimed vs true `$817.45/hr`, receiving-end overloaded).
- **82.4% Online Learning Prediction Error Reduction (`S11`)**: `DispatchPolicyLearner` (Sherman-Morrison RLS) generalizes across unseen shifted load profiles where exact cosine lookup misses, dropping dispatch MAE from `14.920 MW` (Ep `0–3`) to `2.622 MW` (Ep `8–11`) in `< 0.1 ms` per step while `BanditMetaController` (LinUCB) adapts solver hyper-policies online.
- **100% Emergency Feasibility (`S2`, `S5`, `S6`)**: Confirmed **CD8+ Virus Isolator** minimal constant-PF load shedding & $dV_m$ voltage rescue saves IEEE 30-bus $V_{\min}$ from `0.830 pu` collapse to `0.9599 pu`, whereas Paper PSO, `SLSQP-OPF`, `PSO-Valid`, and `GA-Valid` all fail.
- **Lowest Non-Smooth Valve-Point + POZ Cost (`S7`)**: **`$825.61/hr`** (`66.1 ms`, `135` NR calls) vs `$840.64/hr` (`PSO-Valid`), `$844.05/hr` (`GA-Valid`), and `$860.54/hr` (`SLSQP-OPF`).
- **97.3% Preemptive Dynamic Overload Reduction (`S10`)**: `0.335 MW` cumulative forward overload over a 7-step load ramp with Kalman+Markov autonomous preemption (`6` interventions) vs `12.274 MW` under standard reactive OPF.
- **IEEE 57-Bus Speedup (`S8`)**: **`4` AC-NR calls (`$42,019.38/hr`, `786.8 ms`)** vs `SLSQP-OPF` (`310` evals, `10,649.9 ms`) and `PSO-Valid` (`477` evals, `19,917.2 ms`).

---

## 5-Level Hierarchical AI Architecture

Unlike detached "LLM wrapper" architectures, **Immune-K** embeds specialized AI paradigms at their exact mathematical level inside the control loop, enforcing a strict **Timescale-1 (`<20 ms`) / Timescale-2 (`seconds`)** boundary:

```mermaid
flowchart TB
    SCADA["Noisy SCADA Telemetry (Pd, Qd, N-1 Outages)"] --> L1
    subgraph L1["Level 1 — Sensory & Predictive State AI (<0.2 ms)"]
        KAL["LoadKalmanTracker (2-state/bus denoiser & ramp velocity)<br/>+ Cosine >= 0.995 Anomaly / Poisoning Gate"]
    end
    L1 --> L2
    L1 --> L4
    subgraph L2["Level 2 — Physics Surrogate & Sensitivity AI (~1-3 ms)"]
        DC["DendriticCell: O(N^2) AC-NR Jacobian (S_pf, S_sf, dVm, dPs)<br/>NeutrophilCell: Bounded HiGHS LP & Surrogate-QP + ResidualLossLearner"]
    end
    subgraph L3["Level 3 — Online Learning & Adaptation Layer (<0.5 ms, SQLite-Persisted)"]
        RLS["3A. DispatchPolicyLearner: Sherman-Morrison RLS Policy Net (unseen loads)<br/>3B. BanditMetaController: Contextual LinUCB Solver Policy Selector"]
    end
    subgraph L4["Level 4 — Cognitive Executive & Autonomous Will (~1 ms)"]
        MIND["RegimeMarkovChain (4-state transition matrix)<br/>+ ConsciousnessCore (PurposeCharter, 4 drives, 5 autonomous intents)"]
    end
    subgraph L5["Level 5 — Multi-Agent Deliberation, Verification & Safety"]
        MAS["Role MAS: GeneratorAgent, CD4Helper, CD8Killer, ComplianceAuditor<br/>Local (:1234/:11434) -> SFP (:8787) -> OmniRoute (:20128) Free -> Free Cloud"]
        GATE["ThymusGate: Hard Treg Bounds, POZ Snap & Exact AC-NR Veto"]
    end

    L2 <--> L3
    L4 -->|"Autonomous Intent"| L2
    L2 -->|"Non-Smooth VP+POZ / Crisis"| BCELL["BCellWorkerSwarm + QueenAntManager (tau_up/tau_down, 1/MCg) + CD8+"]
    BCELL --> GATE
    L2 --> GATE
    GATE -->|"Certified Dispatch"| DB[("SQLite WAL DB: immune_memory.db<br/>7 Persistent Tables")]
    GATE -.->|"Async Audit"| MAS
    DB --> L3
    DB --> L4
```

### Biological-to-Engineering & AI Level Map

| Level & Biological Analog | Core Components & Mathematical AI Mechanism | Source File |
|---|---|---|
| **L1: Sensory Surveillance** | `LoadKalmanTracker` (vectorized `[level, ramp]` filter), `MacrophageAgent`, Cosine $\ge 0.995$ poisoning detector | [predictive_cortex.py](predictive_cortex.py), [immune_cells.py](immune_cells.py) |
| **L2: Antigen Presentation & Surrogate Physics** | $O(N^2)$ AC-NR Jacobian (`run_pf`, `compute_ac_sensitivities`), HiGHS LP & Trust-Region Surrogate-QP (`NeutrophilCell`), `ResidualLossLearner` | [loadflow_nr.py](loadflow_nr.py), [immune_cells.py](immune_cells.py), [learning_layer.py](learning_layer.py) |
| **L3: Online Learning Layer** | **3A:** `DispatchPolicyLearner` (14-feature invariant RLS policy predictor persisting `W, P`) <br>**3B:** `BanditMetaController` (6-feature Contextual LinUCB choosing `KINETIC_FAST` / `BALANCED_IMMUNE` / `EXPLORATORY_IMMUNE` / `NONSMOOTH_ELITE`) | [learning_layer.py](learning_layer.py) |
| **L4: Executive Consciousness** | `RegimeMarkovChain` + `ConsciousnessCore` governed by immutable `PurposeCharter` (`Safety > Cost > Foresight`) over 5 self-initiated intents (`predict_and_act`) | [predictive_cortex.py](predictive_cortex.py) |
| **L5: Thymus Verification & Multi-LLM MAS** | `ThymusGate` (POZ snap, slack/V/thermal AC-NR veto), `BoneMarrow` (apoptosis), `QueenAntManager` (directional stigmergy), `UnifiedLLMRouterCortex` + `LLMRouter` | [queen_manager.py](queen_manager.py), [bone_marrow.py](bone_marrow.py), [ai_cortex.py](ai_cortex.py), [llm_router.py](llm_router.py) |
| **Persistent Vault** | WAL SQLite (`antigen_memories`, `immune_runs`, `markov_transitions`, `consciousness_log`, `learned_policy_models`, `bandit_arms`, `learning_episodes`) | [lymph_node_server.py](lymph_node_server.py) |

---

## Verified Benchmark Results

![Immune-K Benchmark Summary](results/immune_k_benchmark.png)

### 1. Direct Comparison vs Literature Paper Algorithm (Varghese et al., *Franklin Open* 2025)

| Scenario | Paper PSO (`pso_paper`) | `Immune-K` (Ours) | Speed & Accuracy Advantage |
|---|---|---|---|
| **S1 Base (`30 MW`) — Flawed Paper Claim** | Claimed `$637.60` (actual: `$817.45`, **`False` feasible**, `0.025 MW` receiving-end overload, unbilled slack, `1,301` evals / `1,083.2 ms`) | **`True` feasible, `$806.46/hr`, `0.000` over, `4` evals / `18.3 ms`** | Fixes unbilled-slack + 1-end flaws; **`325x` fewer NR calls, `59x` faster** |
| **S1 Base (`30 MW`) — Corrected Paper PSO** | `True`, `$806.46/hr`, `1,301` evals / `1,119.4 ms` | **`True`, `$806.46/hr`, `4` evals / `18.3 ms` (`18.1 ms` 5-seed mean)** | Identical global AC-OPF floor, **`325x` fewer NR evals, `61x` faster** |
| **S3 `N-1` Outage (`12–13`)** | `True`, `$806.93/hr`, `1,301` evals / `1,229.4 ms` | **`True`, `$806.93/hr`, `4` evals / `43.0 ms`** | Identical optimum, **`325x` fewer NR evals, `28.6x` faster** |
| **S4 Peak (`1.15x`)** | `True`, `$924.10/hr`, `1,301` evals / `1,194.3 ms` | **`True`, `$923.94/hr`, `4` evals / `14.5 ms`, `cos=1.000` MemHit** | Cheaper cost, **`325x` fewer evals, `82x` faster** |
| **S6 Virus Crisis (`Out 12–13, 22 MW`)** | **`False` feasible (`15.34 MW` over, `$1,072.53`, `1,301` evals / `1,303.6 ms`)** | **`True` feasible, `0.000` over, `$1,029.09/hr`, `15.43 MW` CD8+ shed (`174.6 ms`)** | **Rescues unsolvable congestion** where Paper PSO collapses |

### 2. Multi-Seed & Full Cross-Scenario Suite (`S1`–`S9`, IEEE 30-Bus & 57-Bus)

- **S1 (5 seeds):** `Immune-K` **`5/5` `$806.46 ± 0.00/hr`, `4.0` evals (`18.1 ms`)** vs `SLSQP-OPF` `205 evals (84.6 ms)`, `PSO-Valid` `901 evals (437.8 ms)`, `GA-Valid` `$807.97 ± 0.79 (444.0 ms)`.
- **S2 (`30 MVA`) / S5 (`Outage 6-8 + 1.20x`):** Only `Immune-K + CD8` achieves `0.0000` violations (`S2: $933.43/hr, 2.74 MW shed`; `S5: $953.19/hr, Vmin=0.9599 pu` vs `SLSQP`/`PSO`/`GA` collapsing to `Vmin=0.830–0.833 pu`).
- **S4b (`Bus-12 +35 MW Spike`):** `cos = 0.8735 < 0.995` blocks stale recall (`mem_hit=False`) and adapts cleanly (`$948.02/hr`, `5` evals, `17.9 ms`).
- **S7 (`Non-Smooth Valve-Point + POZ`):** `Immune-K` **`$825.61/hr` (`135` evals, `66.1 ms`)** vs `PSO-Valid` `$840.64` (`320.3 ms`), `GA-Valid` `$844.05` (`326.4 ms`), `SLSQP-OPF` `$860.54` (`90.8 ms`).
- **S8 (`IEEE 57-Bus, 140 MVA`):** `Immune-K` **`4` evals (`$42,019.38/hr`, `786.8 ms`)** vs `SLSQP-OPF` (`310` evals, `$42,023.09`, `10,649.9 ms`), `PSO-Valid` (`477` evals, `$42,008.13`, `19,917.2 ms`), `GA-Valid` (`$42,651.86`, `24,878.2 ms`).
- **S9 (`SQLite Cross-Session Replay 1.08x`):** `mem_hit=True (cos=1.00000)`, **`$867.50/hr`, `4` evals, `63.7 ms`**.

### 3. Level-2/3 Online Learning Curve (`S11`: 12 Unseen Shifted Loads)

| Metric | Early Cold Episodes (`Ep 0–3`) | Late Learned Episodes (`Ep 8–11`) | Improvement |
|---|---:|---:|---|
| **`DispatchPolicyLearner` Mean MAE** | `14.920 MW` | **`2.622 MW`** | **`-82.4%` error reduction** |
| **EMA MAE Trajectory** | `28.463 → 16.828 MW` | `5.618 → 3.895 MW` | Continuous monotonic drop across shifted buses |
| **Feasibility / Speed** | `4/4` (`4` evals each) | `4/4` (`4` evals each, `9.3–15.0 ms`) | LinUCB converged cleanly between `KINETIC_FAST` & `BALANCED_IMMUNE` |

### 4. Predictive Kalman + Markov + Consciousness (`S10` Dynamic Load Ramp `0.85x → 1.24x`)

- **Autonomous Preemptive Interventions:** **`6 / 7` transitions** (`ConsciousnessCore` + `LoadKalmanTracker` + `RegimeMarkovChain`)
- **Cumulative Next-Step Forward Overload:** **`Immune-K = 0.335 MW`** (`0.00, 0.00, 0.15, 0.00, 0.05, 0.13, 0.00 MW`) vs **Reactive `SLSQP-OPF = 12.274 MW`** (`97.3%` reduction).

---

## Quickstart & Testing

```bash
# 1. Run 7-test Unit, Learning-Layer & Fault-Correction Suite
python -m unittest test_immune_k_suite.py -v

# 2. Run Full S1-S11 + Paper PSO + Free/OmniRoute LLM Study
python run_his_aco_ga_study.py

# 3. Probe Local / OmniRoute (:20128) / Free Cloud LLM Tiers
python llm_router.py --probe --test-tiers
```

*(Note: API keys reside strictly in the gitignored `.env` file and `DEEPSEEK_FREE_ONLY=1` is enforced so zero-token local/OmniRoute free models run first.)*
