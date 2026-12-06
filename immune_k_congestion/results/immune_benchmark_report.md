# HIS-CM + Two-Way AI-MAS Benchmark Report (IEEE 30-Bus)

- **Baseline (1.00x):** Initial overload on Line [15] = `37.00 MW` (ATC = `-7.00 MW`), initial true cost = `$862.04`.
- **HIS-CM S1 Dispatch (MW):** `[G0(slack)=42.82, G1=57.18, G2=50.00, G3=15.83, G4=5.08, G5=21.07]` -> Cost `$806.48`, Line 15 flow `21.07 MW` (ATC `8.93 MW`).
- **AI Cortex Directive (S1):** `innate_plus_clonal` — Single/moderate primary antigen (1 infected, 7.00 MW over); cytokine innate projection + standard CLONALG.
- **AI Audit Verdict (S1):** APPROVED: 0 overloads (peak 29.97/30.0 MW), V in [0.9587, 1.0000] pu, slack within limits, cost reduced by $55.56 ($862.04 -> $806.48).

## Benchmark Table (3 seeds each for PSO / GA / HIS-CM)

| Scenario | Method | Feasible | Best Cost ($) | Mean Cost ($) | Max Flow (MW) | Overload (MW) | Mean AC-PF Evals | Mean Time (ms) | Notes |
|---|---|---|---|---|---|---|---|---|---|
| S1_Base_1.00x | Paper_PSO_Unbilled_Reported | True | 637.09 | inf | 29.98 | 0.0 | 1301.0 | 682.9 | True NR cost=817.35 (slack unbilled bug) |
| S1_Base_1.00x | PSO_Corrected | True | 806.46 | 806.46 | 29.999 | 0.0 | 1301.0 | 686.6 |  |
| S1_Base_1.00x | GA_RealCoded | True | 806.54 | 806.7 | 29.943 | 0.0 | 1010.0 | 545.6 |  |
| S1_Base_1.00x | HIS-CM_TwoWay_AI_MAS | True | 806.48 | 806.49 | 29.974 | 0.0 | 202.0 | 104.0 | innate_plus_clonal |
| S1_Base_1.00x | SLSQP_ACOPF_Yardstick | True | 806.46 | 806.46 | 30.0 | 0.0 | 328 | 0.0 |  |
| S2_Surge_1.15x | PSO_Corrected | True | 924.1 | 924.39 | 29.999 | 0.0 | 1301.0 | 691.7 |  |
| S2_Surge_1.15x | GA_RealCoded | True | 925.17 | 925.48 | 29.982 | 0.0 | 1010.0 | 573.6 |  |
| S2_Surge_1.15x | HIS-CM_TwoWay_AI_MAS | True | 925.16 | 927.02 | 29.958 | 0.0 | 687.0 | 396.0 | aggressive_clonal |
| S2_Surge_1.15x | SLSQP_ACOPF_Yardstick | True | 923.91 | 923.91 | 30.0 | 0.0 | 299 | 0.0 |  |
| S3_Repeat_1.02x | PSO_Corrected | True | 821.34 | 821.34 | 29.998 | 0.0 | 1301.0 | 644.9 |  |
| S3_Repeat_1.02x | GA_RealCoded | True | 821.39 | 821.81 | 29.979 | 0.0 | 1010.0 | 557.9 |  |
| S3_Repeat_1.02x | HIS-CM_Cold | True | 821.37 | 822.22 | 29.971 | 0.0 | 472.0 | 258.6 |  |
| S3_Repeat_1.02x | HIS-CM_MemoryRecall | True | 821.36 | 821.42 | 29.987 | 0.0 | 172.0 | 90.6 | memory_hit=True |
| S3_Repeat_1.02x | SLSQP_ACOPF_Yardstick | True | 821.33 | 821.33 | 30.0 | 0.0 | 339 | 0.0 |  |
| S4_N1_Line5_Out | PSO_Corrected | True | 817.52 | 819.01 | 29.984 | 0.0 | 1301.0 | 670.8 |  |
| S4_N1_Line5_Out | GA_RealCoded | True | 818.66 | 821.61 | 29.928 | 0.0 | 1010.0 | 533.0 |  |
| S4_N1_Line5_Out | HIS-CM_TwoWay_AI_MAS | True | 817.44 | 819.56 | 29.999 | 0.0 | 582.0 | 308.4 | aggressive_clonal |
| S4_N1_Line5_Out | SLSQP_ACOPF_Yardstick | True | 817.15 | 817.15 | 30.0 | 0.0 | 419 | 0.0 |  |
| S5_Healthy_0.80x | HIS-CM_SelfTolerance | True | 691.81 | 691.81 | 29.691 | 0.0 | 1 | 0.0 | gens=0 memory_hit=False |

## Sample Two-Way MAS + AI Message Trace (`mas_message_log.json`, first 14 messages)

```text
[01] LineSensorAgent -> ImmuneManagerAgent (ANTIGEN_ALERT)
[02] ImmuneManagerAgent -> CytokineService (CYTOKINE_QUERY)
[03] CytokineService -> ImmuneManagerAgent (CYTOKINE_RESPONSE)
[04] ImmuneManagerAgent -> AICortex:DeterministicExpertCortex (Local Physics-AI) (AI_CONSULT_REQUEST)
[05] AICortex:DeterministicExpertCortex (Local Physics-AI) -> ImmuneManagerAgent (AI_STRATEGY_DIRECTIVE)
[06] ImmuneManagerAgent -> GeneratorAgent_G1 (DISPATCH_PROPOSAL)
[07] GeneratorAgent_G1 -> ImmuneManagerAgent (DISPATCH_ACK)
[08] ImmuneManagerAgent -> GeneratorAgent_G2 (DISPATCH_PROPOSAL)
[09] GeneratorAgent_G2 -> ImmuneManagerAgent (DISPATCH_ACK)
[10] ImmuneManagerAgent -> GeneratorAgent_G3 (DISPATCH_PROPOSAL)
[11] GeneratorAgent_G3 -> ImmuneManagerAgent (DISPATCH_ACK)
[12] ImmuneManagerAgent -> GeneratorAgent_G4 (DISPATCH_PROPOSAL)
[13] GeneratorAgent_G4 -> ImmuneManagerAgent (DISPATCH_ACK)
[14] ImmuneManagerAgent -> GeneratorAgent_G5 (DISPATCH_PROPOSAL)
```
