# HIS-ACO-GA + Multi-Provider Immune Grid Congestion Benchmark Report

## 1. Multi-Seed Statistical Validation on IEEE 30-Bus S1 (`30 MW` limit, 5 seeds)

| Algorithm | Feasible | Mean Cost ± Std ($/hr) | Best Cost ($/hr) | Mean AC-NR Evals | Mean Time (ms) |
|---|---:|---:|---:|---:|---:|
| HIS-ACO-GA | 5/5 | $807.51 ± 0.61 | $806.47 | 97.6 | 71.3 |
| HIS-GA | 5/5 | $807.23 ± 0.67 | $806.58 | 97.0 | 64.7 |
| PSO-Valid | 5/5 | $806.48 ± 0.01 | $806.47 | 901.0 | 422.7 |
| GA-Valid | 5/5 | $807.97 ± 0.79 | $806.84 | 901.0 | 439.0 |
| SLSQP-OPF | 1/1 | $806.46 ± 0.00 | $806.46 | 205.0 | 85.4 |

> Note: Varghese et al. (2025) reported $639.87/hr on S1 by leaving the slack bus unbilled and checking only the sending end `|Pf|` (`|Pt|=30.12 MW` overloaded). True physical AC-OPF floor under `30 MW` two-end limits is **$806.46/hr** (`SLSQP-OPF`).

## 2. Full Scenario Suite (IEEE 30-Bus S1-S7, CD8+ Virus S6, & IEEE 57-Bus S8)

