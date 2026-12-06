# Prompt for Antigravity: write the Immune-KS research paper

> **How to use:** paste everything below the line into Antigravity, opened on this repository (`immune_k_congestion/`). All numbers are final, reproduced on `main`. The result files and figures are in `immune_k_congestion/results/`.

---

## ROLE AND TASK

You are an expert power-systems researcher and technical writer. Write a **complete, submission-ready research paper** on **Immune-KS**, an immune-inspired congestion management framework. Use **IEEE two-column LaTeX (`IEEEtran`, journal mode)** unless told otherwise. Produce:
1. `paper/main.tex` (full paper);
2. `paper/refs.bib`;
3. a `paper/figures/` folder that copies the figures listed below (do not redraw them);
4. a short `paper/README.md` explaining how to compile the paper.

## HARD RULES (do not break)

1. **Use only the numbers in this brief or in the files in `immune_k_congestion/results/`.** Never invent, round up or extrapolate results. If a number is missing, write `[TODO: value]`.
2. **No fabricated references.** Cite the base paper exactly as given. For any other citation (PSO, AC-OPF, Kalman filter, artificial immune systems, Wilcoxon test, IEEE test cases, PYPOWER), add a BibTeX entry only if you are certain it is real. Otherwise insert `\cite{TODO_xxx}` and list it in `paper/README.md` for the authors to fill in.
3. **Do not claim the LLM/AI layer improves performance.** It does not (p = 0.44). Present it as an optional, non-blocking advisory loop with automatic rule fallback. The **rule adapter is the final method**.
4. **Keep every limitation listed in Section L.** Reviewers respect honest papers.
5. Criticise the base paper's modelling **factually and respectfully**: "the published objective omits the slack generator's cost and checks only sending-end flows". No attacks.
6. Units: MW, $/hr, pu, ms. Name the method **Immune-KS** everywhere.

---

## A. TITLE (pick one or improve it)

1. *Immune-KS: A Damage-Aware, Forecast-Driven, Immune-Inspired Framework for Real-Time Power-Grid Congestion Management*
2. *Physics-Exact Immune-Inspired Congestion Management with Tissue-Damage Healing and Anticipatory Re-Dispatch*

## B. ABSTRACT: claims to include (150–250 words)

- **Problem:** transmission congestion relief by generator re-dispatch. The base paper (MAS + PSO, Varghese et al., 2025) reports a low cost, but its objective omits the slack generator's cost and checks only sending-end line flows.
- **Method:** Immune-KS maps the immune response to a grid controller:
  - exact AC Jacobian sensitivities with LP/surrogate-QP re-dispatch (innate response);
  - full AC Newton-Raphson verification (thymus);
  - cosine-gated memory;
  - swarm escalation and minimal load shedding for unsolvable cases;
  - a per-line tissue-damage healing margin;
  - a Kalman-forecast anticipatory executor with anomaly adaptation.
- **Key results:**
  - On the paper's IEEE 30-bus case (30 seeds): **$806.46/hr, 30/30 feasible, 4 AC load flows, 14.4 ms**. The published PSO dispatch costs **$818.36/hr** under true AC physics and is feasible in only **17/30** runs; a physics-corrected PSO reaches the same optimum with 1301 load flows (665 ms).
  - On a new IEEE 57-bus case with two congested lines (10 seeds): **$42,015.73/hr, 10/10 feasible, 5 load flows, 24 ms**. The published PSO is feasible in **0/10** runs; corrected PSO gives $42,029.87/hr in 8.7 s and is feasible in only 1/3 runs at 1.05× load.
  - Damage-based healing gives +5% load resilience for **+$0.42/hr**, versus +$2.32/hr for a uniform margin.
  - Across 10 randomized dynamic scenarios, the anticipatory executor cuts forward overload by **57.9%** vs the paper's PSO (paired Wilcoxon p = 0.002, better on all 10 seeds) at about +2% cost.

## C. CONTRIBUTIONS (bullet list in the Introduction)

