# Immune-KS: A Damage-Aware, Forecast-Driven, Immune-Inspired Framework for Real-Time Power-Grid Congestion Management

<!-- KS: Krishna System. The protector who heals before the harm arrives. -->

**Immune-KS** clears transmission congestion the way the human immune system clears an infection. A fast innate response (the exact AC-sensitivity "neutrophil" re-dispatch) is verified by a thymus gate (exact AC Newton-Raphson). That is backed by memory (an SQLite antigen vault), adaptive escalation (a B-cell swarm and CD8 load isolation), **tissue-damage-aware healing margins** and a **forecast-driven executor** that heals before the next infection arrives. An optional AI slow loop re-tunes the executor only when an anomaly is detected.

Benchmarked against the base paper, **Varghese et al., "Congestion management in power grids using MAS and PSO", *Franklin Open* 12 (2025) 100303**, on the **same system and values**: PyPower `case30`, Table-1 costs, 30 MW line limit, NR load flow, and the paper's PSO (Table-2 settings).

---

## Headline results (paper-ready)

### 1. Static paper case: 30 seeds ([results/paper_headtohead.md](results/paper_headtohead.md))

| Method | Feasible (true AC) | Mean cost ($/hr) | AC load flows | Time (ms) |
|---|---:|---:|---:|---:|
| Paper PSO, as published (its own objective) | – | 637.88 | 1301 | 1108 |
| Paper PSO, as published (**true AC check**) | **17/30** | **818.36** | 1301 | 1108 |
| Paper PSO, corrected physics | 30/30 | 806.46 | 1301 | 1078 |
| **Immune-KS (ours)** | **30/30** | **806.46** | **4** | **20.9** |

- The paper's low objective comes from an **unbilled slack bus** and **sending-end-only flow checks**. Re-evaluated with real AC physics, its dispatch costs $818.36/hr and violates the line limit in 13 of 30 runs.
- Immune-KS reaches the **same global optimum as a correctly-modelled PSO** with **325× fewer AC load flows** and about 50× less time, deterministically (std 0.00).
- **Varying load (0.9×–1.2×, 10 seeds each):** equal or better cost at every level, with **4 vs 7551** AC load flows (PSO given 150 iterations).

### 1b. Case 2 (new): IEEE 57-bus, multi-line congestion ([results/case2_ieee57.md](results/case2_ieee57.md))

The base paper tests one case (30-bus, one congested line). Case 2 applies the paper's method unchanged to a larger system with **two congested lines** (8-9 at 127%, 1-15 at 106%; uniform 140 MW limit, case57 costs). The voltage band is 0.93–1.07 pu for all methods, because standard case57 already sits at 0.936 pu on bus 31.

| Method (10 seeds) | Feasible (true AC) | Mean cost ($/hr) | Std | AC load flows | Time (ms) |
|---|---:|---:|---:|---:|---:|
| Paper PSO, as published (its own objective) | – | 18,251.85 | 285.30 | 1301 | 7,854 |
| Paper PSO, as published (**true AC check**) | **0/10** | **86,048.60** | 2,286.34 | 1301 | 7,854 |
| Paper PSO, corrected physics | 10/10 | 42,029.87 | 16.58 | 1301 | 9,770 |
| **Immune-KS (ours)** | **10/10** | **42,015.73** | **0.00** | **5** | **35** |

| Load | Immune-KS: feasible / cost | Paper PSO (corrected): feasible / cost |
|---:|---|---|
| 0.95× | 3/3, **$39,257.68** | 3/3, $39,302.44 |
| 1.00× | 10/10, **$42,015.73** | 10/10, $42,029.87 |
| 1.05× | **3/3, $46,117.49** | **1/3**, $47,182.83 |

On the bigger system the paper's published method **fails every run** under real physics, with lines at about 201% loading. The corrected PSO is **costlier at every load level**, and at 1.05× load it finds a feasible dispatch in only 1 of 3 runs. Immune-KS is deterministic, always feasible and cheapest, and about 280× faster.