| Scenario | Algorithm | Feasible | Cost ($/hr) | Over (MW/MVA) | Shed (MW) | Vmin (pu) | NR Evals | Time (ms) | Mem Hit |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| S1_Base_30MW | HIS-ACO-GA | True | $807.75 | 0.0000 | 0.00 | 0.9591 | 99 | 68.8 | False (cos=0.000) |
| S1_Base_30MW | HIS-GA | True | $806.89 | 0.0000 | 0.00 | 0.9587 | 96 | 87.2 | False (cos=0.000) |
| S1_Base_30MW | SLSQP-OPF | True | $806.46 | 0.0000 | 0.00 | 0.9587 | 205 | 70.1 | False (cos=0.000) |
| S1_Base_30MW | PSO-Valid | True | $806.47 | 0.0000 | 0.00 | 0.9587 | 901 | 463.9 | False (cos=0.000) |
| S1_Base_30MW | GA-Valid | True | $809.24 | 0.0000 | 0.00 | 0.9585 | 901 | 496.8 | False (cos=0.000) |
| S2_Base_30MVA | HIS-ACO-GA+CD8 | True | $933.43 | 0.0000 | 2.74 | 0.9650 | 242 | 123.3 | False (cos=0.000) |
| S2_Base_30MVA | HIS-GA+CD8 | True | $959.23 | 0.0000 | 2.74 | 0.9648 | 242 | 139.5 | False (cos=0.000) |
| S2_Base_30MVA | SLSQP-OPF | False | $951.92 | 6.7410 | 0.00 | 0.9628 | 111 | 56.5 | False (cos=0.000) |
| S2_Base_30MVA | PSO-Valid | False | $933.44 | 2.4648 | 0.00 | 0.9623 | 901 | 446.2 | False (cos=0.000) |
| S2_Base_30MVA | GA-Valid | False | $928.81 | 2.4912 | 0.00 | 0.9621 | 901 | 441.9 | False (cos=0.000) |
| S3_Outage_12_13 | HIS-ACO-GA | True | $807.20 | 0.0000 | 0.00 | 0.9583 | 97 | 63.3 | False (cos=0.000) |
| S3_Outage_12_13 | HIS-GA | True | $808.77 | 0.0000 | 0.00 | 0.9587 | 98 | 80.7 | False (cos=0.000) |
| S3_Outage_12_13 | SLSQP-OPF | True | $806.93 | 0.0000 | 0.00 | 0.9582 | 242 | 75.7 | False (cos=0.000) |
| S3_Outage_12_13 | PSO-Valid | True | $806.94 | 0.0000 | 0.00 | 0.9582 | 901 | 411.3 | False (cos=0.000) |
| S3_Outage_12_13 | GA-Valid | True | $809.20 | 0.0000 | 0.00 | 0.9584 | 901 | 443.1 | False (cos=0.000) |
| S4_Peak_1.15x_MemHit | HIS-ACO-GA | True | $924.50 | 0.0000 | 0.00 | 0.9514 | 176 | 115.0 | True (cos=1.000) |
| S4_Peak_1.15x_MemHit | HIS-GA | True | $924.19 | 0.0000 | 0.00 | 0.9515 | 175 | 114.5 | True (cos=1.000) |
| S4_Peak_1.15x_MemHit | SLSQP-OPF | True | $923.91 | 0.0000 | 0.00 | 0.9515 | 169 | 77.3 | False (cos=0.000) |
| S4_Peak_1.15x_MemHit | PSO-Valid | True | $924.15 | 0.0000 | 0.00 | 0.9514 | 901 | 474.2 | False (cos=0.000) |
| S4_Peak_1.15x_MemHit | GA-Valid | True | $927.34 | 0.0000 | 0.00 | 0.9513 | 901 | 475.8 | False (cos=0.000) |
| S4b_LocalSpike_Bus12 | HIS-ACO-GA | True | $948.07 | 0.0000 | 0.00 | 0.9554 | 174 | 116.0 | False (cos=0.874) |
| S4b_LocalSpike_Bus12 | HIS-GA | True | $948.07 | 0.0000 | 0.00 | 0.9555 | 174 | 109.0 | False (cos=0.874) |
| S4b_LocalSpike_Bus12 | SLSQP-OPF | True | $947.99 | 0.0000 | 0.00 | 0.9555 | 217 | 90.5 | False (cos=0.000) |
| S4b_LocalSpike_Bus12 | PSO-Valid | True | $948.22 | 0.0000 | 0.00 | 0.9555 | 901 | 490.5 | False (cos=0.000) |
| S4b_LocalSpike_Bus12 | GA-Valid | True | $954.63 | 0.0000 | 0.00 | 0.9561 | 901 | 455.8 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | HIS-ACO-GA+CD8 | True | $851.95 | 0.0000 | 28.68 | 0.9610 | 249 | 129.6 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | HIS-GA+CD8 | True | $867.11 | 0.0000 | 28.68 | 0.9610 | 249 | 151.5 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | SLSQP-OPF | False | $994.05 | 14.9726 | 0.00 | 0.8299 | 289 | 96.0 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | PSO-Valid | False | $1043.57 | 8.1978 | 0.00 | 0.8331 | 901 | 420.7 | False (cos=0.000) |
| S5_Outage_6_8_Peak1.20x | GA-Valid | False | $1040.94 | 8.1990 | 0.00 | 0.8329 | 901 | 450.3 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | HIS-ACO-GA+CD8 | True | $1029.09 | 0.0000 | 15.43 | 0.9567 | 242 | 145.0 | False (cos=1.000) |
| S6_Virus_Out12_13_22MW | HIS-GA+CD8 | True | $1029.09 | 0.0000 | 15.43 | 0.9567 | 242 | 140.7 | False (cos=1.000) |
| S6_Virus_Out12_13_22MW | SLSQP-OPF | False | $1098.37 | 27.5995 | 0.00 | 0.9481 | 61 | 22.9 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | PSO-Valid | False | $1086.84 | 15.6006 | 0.00 | 0.9490 | 901 | 472.8 | False (cos=0.000) |
| S6_Virus_Out12_13_22MW | GA-Valid | False | $1074.98 | 15.3781 | 0.00 | 0.9492 | 901 | 514.1 | False (cos=0.000) |
| S7_ValvePoint_POZ | HIS-ACO-GA | True | $842.86 | 0.0000 | 0.00 | 0.9557 | 223 | 144.5 | False (cos=0.000) |
| S7_ValvePoint_POZ | HIS-GA | True | $843.04 | 0.0000 | 0.00 | 0.9556 | 223 | 100.1 | False (cos=0.000) |
| S7_ValvePoint_POZ | SLSQP-OPF | True | $860.54 | 0.0000 | 0.00 | 0.9599 | 306 | 135.2 | False (cos=0.000) |
| S7_ValvePoint_POZ | PSO-Valid | True | $840.64 | 0.0000 | 0.00 | 0.9579 | 901 | 451.5 | False (cos=0.000) |
| S7_ValvePoint_POZ | GA-Valid | True | $844.05 | 0.0000 | 0.00 | 0.9594 | 901 | 566.0 | False (cos=0.000) |
| S8_IEEE57_140MVA | HIS-ACO-GA | True | $42057.43 | 0.0000 | 0.00 | 0.9413 | 93 | 2608.5 | False (cos=0.000) |
| S8_IEEE57_140MVA | HIS-GA | True | $42046.36 | 0.0000 | 0.00 | 0.9410 | 91 | 2306.9 | False (cos=0.000) |
| S8_IEEE57_140MVA | SLSQP-OPF | True | $42023.09 | 0.0000 | 0.00 | 0.9404 | 310 | 3537.0 | False (cos=0.000) |
| S8_IEEE57_140MVA | PSO-Valid | True | $42008.13 | 0.0000 | 0.00 | 0.9438 | 477 | 13727.9 | False (cos=0.000) |
| S8_IEEE57_140MVA | GA-Valid | True | $42651.86 | 0.0000 | 0.00 | 0.9428 | 477 | 15149.1 | False (cos=0.000) |