1. **Re-evaluation of the base paper under exact AC physics**, showing that its reported cost comes from an unbilled slack generator and sending-end-only flow checks. Reproduced over 30 seeds.
2. **A deterministic, physics-exact immune-inspired re-dispatch** (Immune-KS core). It reaches the AC optimum in 4–5 load flows, every result is verified by a full AC "thymus" gate, and it escalates to a swarm and minimal load shedding only when needed.
3. **Tissue-damage healing:** a per-line damage score (stress, fragility, history) that sets targeted safety margins, giving the same resilience as a uniform margin at about 1/5 of the cost.
4. **Anticipatory immunity:** a Kalman-forecast executor (HOLD / PREEMPTIVE_HEAL / CURE_NOW) with anomaly detection (load jump, local spike, topology change, solver distress) and homeostatic decay. It gives a 57.9% reduction in forward overload.
5. **Two-case, multi-seed evaluation with statistical testing**, including a new IEEE 57-bus multi-line congestion case and full reproducibility scripts.

---

## D. BASE PAPER (cite exactly)

**Varghese et al., "Congestion management in power grids using MAS and PSO," *Franklin Open*, vol. 12, 2025, Art. no. 100303.** Add the full author list from the PDF if you have it; otherwise `[TODO: authors]`.

- **Their setup:** PYPOWER `case30`; Table 1 quadratic costs ($a P^2 + bP + c$):
  - G1: (0.02, 2.0, 50)
  - G2: (0.0175, 1.75, 60)
  - G3: (0.015, 1.5, 70)
  - G4: (0.025, 3.0, 40)
  - G5: (0.03, 3.5, 30)
  - G6: (0.02, 3.0, 20)
- **Line limit:** uniform 30 MW; line 15 (bus 12-13) is congested at 37 MW (123.3%).
- **PSO (their Table 2):** swarm 50, 25 iterations, $w = 0.5$, $c_1 = 1.5$, $c_2 = 2.0$, penalty $\lambda = 20$ on $\sum \max(0, |P_{ij}| - 30)$. Update rule: $v \leftarrow w v + c_1 r_1 (p_{best} - x) + c_2 r_2 (g_{best} - x)$.
- **Their reported results:** cost $854.76 → **$639.87/hr**, converged in 19 iterations, 15.4 s, line-15 ATC after re-dispatch 21.11 MW.
- **Flaws found (our reproduction):**
  1. The slack generator (G1) is treated as a free particle and its output is **not billed** at its solved value.
  2. The flow constraint uses **sending-end $|P_f|$ only**; receiving-end flows ($P_t$) differ because of losses.
  3. There is no final AC feasibility check of slack and voltage limits.

  With these flaws our reproduction gives a claimed objective of $637.88 ± 1.39/hr, close to their $639.87. The same dispatches cost **$818.36/hr** under true physics and break a limit in 13/30 runs.

## E. PROBLEM FORMULATION (write as equations)

$$\min_{P_g}\ \sum_{i \in \mathcal{G}} \big(a_i P_{g,i}^2 + b_i P_{g,i} + c_i\big) \quad \text{(slack generator included, billed at its AC-solved output)}$$

subject to:
- AC power-flow equations, solved by Newton-Raphson with generator Q-limits;
- $\max(|P_{f,\ell}|, |P_{t,\ell}|) \le \bar P_\ell$ for every line $\ell$ (**both ends**);
- $P_{g,i}^{\min} \le P_{g,i} \le P_{g,i}^{\max}$, including the slack generator;
- $V_{\min} \le |V_k| \le V_{\max}$: 0.94–1.06 pu (30-bus) and 0.93–1.07 pu (57-bus, see Section H).

## F. METHOD: IMMUNE-KS (each stage with its biological analogue)

Present as a figure plus an algorithm box. Stages:

0. **Self-tolerance:** if the base AC flow has no violation, keep the dispatch (1 load flow).
1. **Macrophage (sensing):** run an AC power flow. Classify lines as infected (> 100% loading) or in danger (≥ 85%). Form the antigen signature, a normalized load vector.
2. **CD4 helper / memory:** recall a stored cure if the cosine similarity of load vectors is ≥ 0.995 (SQLite vault, same topology and limit). The cosine gate blocks stale recall under local spikes (e.g. cos = 0.874 for a bus-12 spike).
3. **Dendritic cell (exact sensitivities):** from the converged AC Jacobian, compute exactly (zero trial runs):
   - $S_{pf} = \partial P_f/\partial P_g$ and $S_{pt} = \partial P_t/\partial P_g$;
   - the slack response $\partial P_s/\partial P_g$;
   - the voltage sensitivity $\partial |V|/\partial P_g$.