### 2. Tissue-damage healing margin ([results/healing_study.md](results/healing_study.md))

Each line gets a damage score from stress, fragility at +5% load, and infection history. The safety margin goes only where the tissue is damaged.

| Policy (5% budget) | Extra cost | Overload if load grows +5% (no re-dispatch) |
|---|---:|---:|
| No margin | +$0.00 | 0.06 MW |
| Uniform margin on all lines | +$2.32 | 0.00 MW |
| **Damage-based margin (ours)** | **+$0.42** | **0.00 MW** |
| Paper PSO dispatch | +$10.99 | 9.35 MW |

The damage-based margin buys the same +5% resilience at **about 1/5 the cost** of a uniform margin.

### 3. Dynamic multi-seed study: 10 randomized scenarios ([results/dynamic_study.md](results/dynamic_study.md))

Each scenario has a load ramp with SCADA noise, a sudden +8–12% jump, a +10–14 MW local spike at a random bus, and a random line outage (5 different lines across seeds). Scenarios are drawn so congestion stays clearable by re-dispatch, as in the base paper. Dispatch is held until the next load arrives (forward overload).

| Method | Forward overload (MW), mean ± std | Steps overloaded /14 | Cost ($/hr) | Fast loop (ms) |
|---|---:|---:|---:|---:|
| Paper PSO (reactive) | 25.08 ± 19.53 | 8.3 | 831.37 | 1148 |
| Immune-KS (reactive) | 26.04 ± 20.75 | 8.2 | 833.35 | 30 |
| **Immune-KS Adaptive executor (final)** | **10.56 ± 2.56** | **2.2** | 847.99 | 74 |
| Adaptive + LLM slow loop | 16.23 ± 13.09 | 1.9 | 850.23 | 99 (+3.1 s AI, off the critical path) |

- **−57.9% forward overload vs the paper's PSO** (paired Wilcoxon, p = 0.002). It is better on all 10 seeds, for about +2% cost, and the fast loop is about 15× faster.
- No method shed load, and every method had zero overload at decision time. The gain comes purely from **foresight**: Kalman forecast, envelope healing and anomaly adaptation.
- **The AI adapter is not better than the rule adapter** (p = 0.44): it is worse on 3 of 10 seeds and equal or slightly better on the rest. The final version therefore uses the **rule adapter by default**. The LLM stays an optional, non-blocking slow loop with automatic rule fallback.

---

## Final algorithm (what runs every dispatch step)

```mermaid
flowchart LR
    S["SCADA load (t)"] --> K["Kalman forecast + per-bus error band"]
    K --> A{"Anomaly?<br/>LOAD_JUMP / LOCAL_SPIKE /<br/>TOPOLOGY / SOLVER_DISTRESS"}
    K --> H{"Current dispatch safe now<br/>AND for forecast envelope?"}
    H -->|yes| HOLD["HOLD (no generator hunting)"]
    H -->|no| P["PREEMPTIVE_HEAL:<br/>Immune-KS reflex (4 NR) +<br/>tissue-damage margins on envelope"]
    P -->|unsafe today| C["CURE_NOW (full Immune-KS,<br/>B-cell swarm / CD8 if needed)"]
    A -->|yes| AD["Adapter (rules; optional LLM)<br/>re-tunes margin, band, horizon<br/>-> applies next step, decays after calm"]
```

| Biology | Engineering | File |
|---|---|---|
| Neutrophil + dendritic cell | AC-Jacobian sensitivities + LP/surrogate-QP re-dispatch (about 4 NR) | [immune_cells.py](immune_cells.py), [loadflow_nr.py](loadflow_nr.py) |
| Thymus | Exact AC verification (both-end MW limits, billed slack, V limits) | [queen_manager.py](queen_manager.py) |
| Immune memory | SQLite antigen vault (cosine ≥ 0.995 recall) | [lymph_node_server.py](lymph_node_server.py) |
| B-cell swarm / CD8 | GA/DE/ACO escalation for non-smooth cases; minimal load isolation | [immune_cells.py](immune_cells.py) |
| Tissue-damage assessment | Per-line damage → targeted healing margin; reflex mode (no escalation) | [tissue_damage.py](tissue_damage.py) |
| Anticipatory immunity | Forecast-envelope executor + anomaly-adaptive tuning | [adaptive_executor.py](adaptive_executor.py) |

