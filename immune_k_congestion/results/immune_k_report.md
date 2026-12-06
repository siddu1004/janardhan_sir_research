# Immune-K Power Grid Congestion Management & SQLite Memory Benchmark

## 1. Multi-Seed Statistical Comparison on IEEE 30-Bus S1 (`30 MW` limit, 5 seeds)

| Algorithm | Feasible | Mean Cost +/- Std ($/hr) | Best Cost ($/hr) | Mean AC-NR Evals | Mean Time (ms) |
|---|---:|---:|---:|---:|---:|
| Immune-K | 5/5 | $806.46 +/- 0.00 | $806.46 | 4.0 | 18.1 |
| Immune-K (GA) | 5/5 | $806.46 +/- 0.00 | $806.46 | 4.0 | 17.5 |
| SLSQP-OPF | 1/1 | $806.46 +/- 0.00 | $806.46 | 205.0 | 84.6 |
| PSO-Valid | 5/5 | $806.48 +/- 0.01 | $806.47 | 901.0 | 437.8 |
| GA-Valid | 5/5 | $807.97 +/- 0.79 | $806.84 | 901.0 | 444.0 |

## 2. Full Cross-Scenario Suite (IEEE 30-Bus S1-S7 & IEEE 57-Bus S8)

| Scenario | Algorithm | Feasible | Cost ($/hr) | Over (MW/MVA) | Shed (MW) | Vmin (pu) | NR Evals | Time (ms) | Mem Hit |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| S1_Base_30MW | Immune-K | True | $806.46 | 0.0000 | 0.00 | 0.9587 | 4 | 18.3 | False (cos=0.000) |
| S1_Base_30MW | Immune-K (GA) | True | $806.46 | 0.0000 | 0.00 | 0.9587 | 4 | 26.9 | False (cos=0.000) |
| S1_Base_30MW | SLSQP-OPF | True | $806.46 | 0.0000 | 0.00 | 0.9587 | 205 | 65.8 | False (cos=0.000) |
| S1_Base_30MW | PSO-Valid | True | $806.47 | 0.0000 | 0.00 | 0.9587 | 901 | 412.3 | False (cos=0.000) |
| S1_Base_30MW | GA-Valid | True | $809.24 | 0.0000 | 0.00 | 0.9585 | 901 | 388.1 | False (cos=0.000) |
| S2_Base_30MVA | Immune-K + CD8 | True | $933.43 | 0.0000 | 2.74 | 0.9650 | 239 | 115.3 | False (cos=0.000) |
| S2_Base_30MVA | Immune-K (GA) + CD8 | True | $959.23 | 0.0000 | 2.74 | 0.9648 | 239 | 109.7 | False (cos=0.000) |
| S2_Base_30MVA | SLSQP-OPF | False | $951.92 | 6.7410 | 0.00 | 0.9628 | 78 | 22.4 | False (cos=0.000) |
| S2_Base_30MVA | PSO-Valid | False | $933.44 | 2.4648 | 0.00 | 0.9623 | 901 | 362.4 | False (cos=0.000) |
| S2_Base_30MVA | GA-Valid | False | $928.81 | 2.4912 | 0.00 | 0.9621 | 901 | 443.9 | False (cos=0.000) |
| S3_Outage_12_13 | Immune-K | True | $806.93 | 0.0000 | 0.00 | 0.9582 | 4 | 43.0 | False (cos=0.000) |
| S3_Outage_12_13 | Immune-K (GA) | True | $806.93 | 0.0000 | 0.00 | 0.9582 | 4 | 15.4 | False (cos=0.000) |
| S3_Outage_12_13 | SLSQP-OPF | True | $806.93 | 0.0000 | 0.00 | 0.9582 | 242 | 96.2 | False (cos=0.000) |
| S3_Outage_12_13 | PSO-Valid | True | $806.94 | 0.0000 | 0.00 | 0.9582 | 901 | 423.7 | False (cos=0.000) |
| S3_Outage_12_13 | GA-Valid | True | $809.20 | 0.0000 | 0.00 | 0.9584 | 901 | 408.3 | False (cos=0.000) |
| S4_Peak_1.15x_MemHit | Immune-K | True | $923.94 | 0.0000 | 0.00 | 0.9515 | 4 | 14.5 | True (cos=1.000) |
| S4_Peak_1.15x_MemHit | Immune-K (GA) | True | $923.94 | 0.0000 | 0.00 | 0.9515 | 4 | 12.3 | True (cos=1.000) |
| S4_Peak_1.15x_MemHit | SLSQP-OPF | True | $923.91 | 0.0000 | 0.00 | 0.9515 | 169 | 63.4 | False (cos=0.000) |
| S4_Peak_1.15x_MemHit | PSO-Valid | True | $924.15 | 0.0000 | 0.00 | 0.9514 | 901 | 445.6 | False (cos=0.000) |
| S4_Peak_1.15x_MemHit | GA-Valid | True | $927.34 | 0.0000 | 0.00 | 0.9513 | 901 | 396.8 | False (cos=0.000) |
| S4b_LocalSpike_Bus12 | Immune-K | True | $948.02 | 0.0000 | 0.00 | 0.9555 | 5 | 17.9 | False (cos=0.874) |
| S4b_LocalSpike_Bus12 | Immune-K (GA) | True | $948.02 | 0.0000 | 0.00 | 0.9555 | 5 | 19.6 | False (cos=0.874) |
| S4b_LocalSpike_Bus12 | SLSQP-OPF | True | $947.99 | 0.0000 | 0.00 | 0.9555 | 217 | 74.3 | False (cos=0.000) |
| S4b_LocalSpike_Bus12 | PSO-Valid | True | $948.22 | 0.0000 | 0.00 | 0.9555 | 901 | 428.3 | False (cos=0.000) |
| S4b_LocalSpike_Bus12 | GA-Valid | True | $954.63 | 0.0000 | 0.00 | 0.9561 | 901 | 365.0 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | Immune-K + CD8 | True | $953.19 | 0.0000 | 27.25 | 0.9599 | 205 | 108.3 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | Immune-K (GA) + CD8 | True | $953.13 | 0.0000 | 27.26 | 0.9599 | 205 | 114.9 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | SLSQP-OPF | False | $994.05 | 14.9726 | 0.00 | 0.8299 | 395 | 121.3 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | PSO-Valid | False | $1043.57 | 8.1978 | 0.00 | 0.8331 | 901 | 350.9 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | GA-Valid | False | $1040.94 | 8.1990 | 0.00 | 0.8329 | 901 | 467.8 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | Immune-K + CD8 | True | $1029.09 | 0.0000 | 15.43 | 0.9567 | 309 | 174.6 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | Immune-K (GA) + CD8 | True | $1029.08 | 0.0000 | 15.43 | 0.9567 | 309 | 109.5 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | SLSQP-OPF | False | $1098.37 | 27.5995 | 0.00 | 0.9481 | 85 | 24.2 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | PSO-Valid | False | $1086.84 | 15.6006 | 0.00 | 0.9490 | 901 | 308.6 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | GA-Valid | False | $1074.98 | 15.3781 | 0.00 | 0.9492 | 901 | 331.8 | False (cos=0.000) |
| S7_ValvePoint_POZ | Immune-K | True | $825.61 | 0.0000 | 0.00 | 0.9577 | 135 | 66.1 | False (cos=0.000) |
| S7_ValvePoint_POZ | Immune-K (GA) | True | $825.61 | 0.0000 | 0.00 | 0.9577 | 135 | 53.9 | False (cos=0.000) |
| S7_ValvePoint_POZ | SLSQP-OPF | True | $860.54 | 0.0000 | 0.00 | 0.9599 | 306 | 90.8 | False (cos=0.000) |
| S7_ValvePoint_POZ | PSO-Valid | True | $840.64 | 0.0000 | 0.00 | 0.9579 | 901 | 320.3 | False (cos=0.000) |
| S7_ValvePoint_POZ | GA-Valid | True | $844.05 | 0.0000 | 0.00 | 0.9594 | 901 | 326.4 | False (cos=0.000) |
| S8_IEEE57_140MVA | Immune-K | True | $42019.38 | 0.0000 | 0.00 | 0.9410 | 4 | 786.8 | False (cos=0.000) |
| S8_IEEE57_140MVA | Immune-K (GA) | True | $42019.38 | 0.0000 | 0.00 | 0.9410 | 4 | 691.3 | False (cos=0.000) |
| S8_IEEE57_140MVA | SLSQP-OPF | True | $42023.09 | 0.0000 | 0.00 | 0.9404 | 310 | 10649.9 | False (cos=0.000) |
| S8_IEEE57_140MVA | PSO-Valid | True | $42008.13 | 0.0000 | 0.00 | 0.9438 | 477 | 19917.2 | False (cos=0.000) |
| S8_IEEE57_140MVA | GA-Valid | True | $42651.86 | 0.0000 | 0.00 | 0.9428 | 477 | 24878.2 | False (cos=0.000) |