4. **Neutrophil (LP):** minimize $\sum_j (MC_j + MC_s\, \partial P_s/\partial P_{g,j})\, \Delta P_{g,j}$, where $MC = b + 2aP$. Constraints:
   - $|P_{f/t,0} + S_{pf/pt} \Delta P_g| \le \bar P (1 - 0.015)$ on all lines (≤ 120 branches), both ends;
   - linearized slack limits;
   - box bounds.

   It is solved with HiGHS, followed by a **trust-region surrogate QP** (K-cell kinetic step, trust radius 0.80 of the generator span) that minimizes the exact quadratic cost over the linearized constraints.
5. **Thymus gate:** full AC-NR verification of the candidate: both-end flows, slack limits, voltages, generator bounds and prohibited-zone snapping. Only verified dispatches are accepted. Typically 4–5 load flows in total.
6. **Adaptive escalation (only when needed):** if the cost is non-smooth (valve-point or prohibited zones) or the fast path is infeasible, run the **B-cell swarm**: ACOR + DE + BLX crossover + hypermutation, guided by **queen-ant** directional pheromones weighted by 1/marginal cost, with **bone-marrow** population sizing and apoptosis.
7. **CD8 isolator:** if no generation-only dispatch is feasible, apply the minimal constant-power-factor load shedding (LP on Jacobian sensitivities with voltage constraints).
8. **Tissue-damage healing:** for each line $\ell$:
   - $\text{stress}_\ell = \text{clip}((L^{pre}_\ell - 0.70)/0.50, 0, 1)$, where $L^{pre}$ is the loading **before** the cure;
   - $\text{fragility}_\ell = \text{clip}((L^{+5\%}_\ell - 0.80)/0.25, 0, 1)$, the loading of the cured dispatch at +5% load;
   - $\text{history}_\ell = \text{clip}(n^{inf}_\ell/3, 0, 1)$, the count of past infections in memory;
   - $d_\ell = 0.50\,\text{stress} + 0.35\,\text{fragility} + 0.15\,\text{history}$;
   - margin $m_\ell = m_{\max} d_\ell$;
   - re-solve with tightened limits $\bar P_\ell (1 - m_\ell)$, in reflex mode (fast path only) with backoff factors 1.0 / 0.5 / 0.25, up to 3 re-assessment rounds. Healthy lines keep their full limit.
9. **Anticipatory executor (final real-time algorithm)**, run at each dispatch step $t$:
   - **Forecast:** a 2-state Kalman filter per bus (level and ramp, $F = [[1, \Delta t],[0, 0.98]]$) gives $\hat P_d^{t+h}$. The per-bus uncertainty band is $\sigma \cdot \max(\text{EMA}|P_d - \hat P_d|, 0.02 \hat P_d)$, with EMA weight 0.3, updated only on non-anomalous steps. Envelope = forecast + band, at least the current load.
   - **HOLD:** if the current dispatch is feasible now and in the envelope with max loading $\le 1 - m/2$, do not move generators.
   - **PREEMPTIVE_HEAL:** otherwise, heal against the envelope (reflex mode). Accept it only if it is feasible, sheds no load, and is feasible at the current load.
   - **CURE_NOW:** otherwise, full Immune-KS at the current load (may use the swarm or CD8).
   - **Anomaly detection:**
     - LOAD_JUMP: |actual − forecast| total > max(3 × band, 3% of load);
     - LOCAL_SPIKE: cosine(load_t, load_{t−1}) < 0.995;
     - TOPOLOGY: the outage set changed;
     - SOLVER_DISTRESS: load was shed.
   - **Rule adapter (final):**

     | Anomaly | Adaptation |
     |---|---|
     | LOAD_JUMP | σ ≥ 2.5, margin ≥ 0.10 |
     | LOCAL_SPIKE | margin ≥ 0.10, σ ≥ 1.5 |
     | TOPOLOGY | margin ≥ 0.08, horizon ≥ 2 |
     | SOLVER_DISTRESS | margin ≤ 0.03 |

     Settings are clamped to margin [0, 0.20], σ [0, 4] and horizon [1, 3]. They apply from the **next** step and reset to the defaults (margin 0.05, σ 1.0, horizon 1) after 3 calm steps (homeostasis).
   - **Optional LLM adapter:** the same interface, JSON output, validated and clamped, non-blocking, with automatic rule fallback. It is reported as an ablation only.

**Biology → engineering table:** macrophage, dendritic cell, neutrophil, CD4 helper, thymus, B-cell swarm, queen ant, bone marrow, CD8 killer, tissue-damage assessment, anticipatory immunity / homeostasis. Each maps to the role described above.

## G. EXPERIMENTAL SETUP