### Reproduce

```bash
python -m pytest test_immune_k_suite.py -q        # 9 tests
python paper_headtohead.py                        # static + varying-load vs paper (30 seeds)
python case2_ieee57.py 10                         # Case 2: IEEE 57-bus multi-line congestion vs paper PSO
python healing_study.py                           # damage-based vs uniform margins
python dynamic_study.py 10 --no-llm               # 10-seed dynamic study (drop --no-llm to include the LLM loop)
```

### Honest limitations

- Two test systems (IEEE 30-bus and 57-bus). The dynamic and healing studies were run on the 30-bus case only.
- "4 vs 1301 AC load flows" does not count the small LP/QP solves inside Immune-KS. Wall-clock time is the fairer speed metric.
- The adaptive executor costs about 2% more than reactive dispatch; that is the price of foresight.
- The anomaly detector raises some false positives (for example, reverse LOAD_JUMP after a jump settles).
- The LLM adapter gave no measurable benefit over rules (10 seeds).

---

## Extended benchmark suite (S1–S11, earlier version)

The following sections document the full 5-level framework and the earlier S1–S11 benchmark suite.


## 5-Level Hierarchical AI Architecture

Unlike detached "LLM wrapper" architectures, **Immune-KS** embeds specialized AI paradigms at their exact mathematical level inside the control loop, enforcing a strict **Timescale-1 (`<20 ms`) / Timescale-2 (`seconds`)** boundary:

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

![Immune-KS Benchmark Summary](results/immune_k_benchmark.png)

### 1. Direct Comparison vs Literature Paper Algorithm (Varghese et al., *Franklin Open* 2025)

| Scenario | Paper PSO (`pso_paper`) | `Immune-KS` (Ours) | Speed & Accuracy Advantage |
|---|---|---|---|
| **S1 Base (`30 MW`) — Flawed Paper Claim** | Claimed `$637.60` (actual: `$817.45`, **`False` feasible**, `0.025 MW` receiving-end overload, unbilled slack, `1,301` evals / `1,083.2 ms`) | **`True` feasible, `$806.46/hr`, `0.000` over, `4` evals / `18.3 ms`** | Fixes unbilled-slack + 1-end flaws; **`325x` fewer NR calls, `59x` faster** |
| **S1 Base (`30 MW`) — Corrected Paper PSO** | `True`, `$806.46/hr`, `1,301` evals / `1,119.4 ms` | **`True`, `$806.46/hr`, `4` evals / `18.3 ms` (`18.1 ms` 5-seed mean)** | Identical global AC-OPF floor, **`325x` fewer NR evals, `61x` faster** |
| **S3 `N-1` Outage (`12–13`)** | `True`, `$806.93/hr`, `1,301` evals / `1,229.4 ms` | **`True`, `$806.93/hr`, `4` evals / `43.0 ms`** | Identical optimum, **`325x` fewer NR evals, `28.6x` faster** |
| **S4 Peak (`1.15x`)** | `True`, `$924.10/hr`, `1,301` evals / `1,194.3 ms` | **`True`, `$923.94/hr`, `4` evals / `14.5 ms`, `cos=1.000` MemHit** | Cheaper cost, **`325x` fewer evals, `82x` faster** |
| **S6 Virus Crisis (`Out 12–13, 22 MW`)** | **`False` feasible (`15.34 MW` over, `$1,072.53`, `1,301` evals / `1,303.6 ms`)** | **`True` feasible, `0.000` over, `$1,029.09/hr`, `15.43 MW` CD8+ shed (`174.6 ms`)** | **Rescues unsolvable congestion** where Paper PSO collapses |

### 2. Multi-Seed & Full Cross-Scenario Suite (`S1`–`S9`, IEEE 30-Bus & 57-Bus)