## 3. Persistent SQLite Memory DB Verification (`immune_memory.db`)

- **DB Path:** `c:\Users\saisi\.antigravity-ide\electrical-engineering\ieee30_immune_congestion\results\immune_memory.db`
- **Stored Memories:** `21` | **Runs Logged:** `31` | **Consciousness Decisions Logged:** `7` | **Total DB Recalls:** `30`
- **Cross-Session Replay (`S9_SQLite_DB_Replay_1.08x`):** `mem_hit=True`, `cos=1.00000`, `cost=$867.50/hr`, **`evals=4`**, **`time=63.7 ms`**

## 4. Predictive Kalman + Markov + Autonomous Consciousness Benchmark (`S10` Dynamic Load Ramp)

- **Autonomous Preemptive Interventions:** `6` | **Predictive `Immune-K` Cumulative Forward Overload:** **`0.335 MW`** vs **Reactive Baseline:** **`12.274 MW`**

| Step | Load Transition | Conscious Intent | Predicted Regime | Esc. Risk | Kalman Pred (MW) | Immune-K Fwd Over (MW) | Reactive Fwd Over (MW) |
|---:|---|---|---|---:|---:|---:|---:|
| 0 | 0.85x -> 0.90x | AUTONOMOUS_IMMEDIATE_CURE | MODERATE | 0.29 | 162.0 | 0.000 | 0.000 |
| 1 | 0.90x -> 0.96x | AUTONOMOUS_PREEMPTIVE_REDISPATCH | NORMAL | 0.12 | 179.1 | 0.000 | 0.000 |
| 2 | 0.96x -> 1.02x | AUTONOMOUS_PREEMPTIVE_REDISPATCH | NORMAL | 0.10 | 195.5 | 0.155 | 0.000 |
| 3 | 1.02x -> 1.08x | AUTONOMOUS_PREEMPTIVE_REDISPATCH | MODERATE | 0.25 | 209.1 | 0.000 | 0.685 |
| 4 | 1.08x -> 1.14x | AUTONOMOUS_PREEMPTIVE_REDISPATCH | NORMAL | 0.09 | 220.9 | 0.048 | 2.727 |
| 5 | 1.14x -> 1.20x | AUTONOMOUS_PREEMPTIVE_REDISPATCH | NORMAL | 0.08 | 230.5 | 0.132 | 5.715 |
| 6 | 1.20x -> 1.24x | AUTONOMOUS_PREEMPTIVE_REDISPATCH | NORMAL | 0.07 | 241.3 | 0.000 | 3.147 |