- **Software:** Python 3.13.14, NumPy 2.5.1, SciPy 1.18.1 (HiGHS), our own vectorized AC Newton-Raphson with Q-limits.
- **Hardware:** Intel Core Ultra 9 285H, 31 GB RAM.
- **Case 1:** the paper's IEEE 30-bus case exactly (Section D). 30 seeds for the static case; varying load 0.90/1.00/1.10/1.20× with 10 seeds each (PSO given 150 iterations).
- **Case 2 (new):** PYPOWER `case57` with its own quadratic costs and a uniform **140 MW** limit, giving two congested lines (8-9 at 127%, 1-15 at 106%). Voltage band 0.93–1.07 pu for **all** methods (see Section L). 10 seeds; varying load 0.95/1.05× with 3 seeds each. PSO uses Table-2 settings, with seeds run in parallel single-threaded processes.
- **PSO variants:**
  - *as published*: unbilled slack and sending-end flows only, then re-checked with true AC physics;
  - *corrected*: slack billed and both ends checked, with voltage and slack limits.
- **Healing study:** margin budgets 0–20%, damage-based vs uniform. Resilience is measured as the overload when load grows +5% and +10% with the dispatch held fixed.
- **Dynamic study:** 10 seeds, 15 steps (14 transitions).
  - Load ramp 0.85× → ~1.02× with SCADA noise (σ = 0.15 MW per loaded bus).
  - t=5: sudden +8–12% jump. t=8: a +10–14 MW spike at a random heavy bus (7, 8, 12, 21, 30). t=10: a random line outage from {3-4, 9-10, 4-12, 16-17, 22-24}.
  - Scenarios are drawn (with resampling) so every step is clearable by re-dispatch without shedding, as the base paper assumes.
  - **Metric:** *forward overload*, the overload the dispatch decided at $t$ suffers when load $t+1$ arrives (held until the next decision).
  - **Statistics:** two-sided paired Wilcoxon signed-rank test, n = 10.

## H. RESULTS (use these exact numbers)

### H1. Case 1: paper case, IEEE 30-bus, 30 seeds — `results/paper_headtohead.md`