## 3. Multi-LLM & OmniRoute (`http://localhost:20128/api/v1`) Audit Trace

### S1_Base_30MW
- **GeneratorAgent-G5** -> `groq/qwen/qwen3.8-27b` (378.2 ms): GEN-5 confirms willingness to adjust dispatch within 0-30 MW limits. Current output 6.1 MW. Ready for new setpoint.
- **CD4HelperAgent** -> `gemini/gemini-flash-lite-latest` (608.4 ms): Base state S1. Branch 15 infected. No memory hit, zero load shed. Grid stable. CD4+ Helper T-Cell coordinating immune response; vigilance maintained.
- **ThymusComplianceAuditor** -> `cohere/command-a-03-2025` (1451.4 ms): PASS. All parameters within acceptable limits: feasible, cost reasonable, no over-generation, Vmin acceptable, no load shedding.

### S4_Peak_1.15x_MemHit
- **GeneratorAgent-G5** -> `groq/qwen/qwen3.8-27b` (240.0 ms): GEN-5 confirms willingness to adjust dispatch. Current output 5.9 MW within limits. Awaiting specific dispatch instructions from AGC.
- **CD4HelperAgent** -> `gemini/gemini-flash-lite-latest` (714.0 ms): Memory breach at branches 0 and 15! No load shed required yet. I am coordinating immune cytokine signals to stabilize power flow. Grid defenses holding steady.
- **ThymusComplianceAuditor** -> `cohere/command-a-03-2025` (1376.0 ms): PASS. All parameters within acceptable limits: feasible, no overshoot, Vmin above threshold, and no load shedding.

### S6_Virus_Out12_13_22MW
- **GeneratorAgent-G5** -> `groq/qwen/qwen3.8-27b` (370.2 ms): GEN-5 confirms willingness to adjust dispatch. Current 29.1 MW within limits. Awaiting specific setpoint instructions from AGC.
- **CD4HelperAgent** -> `gemini/gemini-flash-lite-latest` (661.8 ms): Severe multi-branch infection S6. Shedding 15.4MW. Memory clear. Activating cellular immunity: coordinating adaptive node isolation and rerouting power to stabilize grid congestion.
- **CD8KillerAgent** -> `gemini/gemini-flash-lite-latest` (778.6 ms): Viral overload (96.7MW) exceeds redispatch. Shedding 15.43MW acts as a targeted immune response, sacrificing peripheral tissue to save the central grid from total systemic collapse.
- **ThymusComplianceAuditor** -> `cohere/command-a-03-2025` (1097.1 ms): PASS. All parameters within acceptable limits: feasible solution, no over-generation, voltage within bounds, and load shedding acceptable.

### OmniRoute_LowLimit_Failover_Check
- **auditor** -> `omni_reasoning/cohere/command-a-03-2025` (3226.0 ms): Confirmed: Low-limit failover to localhost:20128 OmniRoute gateway completed cleanly post-benchmark.