## 5. Free / Local / OmniRoute (`http://localhost:20128/api/v1`) Multi-LLM Audit Trace

### S1_Base_30MW
- **GeneratorAgent-G5** -> `omni_fast/antigravity/gemini-3.1-flash-lite` (5370.3 ms): GEN-5 confirms flexibility: available range [0, 30] MW, current 5.3 MW, MC $3.82/MWh.
- **CD4HelperAgent** -> `omni_free_web/ddgw/gpt-5.4-mini` (7752.2 ms): Activate toward infected cell 15, provide help signals, and initiate coordinated clearance; no memory response, no shedding.
- **ThymusComplianceAuditor** -> `omni_free_web/ddgw/gpt-5.4-mini` (3069.7 ms): PASS — Feasible, no overload, voltage acceptable, and no load shed.

### S4_Peak_1.15x_MemHit
- **GeneratorAgent-G5** -> `omni_fast/antigravity/gemini-3.1-flash-lite` (5338.8 ms): GEN-5 confirmed. Flexibility acknowledged: available range [0, 30] MW at $3.87/MWh. Standing by for dispatch.
- **CD4HelperAgent** -> `omni_free_web/ddgw/gpt-5.4-mini` (3199.9 ms): Memory hit: coordinate rapid targeted response at infected site (0,15); amplify local activation and containment.
- **ThymusComplianceAuditor** -> `omni_free_web/ddgw/gpt-5.4-mini` (3135.2 ms): PASS — Feasible, zero shed, Vmin within limits, no overload.

### S6_Virus_Out12_13_22MW
- **GeneratorAgent-G5** -> `omni_fast/antigravity/gemini-3.1-flash-lite` (5300.1 ms): GEN-5 online. Immune-K emergency acknowledged. Flexibility confirmed: 0.9 MW up, 29.1 MW down available.
- **CD4HelperAgent** -> `omni_free_web/ddgw/gpt-5.4-mini` (3321.1 ms): Activate targeted response, coordinate cytotoxic clearance, amplify cytokines, and limit spread; memory absent, so treat as primary infection.
- **CD8KillerAgent** -> `omni_coding/auto/best-coding` (8302.9 ms): Overload persists at 96.7 MW despite redispatch. Shedding 15.43 MW is mandatory to stabilize the grid and prevent catastrophic failure.
- **ThymusComplianceAuditor** -> `omni_free_web/ddgw/gpt-5.4-mini` (3512.1 ms): PASS: Feasible, zero overlimit, voltage acceptable, and load shed is quantified.