| Method | Feasible | Mean cost ($/hr) | Std | Best | Worst | AC load flows | Time (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Paper PSO as published (its objective) | – | 637.88 | 1.39 | 636.62 | 642.02 | 1301 | 769.6 |
| Paper PSO as published (true AC check) | 17/30 | 818.36 | 2.06 | 815.03 | 823.86 | 1301 | 769.6 |
| Paper PSO, corrected physics | 30/30 | 806.46 | 0.00 | 806.46 | 806.47 | 1301 | 664.7 |
| **Immune-KS** | **30/30** | **806.46** | **0.00** | 806.46 | 806.46 | **4** | **14.4** |

The corrected PSO converged at iteration 12.6 on average. The paper reported $639.87, 19 iterations and 15.4 s.

**Dispatch after re-dispatch (seed 0):**

| Generator | Before | Paper PSO as published (true) | Corrected PSO | Immune-KS |
|---|---:|---:|---:|---:|
| G1 (bus 1, slack) | 25.97 | 57.32 | 43.09 | 42.96 |
| G2 (bus 2) | 60.97 | 64.95 | 57.02 | 57.16 |
| G3 (bus 22) | 21.59 | 48.98 | 50.00 | 50.00 |
| G4 (bus 27) | 26.91 | 10.24 | 15.81 | 15.79 |
| G5 (bus 23) | 19.20 | 0.99 | 5.28 | 5.26 |
| G6 (bus 13) | 37.00 | 10.39 | 20.78 | 20.81 |

**Line 15 (bus 12-13) after re-dispatch:**

| | Before | Paper PSO as published (true) | Corrected PSO | Immune-KS |
|---|---:|---:|---:|---:|
| Flow (MW) | 37.00 | 10.39 | 20.78 | 20.81 |
| ATC (MW) | −7.00 | 19.61 | 9.22 | 9.19 |
| Overloaded lines | 1 | 1 | 0 | 0 |
| Max loading | 123.3% | 100.1% | 100.0% | 100.0% |
| Total cost ($/hr) | 862.04 | 817.45 | 806.46 | 806.46 |

Note: the paper's line-15 ATC of 21.11 MW is not meaningful as a quality measure. Line 15 carries only G6's output, so its ATC simply rises as G6 is turned down.

**Varying load (10 seeds each; PSO 150 iterations):**

| Load | Immune-KS cost | Immune-KS AC flows | Immune-KS ms | PSO cost | PSO conv. iter | PSO AC flows | PSO ms |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.90× | 735.05 | 4 | 13.9 | 735.10 | 9.6 | 7551 | 3,929 |
| 1.00× | 806.46 | 4 | 23.2 | 806.46 | 13.7 | 7551 | 7,883 |
| 1.10× | 883.28 | 4 | 41.4 | 883.42 | 24.9 | 7551 | 11,638 |
| 1.20× | 970.61 | 4 | 37.0 | 970.58 | 38.6 | 7551 | 12,314 |

Both methods are 10/10 feasible at every level.

### H2. Case 2: IEEE 57-bus, two congested lines, 10 seeds — `results/case2_ieee57.md`

Before re-dispatch: cost $51,348.21/hr; line 8-9 at 127% and line 1-15 at 106%.

| Method | Feasible | Mean cost ($/hr) | Std | AC load flows | Time (ms) |
|---|---:|---:|---:|---:|---:|
| Paper PSO as published (its objective) | – | 18,251.85 | 285.30 | 1301 | 7,384 |
| Paper PSO as published (true AC check) | 0/10 | 86,048.60 | 2,286.34 | 1301 | 7,384 (mean max loading 201%) |
| Paper PSO, corrected physics | 10/10 | 42,029.87 | 16.58 | 1301 | 8,697 |
| **Immune-KS** | **10/10** | **42,015.73** | **0.00** | **5** | **24** |

| Load | Immune-KS feasible / cost / flows / ms | Corrected PSO feasible / cost / ms |
|---:|---|---|
| 0.95× | 3/3, $39,257.68, 5, 30 | 3/3, $39,302.44, 6,358 |
| 1.00× | 10/10, $42,015.73, 5, 24 | 10/10, $42,029.87, 8,697 |
| 1.05× | 3/3, $46,117.49, 115 (swarm escalation), 172 | **1/3**, $47,182.83, 7,207 |

### H3. Tissue-damage healing — `results/healing_study.md`

| Method | Budget | Max / mean margin | Cost | Extra | Min headroom (MW) | Over @+5% (MW) | Max load @+5% | Over @+10% (MW) |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| No margin | 0% | 0 / 0 | 806.46 | +0.00 | 0.01 | 0.06 | 100.2% | 5.95 |
| Damage-based | 5% | 2.5% / 0.2% | 806.88 | +0.42 | 0.43 | 0.00 | 98.8% | 6.30 |
| Uniform | 5% | 5% / 5% | 808.78 | +2.32 | 1.51 | 0.00 | 99.8% | 6.73 |
| Damage-based | 10% | 5.0% / 0.4% | 807.60 | +1.13 | 0.85 | 0.00 | 99.2% | 6.53 |
| Uniform | 10% | 10% / 10% | 811.82 | +5.36 | 3.01 | 0.39 | 101.3% | 7.25 |
| Damage-based | 20% | 10.0% / 0.8% | 809.16 | +2.69 | 1.70 | 0.00 | 100.0% | 6.79 |
| Uniform | 20% | 20% / 20% | 833.90 | +27.44 | 6.00 | 0.00 | 94.5% | 5.14 |
| Paper PSO (published) | – | – | 817.45 | +10.99 | −0.03 | 9.35 | 122.8% | 22.91 |

Interpretation:
- **+5% growth:** damage-based healing survives at about 1/5 the cost of a uniform margin.
- **+10% growth:** no static margin is enough, so re-dispatch is required. This motivates the anticipatory executor.

### H4. Dynamic study: 10 randomized scenarios — `results/dynamic_study.md`

| Method | Forward overload (MW), mean ± std | Steps overloaded /14 | Overload at decision time | Cost ($/hr) | Shed (MW) | Fast loop mean / max (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Paper PSO (reactive) | 25.08 ± 19.53 | 8.3 | 0.00 | 831.37 | 0.00 | 1940 / 3222 |
| Immune-KS (reactive) | 26.04 ± 20.75 | 8.2 | 0.00 | 833.35 | 0.00 | 45 / 456 |
| Immune-KS predictive (earlier consciousness-core version) | 17.62 ± 13.04 | 6.0 | 0.00 | 835.91 | 0.00 | 68 / 1297 |
| **Immune-KS anticipatory executor + rules (final)** | **10.56 ± 2.56** | **2.2** | 0.00 | 847.99 | 0.00 | 114 / 822 |
| Anticipatory executor + LLM adapter (ablation) | 16.64 ± 13.43 | 1.9 | 0.00 | 848.73 | 0.00 | 140 / 763 (+3.6 s AI, asynchronous) |

**Paired Wilcoxon tests (n = 10):**

| Comparison | Reduction in forward overload | p |
|---|---:|---:|
| Rules executor vs paper PSO | 57.9% | 0.002 |
| Rules executor vs reactive Immune-KS | 59.4% | 0.002 |
| LLM executor vs paper PSO | 33.6% | 0.002 |
| LLM vs rules | not significant | 0.44 |

The LLM version is worse on seeds 1, 6 and 7. The rules executor beats the paper's PSO on all 10 seeds.

**Per-seed forward overload (MW):**

| Seed | Jump | Spike | Outage | Paper PSO | Immune-KS reactive | Rules executor | LLM executor |
|---:|---:|---|---|---:|---:|---:|---:|
| 0 | +10.5% | bus 12 +10.2 MW | 22-24 | 15.95 | 15.62 | 11.28 | 8.45 |
| 1 | +10.0% | bus 21 +10.6 MW | 3-4 | 64.16 | 65.01 | 12.20 | 42.06 |
| 2 | +9.0% | bus 7 +13.3 MW | 4-12 | 14.75 | 15.60 | 10.61 | 10.61 |
| 3 | +8.3% | bus 7 +13.2 MW | 16-17 | 9.05 | 9.13 | 5.31 | 5.31 |
| 4 | +9.5% | bus 21 +13.6 MW | 16-17 | 20.13 | 20.66 | 10.90 | 10.84 |
| 5 | +11.2% | bus 7 +12.1 MW | 16-17 | 13.31 | 13.94 | 9.55 | 9.55 |
| 6 | +10.2% | bus 12 +11.5 MW | 4-12 | 17.57 | 17.88 | 7.79 | 12.75 |
| 7 | +10.5% | bus 21 +13.1 MW | 3-4 | 63.25 | 69.09 | 15.29 | 44.33 |
| 8 | +11.1% | bus 7 +13.5 MW | 9-10 | 14.15 | 14.02 | 10.23 | 10.23 |
| 9 | +11.3% | bus 21 +10.9 MW | 22-24 | 18.50 | 19.41 | 12.44 | 12.27 |

**Seed-0 action trace (LLM variant):**

| t | Action | Event |
|---|---|---|
| 0 | PREEMPTIVE_HEAL | — |
| 1–4 | HOLD | — |
| 5 | PREEMPTIVE_HEAL | LOAD_JUMP, +21.0 MW vs forecast |
| 6–7 | PREEMPTIVE_HEAL | — |
| 8 | PREEMPTIVE_HEAL | LOAD_JUMP + LOCAL_SPIKE at bus 12 (cos 0.9869) |
| 9 | PREEMPTIVE_HEAL | — |
| 10 | PREEMPTIVE_HEAL | TOPOLOGY: line 22-24 out |
| 11–13 | CURE_NOW | — |

### H5. Supplementary (earlier version, single-seed; label it as such) — `results/immune_k_report.md`

- **S7 (valve-point + prohibited zones):** Immune-KS $825.61/hr (135 load flows, 66 ms) vs PSO $840.64, GA $844.05, SLSQP $860.54.
- **S2, S5, S6 emergencies:** only Immune-KS with CD8 is feasible, through minimal load shedding (S5: Vmin 0.9599 pu vs 0.83 pu for the baselines). State that load-shedding vs non-shedding baselines is not like-for-like.
- **S4b:** the cosine guard blocks stale memory under a bus-12 spike (cos 0.874).

### H6. Verification and testing (put a "Verification" subsection in Section VI, and the full table in the appendix)

All results were produced after the full test suite passed. The validation has four layers.

**1. Physics validation (the solver is correct before any comparison is made).**
- On the IEEE 30-bus base case our AC Newton-Raphson reproduces the paper's Fig. 3a: slack G1 = 25.9738 MW, losses 2.4438 MW, line 15 = 37.00 MW (123.3%).
- On the 5-bus check case the losses are 6.122 MW.
- **Exact Jacobian sensitivities agree with finite differences** to 3 decimals ($S_{pf}$, line 15 vs G6).
- Every reported dispatch, including the published PSO's, is re-checked by the same full AC load flow, on both line ends, slack limits and voltages. This "thymus" check is the referee for every method.

**2. Automated unit/integration suite.** File `immune_k_congestion/test_immune_k_suite.py`: **10/10 pass**. Each test and what it asserts:

| # | Test | What it proves |
|---|---|---|
| 01 | Power-flow physics and Jacobian vs finite difference | NR converges; 30-bus base case matches the paper; sensitivities match finite differences to 1e-3 |
| 02 | Thymus prohibited-zone clamping | dispatches are snapped out of prohibited operating zones (e.g. no output inside 48–56 MW and 28–34 MW) |
| 03 | SQLite memory persistence and poisoning guard | memory recall when cosine ≥ 0.999; **refuses** recall when cosine < 0.995 (no stale or poisoned cures) |
| 04 | Kalman / Markov forecaster and decision charter | load forecast tracks a +15% ramp with σ > 0; regime probabilities sum to 1; pre-emptive intent fires with purpose alignment ≥ 0.95 |
| 05 | Immune-KS core on scenarios S1, S6, S7, S8 | S1: feasible, cost ≤ $807, ≤ 10 load flows. S6: feasible via minimal shedding with zero overload. S7 (non-smooth cost): feasible, < $835. S8: zero overload in ≤ 12 load flows |
| 06 | Predict-and-act closed loop | every step feasible; at least 5 anticipatory events over the run |
| 07 | Online learning layer | forecast error (MAE) falls over time; RLS learner trains on ≥ 10 samples; the learned policy is reused on a new case |
| 08 | Tissue-damage healing | the most-stressed line is line 15; > 20 healthy lines get **zero** margin; margin ≤ budget (5%); cost ≥ the un-healed cost; **no overload at +5% load** |
| 09 | Anticipatory executor and anomaly adapter | detects LOAD_JUMP; adapts the margin for the next step; falls back to rules automatically when no AI is available |
| 10 | Multi-provider AI router wiring (optional layer) | all providers registered and chained; free/local tiers ordered before paid ones; **no API key is ever exposed** in the inventory |

**3. Statistical and reproducibility testing.**
- Every comparison is multi-seed: 30 seeds for Case 1, 10 for Case 2 and the dynamic study, and 3–10 per load level.
- Results are reported as mean ± std with feasible/total counts.
- The dynamic study uses a two-sided **paired Wilcoxon signed-rank test** (n = 10).
- **Determinism:** Immune-KS costs have std 0.00 across seeds, which shows the method is deterministic. Costs, feasibility and load-flow counts reproduce exactly on re-run. Only wall-clock time varies.
- **Full re-run on the final code** (fresh clone of `main`, Intel Core Ultra 9 285H). Every study script ran to completion (exit code 0):

  | Script | Runtime |
  |---|---:|
  | `compare_paper_30bus.py` | 4 s |
  | `healing_study.py` | 8 s |
  | `dynamic_study.py` | 39 s (1 seed) |
  | `case2_ieee57.py` | 21 s (1 seed) |
  | `paper_headtohead.py` | 407 s (30 seeds + varying load) |
  | `run_his_aco_ga_study.py` | 268 s |
  | `llm_router.py --probe` | 32 s |

**4. Fairness controls (state them explicitly in the paper).**
- **Same physics for all methods:** the same AC solver, limits, cost data and both-end check.
- **Same budget for PSO** as the paper: Table-2 settings, plus 150 iterations under varying load.
- **PSO tested twice**, as published and with corrected physics, so the comparison is not against a weakened baseline.
- **Dynamic scenarios** are resampled so that every step is solvable by re-dispatch alone. No method is judged on impossible steps.
- The 57-bus voltage band was relaxed equally for every method.

**Companion framework:** the repository's earlier GridPulse system (pandapower-based) also passes its **49/49 tests**. Mention it only if it is relevant; it is not part of the Immune-KS results.

## I. FIGURES (copy from `immune_k_congestion/results/`; suggested captions)

1. **`paper_headtohead.png`.** Case 1, IEEE 30-bus. (a) Line flows max(|Pf|, |Pt|) before vs after Immune-KS, with the 30 MW limit. (b) Generation cost over 30 seeds: paper claimed, paper true check, corrected PSO and Immune-KS, with feasibility counts. (c) Computational effort (AC load flows and time, log scale).
2. **`case2_ieee57.png`.** Case 2, IEEE 57-bus. (a) Line flows before vs after Immune-KS, with the 140 MW limit. (b) Time per solve (log scale), annotated with cost, feasibility and load flows.
3. **`healing_study.png`.** Resilience to +5% and +10% load growth vs extra cost, for damage-based and uniform margins.
4. **`dynamic_study.png`.** (a) Forward overload reaching the grid across 10 randomized runs, by method. (b) Seed-0 trace: jump at t=5, spike at t=8, outage at t=10.
5. **`fig3_before_ours.png`.** Optional: base-case verification matching the paper's Fig. 3a.
6. **Architecture figure:** create it in TikZ or describe it for the authors. Draw the per-step flow from the README Mermaid diagram (sense → forecast → HOLD / PREEMPTIVE_HEAL / CURE_NOW → thymus → memory, plus the anomaly adapter), and the core stages macrophage → memory → dendritic + neutrophil → thymus → (swarm → CD8) → tissue-damage healing.

## J. SUGGESTED STRUCTURE (8–10 pages)

| Section | Content | Length |
|---|---|---|
| I. Introduction | congestion and its consequences; limits of metaheuristic re-dispatch (stochastic, slow, modelling shortcuts); immune analogy; contributions (Section C) | ~1 page |
| II. Related Work | congestion management by re-dispatch, PSO/GA/MAS approaches, AC-OPF, artificial immune systems, forecast-aided control | TODO citations, ~0.75 page |
| III. Base Paper and Its Re-evaluation | Section D, with the table of published vs true-physics results | ~0.75 page |
| IV. Problem Formulation | Section E | — |
| V. Immune-KS | Section F, with the biology table, algorithm box and equations | ~2.5 pages |
| VI. Experimental Setup and Verification | Section G, plus the "Verification" subsection (physics validation, test suite summary, statistics, fairness controls) from H6 | — |
| VII. Results | H1 → H2 → H3 → H4, using the figures in Section I | ~2.5 pages |
| VIII. Discussion | why exact sensitivities beat random search; why foresight (not cost) drives the dynamic gain; the cost of foresight (+2%); why the LLM adds nothing (rules already capture the response; latency) | — |
| IX. Limitations and Future Work | Section L | — |
| X. Conclusion | — | — |
| Appendix | reproducibility commands (Section K), parameter table, and the full 10-test verification table (H6) | — |

## K. REPRODUCIBILITY (put in the appendix)

```bash
pip install -r requirements.txt     # or use the project .venv
cd immune_k_congestion
python -m pytest test_immune_k_suite.py -q     # 10 tests
python paper_headtohead.py                     # Case 1 (about 7 min)
python case2_ieee57.py 10                      # Case 2 (about 10 min, parallel)
python healing_study.py                        # healing (about 10 s)
python dynamic_study.py 10 --no-llm            # dynamic (rules); drop --no-llm for the LLM ablation
```

All costs, feasibility counts and load-flow counts are deterministic and reproduce exactly. Wall-clock times vary with machine load, and the LLM-ablation numbers vary between runs.

## L. LIMITATIONS (must appear)

- **Test systems:** IEEE 30- and 57-bus only. The healing and dynamic studies were run on 30-bus only. IEEE 118-bus is future work.
- **Cost against corrected PSO:** equal on 30-bus, 0.03% lower on 57-bus. The decisive advantages are feasibility, determinism, speed (about 46× on 30-bus and 370× on 57-bus) and foresight.
- **Load-flow counts:** "4 vs 1301" excludes the small LP/QP solves inside Immune-KS. Wall-clock time is the fair speed metric.
- **57-bus voltage band:** widened to 0.93–1.07 pu for all methods, because standard case57 already violates 0.94 pu at bus 31 and active-power re-dispatch cannot fix it.
- **Dynamic baselines:** reactive. A "PSO + the same forecast" baseline and a component ablation (memory, tissue damage, swarm, forecast) are future work.
- **Cost of foresight:** the anticipatory executor costs about 2% more than reactive dispatch.
- **Anomaly detector:** produces some false positives (reverse LOAD_JUMP after a jump settles).
- **LLM adapter:** gave no benefit (p = 0.44). Kept only as an optional advisory loop.
- **Future work:** AC-OPF (IPOPT) optimality reference, 118/300-bus, storage and multi-period ramping, field SCADA integration.

## M. STYLE

- Formal, precise, third person. Define every symbol once, and use SI units throughout.
- Each results subsection: the claim first, then the table or figure, then one paragraph of interpretation.
- Bold only the best value in each table column.
- Report means ± std and the seed counts everywhere, plus p-values for the dynamic study.
