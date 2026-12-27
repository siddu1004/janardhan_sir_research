# Immune-KS: A Damage-Aware, Forecast-Driven, Immune-Inspired Framework for Real-Time Power-Grid Congestion Management

<!-- KS: Krishna System. The protector who heals before the harm arrives. -->

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![IEEE 30 & 57 Bus](https://img.shields.io/badge/IEEE%20Grids-30%20%7C%2057%20%7C%20118%20%7C%20300--Bus-0f766e)](case30_pypower.py)
[![AC Newton-Raphson](https://img.shields.io/badge/Physics-Full%20AC--NR%20%2B%20Q--Limits-1d4ed8)](loadflow_nr.py)
[![SQLite WAL](https://img.shields.io/badge/Memory%20DB-SQLite%20WAL%20(7%20Tables)-4b5563)](lymph_node_server.py)
[![Tests](https://img.shields.io/badge/Tests-14%2F14%20Passing-16a34a)](test_immune_k_suite.py)

> **What if a power grid could protect itself like the human body?** It would catch overloaded lines instantly, check every cure against real physics, put extra protection only where the tissue is weak, and heal *before* the next overload arrives.

Power lines overheat when too much electricity is pushed through one wire. This is **grid congestion**. **Immune-KS** clears it the way the immune system clears an infection:

- A fast **innate response** (exact AC-sensitivity re-dispatch) is checked by a **thymus** (full AC Newton-Raphson).
- It is backed by **memory** (SQLite antigen vault) and **adaptive escalation** (B-cell swarm, CD8 load isolation).
- **Tissue-damage healing margins** put protection only where it is needed.
- **Anticipatory immunity** (a forecast-driven executor) heals the grid one step ahead of the load.

It is benchmarked against the base paper, **Varghese et al., "Congestion management in power grids using MAS and PSO", *Franklin Open* 12 (2025) 100303**, on the paper's **exact system and values**: PyPower `case30`, Table-1 costs, 30 MW limit, NR load flow, and the paper's PSO with Table-2 settings. A second, harder case (IEEE 57-bus, two congested lines) is added because the paper studies only one.

---

## Scorecard: Paper PSO vs Immune-KS

| What we measured | Paper (MAS + PSO) | **Immune-KS** |
|---|---|---|
| Real cost on the paper's own case (true AC physics, 30 seeds) | $818.36/hr (the paper reports $639.87) | **$806.46/hr** |
| Feasible runs, 30-bus | 17/30 | **30/30** |
| Feasible runs, 57-bus (new Case 2) | **0/10** (lines at about 201%) | **10/10** |
| Power-flow solves per dispatch (30-bus / 57-bus two-congested-line case) | 1301 | **5 / 13** |
| Median time per dispatch, Immune-KS (30-bus / 57-bus two-congested-line case) | see paper tables | **13.9 ms / 57.6 ms** |
| Same answer on every run? | No (random swarm) | **Yes** (std 0.00) |
| Overload if load grows +5% after the cure | 9.35 MW | **0 MW** (+$0.42/hr margin) |
| Real hourly demand (England & Wales), 30 fresh seeds, generators not ramp-limited | reactive re-dispatch | **forward overload halved (p < 10⁻⁸)**; a forecast-equipped SLP with a 5% margin is level (5.66 vs 6.10 MW, Holm p = 0.055) |

> Numbers here summarise the manuscripts. Where anything in this repository differs from a manuscript, the manuscript and its cited commit are authoritative.


> **Reading paths:** for a **3-minute** view, read this scorecard and *How Immune-KS works in plain English*. For a **10-minute** view, add the two worked examples, the glossary and the 5-minute lab. For a **20-minute deep dive**, open the collapsible engineering panels.

---

## Headline results (paper-ready)

### 1. Case 1: the paper's case, IEEE 30-bus, 30 seeds ([results/paper_headtohead.md](results/paper_headtohead.md))

| Method | Feasible (true AC) | Mean cost ($/hr) | AC load flows | Time (ms) |
|---|---:|---:|---:|---:|
| Paper PSO, as published (its own objective) | – | 637.88 | 1301 | 770 |
| Paper PSO, as published (**true AC check**) | **17/30** | **818.36** | 1301 | 770 |
| Paper PSO, corrected physics | 30/30 | 806.46 | 1301 | 665 |
| **Immune-KS (ours)** | **30/30** | **806.46** | **4** | **14.4** |

- The paper's low objective comes from two modelling flaws: an **unbilled slack generator** and **checking only the sending end of each line**. Re-evaluated with real AC physics, its dispatch costs $818.36/hr and breaks the line limit in 13 of 30 runs.
- Immune-KS reaches the **same global optimum as a correctly modelled PSO** with **325× fewer AC load flows**, about 46× faster, and the same answer every run.
- **Varying load (0.9×–1.2×, 10 seeds each):** cost is equal at every level (within ±$0.15), with **4 vs 7551** AC load flows (PSO given 150 iterations).

### 2. Case 2 (new): IEEE 57-bus, multi-line congestion, 10 seeds ([results/case2_ieee57.md](results/case2_ieee57.md))

The paper's method is applied unchanged to a larger system with **two congested lines**: 8-9 at 127% and 1-15 at 106%, with a uniform 140 MW limit and case57 costs. The voltage band is 0.93–1.07 pu for all methods, because standard case57 already sits at 0.936 pu on bus 31.

| Method | Feasible (true AC) | Mean cost ($/hr) | Std | AC load flows | Time (ms) |
|---|---:|---:|---:|---:|---:|
| Paper PSO, as published (its own objective) | – | 18,251.85 | 285.30 | 1301 | 7,384 |
| Paper PSO, as published (**true AC check**) | **0/10** | **86,048.60** | 2,286.34 | 1301 | 7,384 |
| Paper PSO, corrected physics | 10/10 | 42,029.87 | 16.58 | 1301 | 8,697 |
| **Immune-KS (ours)** | **10/10** | **42,015.73** | **0.00** | **5** | **24** |

| Load | Immune-KS: feasible / cost | Paper PSO (corrected): feasible / cost |
|---:|---|---|
| 0.95× | 3/3, **$39,257.68** | 3/3, $39,302.44 |
| 1.00× | 10/10, **$42,015.73** | 10/10, $42,029.87 |
| 1.05× | **3/3, $46,117.49** | **1/3**, $47,182.83 |

On the bigger system the published method **fails every run**. The corrected PSO is **costlier at every load level** and finds a feasible dispatch in only 1 of 3 runs at 1.05× load.

### 3. Tissue-damage healing margin ([results/healing_study.md](results/healing_study.md))

Each line gets a **damage score** from three parts: stress (how overloaded it was before the cure), fragility (its loading under the cured dispatch if load grows +5%) and history (past infections in memory). The safety margin goes only to damaged tissue.

| Policy (5% budget) | Extra cost | Overload if load grows +5% (no re-dispatch) |
|---|---:|---:|
| No margin | +$0.00 | 0.06 MW |
| Uniform margin on every line | +$2.32 | 0.00 MW |
| **Damage-based margin (ours)** | **+$0.42** | **0.00 MW** |
| Paper PSO dispatch | +$10.99 | 9.35 MW |

The damage-based margin gives the same +5% resilience as a uniform margin at **about 1/5 of the cost**.


> **Early study, superseded.** The 10-scenario real-time comparison below predates the manuscript. Paper 1 reports a 30-fresh-seed study on real demand instead; use its numbers.

### 4. Real-time operation: 10 randomized dynamic scenarios ([results/dynamic_study.md](results/dynamic_study.md))

Each scenario has:
- a load ramp with SCADA noise;
- a sudden +8–12% jump at t=5;
- a +10–14 MW local spike at a random bus at t=8;
- a random line outage at t=10 (5 different lines across seeds).

Scenarios are drawn so congestion stays clearable by re-dispatch, as in the paper. A dispatch is held until the next load arrives, and we measure the **forward overload** it suffers.

| Method | Forward overload (MW), mean ± std | Steps overloaded /14 | Cost ($/hr) | Fast loop (ms) |
|---|---:|---:|---:|---:|
| Paper PSO (reactive) | 25.08 ± 19.53 | 8.3 | 831.37 | 1940 |
| Immune-KS (reactive) | 26.04 ± 20.75 | 8.2 | 833.35 | 45 |
| **Immune-KS adaptive executor (final)** | **10.56 ± 2.56** | **2.2** | 847.99 | 114 |
| Adaptive + LLM slow loop | 16.64 ± 13.43 | 1.9 | 848.73 | 140 (+3.6 s AI, off the critical path) |

- **−57.9% forward overload vs the paper's PSO** (paired Wilcoxon, p = 0.002). It is better on **all 10 seeds**, costs about 2% more, and runs about 17× faster.
- No method shed load, and no method had overload at decision time. The whole gain comes from **foresight**.
- **The LLM adapter is not better than the rule adapter** (p = 0.44; it is worse on 3 of 10 seeds). The final version uses **rules by default**. The LLM stays optional, non-blocking, and falls back to rules automatically.

---

## How Immune-KS works in plain English (the 60-second story)

Think of the grid as a body and an overloaded line as an infection.

1. **Macrophage (sensing).** An exact AC power flow finds which lines are *infected* (above 100%) or *in danger* (above 85%), and writes an "antigen signature" of the situation.
2. **Memory (CD4 helper + SQLite vault).** If the grid has seen almost this exact load shape before (cosine ≥ 0.995), the old cure is recalled instantly. A freak local spike looks different, so a stale cure is never replayed.
3. **Innate response (dendritic cell + neutrophil).** Other algorithms test thousands of random generator settings. Immune-KS reads the grid's exact physics once: *"raising generator 2 by 1 MW relieves line 15 by X MW at cost $Y"*. A small optimisation then finds the cheapest legal fix, in about 4 power flows.
4. **Thymus (safety lock).** No answer reaches the grid until full AC physics confirms zero overloads, safe voltages and slack limits, with both line ends checked and the slack generator billed. This is the check the base paper skipped.
5. **Adaptive escalation.** On bumpy cost curves (valve-point effects, forbidden zones), a **B-cell swarm** guided by **queen-ant trails** explores. If no generator move can save the grid, the **CD8 cell** cuts the smallest possible amount of load.
6. **Tissue-damage healing.** After the cure, stressed and fragile lines get a small extra margin and healthy lines get none, so protection is cheap.
7. **Anticipatory immunity (the final executor).** A Kalman forecast predicts the next load. If today's dispatch already survives the forecast, it is **held** (no generator hunting). Otherwise the grid is **healed for the forecast now**. Anomalies (load jumps, local spikes, line outages) widen the protection for the next steps, and it relaxes back after calm steps (homeostasis).

### What runs at every dispatch step (final algorithm)

```mermaid
flowchart LR
    S["SCADA load (t)"] --> K["Kalman forecast + per-bus error band"]
    K --> A{"Anomaly?<br/>LOAD_JUMP / LOCAL_SPIKE /<br/>TOPOLOGY / SOLVER_DISTRESS"}
    K --> H{"Current dispatch safe now<br/>AND for forecast envelope?"}
    H -->|yes| HOLD["HOLD (no generator hunting)"]
    H -->|no| P["PREEMPTIVE_HEAL:<br/>Immune-KS reflex (~4 NR) +<br/>tissue-damage margins on envelope"]
    P -->|unsafe today| C["CURE_NOW (full Immune-KS,<br/>B-cell swarm / CD8 if needed)"]
    A -->|yes| AD["Adapter (rules; optional LLM)<br/>re-tunes margin, band, horizon<br/>-> applies next step, decays after calm"]
```

### Paper vs Immune-KS: how they differ

| | Paper (MAS + PSO) | Immune-KS |
|---|---|---|
| Search | Random swarm, 50 particles × 25 iterations | Exact AC sensitivities + one small optimisation (deterministic) |
| Slack generator | Not billed (free) | Billed at its real output |
| Line check | Sending end only | Both ends |
| Final physics check | None | Thymus gate (full AC) |
| Memory | No | Yes (cosine-gated recall) |
| Plans ahead | No (reactive) | Yes (Kalman forecast + envelope healing) |
| Safety margin | None | Tissue-damage margin on weak lines only |
| Unsolvable congestion | Fails | Swarm escalation, then minimal load shedding |

---

## Two worked examples

### Example A: curing an immediate overload (paper case, line 12-13 at 37 MW > 30 MW)
1. **What's wrong?** The base power flow puts **37.00 MW** on line 12-13 (the paper's "line 15"), 7 MW over its 30 MW limit, at a cost of $862.04/hr.
2. **Macrophage:** flags branch 12-13 as *infected* (ratio 1.233) and checks memory (a cold miss).
3. **Dendritic cell + neutrophil:** read the exact AC sensitivities **once** (zero trial runs) and solve a small surrogate optimisation.
4. **Thymus:** verifies the new dispatch with full AC Newton-Raphson. That is **4 load flows in total, about 21 ms**. Overload goes from **7.00 MW to 0**, cost from **$862.04 to $806.46/hr**, and the cure is stored in memory.
5. **Paper's PSO on the same case:** it needs 1301 load flows. Its published dispatch actually costs $818.36/hr and still overloads a line in 13 of 30 runs.

### Example B: a day of surprises (dynamic study, seed 0)
The load ramps up, **jumps +10.5% at t=5**, gets a **+10.2 MW spike at bus 12 at t=8**, and **loses line 22-24 at t=10**.

| t | Immune-KS action | What it noticed |
|---:|---|---|
| 0 | PREEMPTIVE_HEAL | forecast envelope is tight, so heal ahead |
| 1–4 | HOLD | dispatch survives today and the forecast, so no generator moves |
| 5 | PREEMPTIVE_HEAL | LOAD_JUMP (+21 MW vs forecast), so protection is widened |
| 8 | PREEMPTIVE_HEAL | LOAD_JUMP + LOCAL_SPIKE at bus 12 |
| 9–10 | PREEMPTIVE_HEAL | LOAD_JUMP, then TOPOLOGY: line 22-24 lost |
| 11–13 | CURE_NOW | post-outage grid, then relaxes after calm steps |

Across the 14 steps the paper's PSO suffered 15.95 MW of forward overload. The Immune-KS adaptive executor suffered 11.28 MW with the rule adapter, or 8.45 MW with the LLM adapter (the trace shown above), while holding the generators steady on 4 steps.

---

<details>
<summary><strong>Deep technical architecture: 5-level engineering view, biology map, SQLite schema, LLM routing</strong></summary>

#### Two timescales
- **Timescale 1 (10–300 ms, CPU only):** exact AC-NR physics, Kalman filtering, surrogate optimisation, online learning, forecast-envelope healing and the thymus gate.
- **Timescale 2 (seconds, asynchronous, optional):** LLM agents audit decisions, explain CD8 actions and, in the adaptive executor, re-tune the protection settings after anomalies. They **never block** a dispatch.

```mermaid
flowchart TB
    SCADA["Noisy SCADA Telemetry (Pd, Qd, N-1 Outages)"] --> L1
    subgraph L1["Level 1 — Sensory & Predictive State (<0.2 ms)"]
        KAL["LoadKalmanTracker (2-state/bus [level, ramp])<br/>+ MacrophageAgent + Cosine >= 0.995 Poisoning Guard"]
    end
    L1 --> L2
    L1 --> L4
    subgraph L2["Level 2 — Physics Surrogate & Sensitivity (~1-3 ms)"]
        DC["DendriticCell: AC-NR Jacobian (S_pf, S_pt, dVm, dPs)<br/>NeutrophilCell: HiGHS LP & Trust-Region Surrogate-QP"]
    end
    subgraph L3["Level 3 — Online Learning (<0.5 ms, SQLite-persisted)"]
        RLS["DispatchPolicyLearner (RLS) + BanditMetaController (LinUCB)"]
    end
    subgraph L4["Level 4 — Foresight"]
        MIND["RegimeMarkovChain + ConsciousnessCore<br/>+ AdaptiveImmuneExecutor (forecast envelope, anomaly adaptation)"]
    end
    L2 <--> L3
    L4 -->|"heal ahead"| L2
    L2 -->|"smooth & feasible (4-5 NR)"| GATE
    L2 -->|"non-smooth or infeasible"| BCELL["B-Cell Swarm + QueenAntManager + BoneMarrow"]
    BCELL -->|"generation insufficient"| CD8["CD8+ minimal load shedding"]
    BCELL --> GATE
    CD8 --> GATE
    GATE["ThymusGate: exact AC-NR veto"] --> TD["TissueDamageAssessor: per-line healing margin"]
    TD --> DB[("SQLite WAL: results/immune_memory.db (7 tables)")]
    GATE -.->|"non-blocking audit"| MAS["Multi-LLM advisors (local first)"]
    DB --> L3
    DB --> L4
```

**Biology to engineering**

| Biological component | Role in Immune-KS | File |
|---|---|---|
| Macrophage | Classifies lines (>100% infected, ≥85% danger), voltage health, antigen signature | [immune_cells.py](immune_cells.py) |
| Dendritic cell | Exact AC Jacobian sensitivities with zero trial runs | [immune_cells.py](immune_cells.py), [loadflow_nr.py](loadflow_nr.py) |
| Neutrophil | First-responder LP + trust-region surrogate-QP | [immune_cells.py](immune_cells.py) |
| CD4 helper | Memory recall (cos ≥ 0.995) + learned policy seeds | [immune_cells.py](immune_cells.py), [lymph_node_server.py](lymph_node_server.py) |
| Queen ant | Directional pheromone trails weighted by 1/marginal cost | [queen_manager.py](queen_manager.py) |
| Bone marrow | Population sizing by severity + apoptosis of redundant clones | [bone_marrow.py](bone_marrow.py) |
| B-cell swarm | ACOR + DE + crossover + hypermutation for non-smooth costs | [immune_cells.py](immune_cells.py) |
| CD8 killer | Minimal constant-power-factor load shedding with voltage limits | [immune_cells.py](immune_cells.py) |
| Thymus | Hard bounds/ramp/POZ projection + final AC-NR verification | [queen_manager.py](queen_manager.py) |
| Tissue-damage assessment | Per-line damage → targeted healing margin; reflex mode | [tissue_damage.py](tissue_damage.py) |
| Anticipatory immunity | Forecast-envelope executor + anomaly-adaptive tuning | [adaptive_executor.py](adaptive_executor.py) |
| Lymph node | Pub/sub cytokine bus + WAL SQLite storage | [lymph_node_server.py](lymph_node_server.py) |

**SQLite schema (7 tables in `results/immune_memory.db`):**
- `antigen_memories`: load shape, optimal dispatch, warm-start voltages, cost.
- `immune_runs`: audit log of every solve.
- `markov_transitions`: regime transition counts.
- `consciousness_log`: executive decisions and rationale.
- `learned_policy_models`: RLS weights.
- `bandit_arms`: LinUCB matrices.
- `learning_episodes`: learning curve.

**LLM routing ([llm_router.py](llm_router.py), 22 endpoints).** Calls go to the cheapest tier available:
1. **Local:** LM Studio `:1234`, Ollama `:11434`, SFP `:8787`.
2. **OmniRoute:** zero-token free/combo models on `:20128`.
3. **Free-tier cloud:** Groq, Gemini, Cohere.
4. **16-key multi-cloud failover:** OpenAI, Anthropic, xAI Grok, Mistral, Ollama Cloud, Hugging Face, DeepInfra, Friendli, Hyperbolic, Featherless, Arcee, MorphLLM. DeepSeek is included with a free-only guard.

Paid providers are used only if their keys are configured in `.env`, which is gitignored; [`.env.example`](.env.example) is the empty template. `LLMRouter().configured_inventory()` returns a key-free audit of what is wired.

**Core equations**
- Sensitivity: $J(V)\,\Delta x = \text{RHS}_g$, $S_{pf} = \partial P_f / \partial P_g$; the slack response $\partial P_s/\partial P_g$ is billed.
- Damage score per line: $d_\ell = 0.5\,\text{stress}_\ell + 0.35\,\text{fragility}_\ell + 0.15\,\text{history}_\ell$. The margin is $m_\ell = m_{\max}\, d_\ell$.
- Forecast envelope: $\hat P_d^{t+h} + \sigma \cdot \max(\text{EMA}|P_d - \hat P_d|,\ 0.02\hat P_d)$. Hold if the dispatch is feasible now and in the envelope with $\max \text{loading} \le 1 - m/2$.
- RLS ($\lambda = 0.992$), contextual LinUCB, 2-state Kalman $F = [[1, \Delta t],[0, 0.98]]$, and Markov escalation risk $(P^h)_{\text{cur},\,\text{SEVERE}} + (P^h)_{\text{cur},\,\text{VIRUS}}$.

</details>

<details>
<summary><strong>Earlier benchmark suite S1–S11 (single-seed, pre-final version)</strong></summary>

These results come from the earlier 5-level version ([run_his_aco_ga_study.py](run_his_aco_ga_study.py), [results/immune_k_report.md](results/immune_k_report.md)). They compare against generic SLSQP / PSO / GA baselines. Where they overlap with the headline results above, **the headline results supersede them**.

| Scenario | Immune-KS | Baselines (SLSQP / PSO / GA) |
|---|---|---|
| S1 base, 30 MW (5 seeds) | 5/5, $806.46 ± 0.00, 4 evals, 18 ms | SLSQP $806.46 (205 evals); PSO $806.48 (901); GA $807.97 ± 0.79 |
| S2 base, 30 MVA | Feasible with CD8: $933.43, 2.74 MW shed | All infeasible (2.5–6.7 MVA over) |
| S3 N-1 outage 12-13 | $806.93, 4 evals, 43 ms | SLSQP $806.93; PSO $806.94; GA $809.20 |
| S4 peak 1.15× (memory hit) | $923.94, cos = 1.000, 4 evals | SLSQP $923.91; PSO $924.15 |
| S4b local spike bus 12 | Stale recall blocked (cos = 0.874), $948.02, 5 evals | SLSQP $947.99; PSO $948.22 |
| S5 outage 6-8 + 1.20× | Feasible with CD8: Vmin 0.9599 pu, 27.25 MW shed | All infeasible (Vmin 0.83 pu) |
| S6 outage 12-13, 22 MW | Feasible with CD8: $1,029.09, 15.43 MW shed | All infeasible (15–28 MW over) |
| S7 valve-point + POZ | **$825.61**, 135 evals, 66 ms | PSO $840.64; GA $844.05; SLSQP $860.54 |
| S9 SQLite replay 1.08× | Memory hit across sessions, $867.50, 4 evals | — |
| S10 single ramp 0.85×→1.24× | 0.335 MW forward overload | Reactive SLSQP 12.27 MW |
| S11 online learning, 12 unseen loads | RLS prediction MAE 14.9 → 2.6 MW | — |

Corrections from re-verification:
- **S8 (57-bus, 140 MVA)** was earlier reported as feasible in 4 evals. With the strict 0.94–1.06 pu band it is **not** feasible for any method, because case57 already violates the voltage band at bus 31. It is replaced by the rigorous **Case 2** above.
- The S11 early-episode error is inflated by a cold-start zero prediction.
- Comparing CD8 load shedding (S2, S5, S6) against baselines that cannot shed load is not like-for-like.

</details>

---

## Plain-English glossary

| Term | Simple meaning |
|---|---|
| **Congestion** | A line carrying more power than its safe heat limit, like too many cars on one bridge. |
| **AC Newton-Raphson (AC-NR)** | The gold-standard physics solver for voltages, losses and line flows in an AC grid. |
| **Slack bus** | The balancing power plant that absorbs losses and mismatch. *The base paper left its cost out, which is why its cost looked low.* |
| **Sending-end vs both-end flow** | Power at the start of a line differs from power at its end (losses). The paper checked only the start. |
| **N-1 contingency** | Can the grid survive when one line suddenly trips? |
| **Valve-point ripple / POZ** | Real turbines have bumpy cost curves and forbidden operating zones. |
| **Kalman filter** | Estimates both where demand is and how fast it is climbing. |
| **Forecast envelope** | Forecast load plus an uncertainty band learned from past forecast errors. |
| **Forward overload** | The overload a dispatch suffers when the *next* load arrives before the next re-dispatch. |
| **Tissue-damage score** | Per-line mix of stress, fragility and infection history that decides where safety margin goes. |
| **Homeostasis** | After calm steps, adapted protection settings decay back to defaults. |
| **Cosine poisoning guard** | Compares load shapes by angle (cos ≥ 0.995). A local spike looks different, so a stale cure is not replayed. |
| **RLS / LinUCB** | Lightweight online learning: a dispatch predictor, and a strategy picker that learns which solver setting works best. |
| **Paired Wilcoxon test** | A statistics test checking that "better on the same scenarios" is not luck (p < 0.05 means significant). |

---

## Tech stack

**No PyTorch, no TensorFlow, no GPU.** Everything runs at millisecond speed on a standard CPU.

| What it does | Tool | Why | Key files |
|---|---|---|---|
| Logic and agents | Python 3.10+ | Readable, modular agent classes | all `*.py` |
| Grid physics | NumPy | Vectorized AC power flow and Jacobians | [loadflow_nr.py](loadflow_nr.py) |
| Fast dispatch solvers | SciPy (HiGHS LP, SLSQP) | Cheapest legal generator moves in 1–3 ms | [immune_cells.py](immune_cells.py) |
| Memory | SQLite 3 (WAL) | Zero-setup persistent memory across restarts | [lymph_node_server.py](lymph_node_server.py) |
| Plots | Matplotlib (Agg) | PNG figures without a GUI | `*_study.py`, [paper_headtohead.py](paper_headtohead.py) |
| AI advisors | `urllib` (stdlib) | No SDK bloat; local-first 22-endpoint router | [llm_router.py](llm_router.py), [ai_cortex.py](ai_cortex.py) |
| Quality checks | `unittest` / `pytest` | 10 tests: physics, safety, memory, learning, healing, executor, router | [test_immune_k_suite.py](test_immune_k_suite.py) |

---

## Repository map

**Final algorithm and studies (paper-ready)**

| File | What it contains |
|---|---|
| [paper_headtohead.py](paper_headtohead.py) | Case 1: exact comparison with Varghese et al. (30 seeds + varying load) |
| [case2_ieee57.py](case2_ieee57.py) | Case 2: IEEE 57-bus multi-line congestion vs paper PSO (parallel seeds) |
| [healing_study.py](healing_study.py) | Damage-based vs uniform healing margins |
| [dynamic_study.py](dynamic_study.py) | 10-seed randomized dynamic study with Wilcoxon tests |
| [tissue_damage.py](tissue_damage.py) | `TissueDamageAssessor` + `heal()` (reflex-mode healing) |
| [adaptive_executor.py](adaptive_executor.py) | `AdaptiveImmuneExecutor`, `RuleAdapter`, `LLMAdapter` |

**Core Immune-KS modules**

| File | What it contains |
|---|---|
| [immune_cells.py](immune_cells.py) | `ImmuneKSolver` orchestrator and all immune cells; `predict_and_act()` |
| [queen_manager.py](queen_manager.py) | `ThymusGate` (per-line limits, AC-NR veto) and `QueenAntManager` |
| [loadflow_nr.py](loadflow_nr.py) | AC Newton-Raphson, network caching, exact sensitivities, case loaders |
| [lymph_node_server.py](lymph_node_server.py) | `AntigenDNA`, `CytokineBus`, 7-table `SQLiteMemoryVault` |
| [predictive_cortex.py](predictive_cortex.py) | `LoadKalmanTracker`, `RegimeMarkovChain`, `ConsciousnessCore` |
| [learning_layer.py](learning_layer.py) | RLS policy learner, LinUCB bandit, residual loss learner |
| [bone_marrow.py](bone_marrow.py) | Severity diagnosis, colony sizing, apoptosis |
| [ai_cortex.py](ai_cortex.py), [llm_router.py](llm_router.py) | LLM advisory contracts and the 22-endpoint router |

**Baselines, cases, tests and config:**
- [congestion.py](congestion.py): `DispatchProblem`, paper PSO (`bill_slack=False/True`), GA.
- [baselines.py](baselines.py): SLSQP / PSO / GA baselines, valve-point and POZ data.
- [case30_pypower.py](case30_pypower.py), [case57_pypower.py](case57_pypower.py): IEEE test cases.
- [test_immune_k_suite.py](test_immune_k_suite.py): the test suite.
- [`.env.example`](.env.example): empty key template (the real `.env` is gitignored).
- [run_his_aco_ga_study.py](run_his_aco_ga_study.py): earlier S1–S11 suite.
- [compare_paper_30bus.py](compare_paper_30bus.py): reproduces the paper's Tables 3–4.
- `mas_immune_agents.py`, `run_immune_benchmark.py`, `ac_loadflow_*.py`: earlier prototypes kept for traceability.

**Results (`results/`):**
- `paper_headtohead.*`, `case2_ieee57.*`, `healing_study.*`, `dynamic_study.*`: paper-ready results.
- `immune_k_report.md` and `immune_k_benchmark.png`: earlier suite.
- `immune_memory.db`: populated memory.
- `paper_vs_ours.md` and `fig3_before_ours.png`: base-case verification.

---

## How to run everything (5-minute lab)

```bash
pip install numpy scipy matplotlib pytest
cd immune_k_congestion
```

**1. See all 10 guarantees pass (about 5 s):**
```bash
python -m pytest test_immune_k_suite.py -q
```

**2. See the paper's overload problem** (line 12-13 at 37 MW > 30 MW, matches the paper's Table 4):
```bash
python compare_paper_30bus.py
```

**3. Watch Immune-KS fix it in a few power flows:**
```python
from loadflow_nr import load_case30
from lymph_node_server import LymphNodeServer
from immune_cells import ImmuneKSolver

case = load_case30()
vault = LymphNodeServer(db_path="results/immune_memory.db", load_existing=True)
solver = ImmuneKSolver(ln_server=vault, use_learning=True)
rep = solver.solve(case, scenario_id="QuickLab", line_limit=30.0, limit_mode="MW")
print(f"Feasible={rep.feasible}, Cost=${rep.cost:.2f}/hr, NR evals={rep.nr_evals}")

dec, nxt = solver.predict_and_act(case, case["bus"][:, 2] * 1.05, case["bus"][:, 3] * 1.05)
print(f"Autonomous intent={dec.intent}, escalation risk={dec.escalation_risk:.2f}")
vault.vault.close()
```

**4. Reproduce every paper result:**
```bash
python paper_headtohead.py             # Case 1: 30-bus vs paper (30 seeds + varying load)
python case2_ieee57.py 10              # Case 2: 57-bus vs paper (parallel, ~10 min)
python healing_study.py                # damage-based vs uniform margins
python dynamic_study.py 10 --no-llm    # 10-seed dynamic study (drop --no-llm to include the LLM loop)
python llm_router.py --probe           # optional: which LLM tiers are reachable
```

---

## The paper

**Draft manuscript:** [`paper/main.pdf`](paper/main.pdf) (IEEE two-column; LaTeX source in [`paper/`](paper/)). It covers both test cases (IEEE 30-bus and IEEE 57-bus), the healing and dynamic studies, a literature review with a gap table, and 34 verified references.

[`PAPER_PROMPT_ANTIGRAVITY.md`](PAPER_PROMPT_ANTIGRAVITY.md) is a self-contained brief for an AI writing assistant. It holds every final number, table, figure and caption, the method equations, the limitations and the reproducibility commands. Paste it to get an IEEE-format LaTeX draft.

---

## Honest limitations and future work

- **Test systems:** IEEE 30-bus and 57-bus. The dynamic and healing studies were run on 30-bus only. Next is IEEE 118-bus.
- **Cost vs corrected PSO:** equal on 30-bus, 0.03% cheaper on 57-bus. The decisive wins are feasibility, speed, determinism and foresight.
- **Load-flow counts:** "4 vs 1301" does not count Immune-KS's small LP/QP solves, so wall-clock time is the fairer speed metric.
- **Cost of foresight:** the adaptive executor costs about 2% more than reactive dispatch.
- **Anomaly detector:** raises some false positives (for example, a reverse LOAD_JUMP after a jump settles).
- **LLM adapter:** gave no measurable benefit over rules (10 seeds).
- **Planned:**
  - a standard AC-OPF solver (IPOPT) as an optimality reference;
  - a "PSO + same forecast" dynamic baseline;
  - a component ablation (memory, tissue damage, swarm, forecast);
  - an IEEE 118-bus case.