### S10_Conscious_t2
- **ConsciousnessCore** -> `free/local/charter` (- ms): [omni_free_web/ddgw/gpt-5.4-mini] Increase dispatch preemptively and minimally, holding reliability with the lowest-cost adjustment.

### S10_Conscious_t4
- **ConsciousnessCore** -> `free/local/charter` (- ms): [omni_free_web/ddgw/gpt-5.4-mini] Hold output steady; accept modest load increase; avoid preemptive redispatch to minimize switching and cost.

### OmniRoute_Free_LowLimit_Check
- **auditor** -> `omni_free_web/ddgw/gpt-5.4-mini` (2823.2 ms): Confirmed.


## 6. Level-2/3 Online Learning Curve (`S11`: 12 Unseen Shifted Loads, `DispatchPolicyLearner` + LinUCB)

- **RLS Policy MAE Reduction:** Early Episodes (0–3) = `14.920 MW` -> Late Episodes (8–11) = **`2.622 MW`** (`26` cumulative SQLite RLS samples)

| Ep | Scale | Shift Bus | LinUCB Arm | Feasible | Cost ($/hr) | NR Evals | Time (ms) | Policy MAE (MW) | EMA MAE | Reward |
|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0 | 0.940x | Bus 2 | KINETIC_FAST | True | $772.26 | 4 | 12.02 | 28.463 | 28.463 | 1.621 |
| 1 | 0.958x | Bus 3 | BALANCED_IMMUNE | True | $786.45 | 4 | 7.68 | 29.070 | 29.070 | 1.619 |
| 2 | 0.976x | Bus 4 | EXPLORATORY_IMMUNE | True | $800.69 | 4 | 18.56 | 0.972 | 22.045 | 1.617 |
| 3 | 0.994x | Bus 7 | KINETIC_FAST | True | $815.26 | 4 | 7.72 | 1.174 | 16.828 | 1.616 |
| 4 | 1.012x | Bus 11 | BALANCED_IMMUNE | True | $825.29 | 4 | 8.40 | 1.370 | 12.963 | 1.615 |
| 5 | 1.030x | Bus 15 | KINETIC_FAST | True | $839.93 | 4 | 9.29 | 1.438 | 10.082 | 1.613 |
| 6 | 1.048x | Bus 17 | BALANCED_IMMUNE | True | $855.56 | 4 | 10.63 | 1.944 | 8.047 | 1.612 |
| 7 | 1.066x | Bus 19 | KINETIC_FAST | True | $870.96 | 4 | 17.67 | 2.067 | 6.552 | 1.611 |
| 8 | 1.084x | Bus 21 | BALANCED_IMMUNE | True | $883.17 | 4 | 11.81 | 2.815 | 5.618 | 1.610 |
| 9 | 1.102x | Bus 24 | KINETIC_FAST | True | $894.72 | 4 | 15.03 | 2.294 | 4.787 | 1.611 |
| 10 | 1.120x | Bus 26 | BALANCED_IMMUNE | True | $911.32 | 4 | 10.26 | 2.287 | 4.162 | 1.611 |
| 11 | 1.138x | Bus 29 | KINETIC_FAST | True | $928.15 | 4 | 9.31 | 3.094 | 3.895 | 1.610 |

## 7. Direct Head-to-Head vs Literature Paper Algorithm (Varghese et al., *Franklin Open* 2025)

| Scenario | Method | Feasible | True Cost ($/hr) | Over (MW) | NR Evals | Time (ms) | Note |
|---|---|---|---:|---:|---:|---:|---|
| S1_Base_30MW | Paper PSO (Unbilled/One-End Bug) | False | $817.45 | 0.0252 | 1301 | 1083.2 | Paper unbilled objective=$637.60 |
| S1_Base_30MW | Paper PSO (Corrected Physical) | True | $806.46 | 0.0000 | 1301 | 1119.4 | True Slack + Both-End Limits |
| S3_Outage_12_13 | Paper PSO (Corrected Physical) | True | $806.93 | 0.0000 | 1301 | 1229.4 | True Slack + Both-End Limits |
| S4_Peak_1.15x | Paper PSO (Corrected Physical) | True | $924.10 | 0.0000 | 1301 | 1194.3 | True Slack + Both-End Limits |
| S6_Virus_Out12_13_22MW | Paper PSO (Corrected Physical) | False | $1072.53 | 15.3436 | 1301 | 1303.6 | True Slack + Both-End Limits |