- **S1 (5 seeds):** `Immune-KS` **`5/5` `$806.46 ± 0.00/hr`, `4.0` evals (`18.1 ms`)** vs `SLSQP-OPF` `205 evals (84.6 ms)`, `PSO-Valid` `901 evals (437.8 ms)`, `GA-Valid` `$807.97 ± 0.79 (444.0 ms)`.
- **S2 (`30 MVA`) / S5 (`Outage 6-8 + 1.20x`):** Only `Immune-KS + CD8` achieves `0.0000` violations (`S2: $933.43/hr, 2.74 MW shed`; `S5: $953.19/hr, Vmin=0.9599 pu` vs `SLSQP`/`PSO`/`GA` collapsing to `Vmin=0.830–0.833 pu`).
- **S4b (`Bus-12 +35 MW Spike`):** `cos = 0.8735 < 0.995` blocks stale recall (`mem_hit=False`) and adapts cleanly (`$948.02/hr`, `5` evals, `17.9 ms`).
- **S7 (`Non-Smooth Valve-Point + POZ`):** `Immune-KS` **`$825.61/hr` (`135` evals, `66.1 ms`)** vs `PSO-Valid` `$840.64` (`320.3 ms`), `GA-Valid` `$844.05` (`326.4 ms`), `SLSQP-OPF` `$860.54` (`90.8 ms`).
- **S8 (`IEEE 57-Bus, 140 MVA`):** `Immune-KS` **`4` evals (`$42,019.38/hr`, `786.8 ms`)** vs `SLSQP-OPF` (`310` evals, `$42,023.09`, `10,649.9 ms`), `PSO-Valid` (`477` evals, `$42,008.13`, `19,917.2 ms`), `GA-Valid` (`$42,651.86`, `24,878.2 ms`).
- **S9 (`SQLite Cross-Session Replay 1.08x`):** `mem_hit=True (cos=1.00000)`, **`$867.50/hr`, `4` evals, `63.7 ms`**.

### 3. Level-2/3 Online Learning Curve (`S11`: 12 Unseen Shifted Loads)

| Metric | Early Cold Episodes (`Ep 0–3`) | Late Learned Episodes (`Ep 8–11`) | Improvement |
|---|---:|---:|---|
| **`DispatchPolicyLearner` Mean MAE** | `14.920 MW` | **`2.622 MW`** | **`-82.4%` error reduction** |
| **EMA MAE Trajectory** | `28.463 → 16.828 MW` | `5.618 → 3.895 MW` | Continuous monotonic drop across shifted buses |
| **Feasibility / Speed** | `4/4` (`4` evals each) | `4/4` (`4` evals each, `9.3–15.0 ms`) | LinUCB converged cleanly between `KINETIC_FAST` & `BALANCED_IMMUNE` |

### 4. Predictive Kalman + Markov + Consciousness (`S10` Dynamic Load Ramp `0.85x → 1.24x`)

- **Autonomous Preemptive Interventions:** **`6 / 7` transitions** (`ConsciousnessCore` + `LoadKalmanTracker` + `RegimeMarkovChain`)
- **Cumulative Next-Step Forward Overload:** **`Immune-KS = 0.335 MW`** (`0.00, 0.00, 0.15, 0.00, 0.05, 0.13, 0.00 MW`) vs **Reactive `SLSQP-OPF = 12.274 MW`** (`97.3%` reduction).

---

## Quickstart & Testing

```bash
# 1. Run 9-test Unit, Learning-Layer & Fault-Correction Suite
python -m unittest test_immune_k_suite.py -v

# 2. Run Full S1-S11 + Paper PSO + Free/OmniRoute LLM Study
python run_his_aco_ga_study.py

# 3. Probe Local / OmniRoute (:20128) / Free Cloud LLM Tiers
python llm_router.py --probe --test-tiers
```

*(Note: API keys reside strictly in the gitignored `.env` file and `DEEPSEEK_FREE_ONLY=1` is enforced so zero-token local/OmniRoute free models run first.)*
