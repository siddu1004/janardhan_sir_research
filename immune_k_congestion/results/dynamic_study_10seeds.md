# Dynamic Multi-Seed Study (10 randomized scenarios) — paper IEEE 30-bus

Each seed: load ramp 0.85x->1.02x with SCADA noise (scenarios drawn so congestion is clearable by re-dispatch, as in the base paper), **t=5 sudden +8..12% jump**, **t=8 +10..14 MW spike at a random heavy bus**, **t=10 random line outage**. Dispatch from step t is held until load t+1 arrives (forward overload).

| Method | Fwd overload (MW) mean ± std | Steps hit /14 (mean) | Overload at decision time (MW) | Mean cost ($/hr) | Load shed (MW) | Fast loop mean / max (ms) | AI calls / run | AI time (ms) | AI fallbacks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Paper PSO (reactive) | 25.08 ± 19.53 | 8.3 | 0.00 | 831.37 | 0.00 | 1940 / 3222 | 0.0 | 0 | 0 |
| Immune-KS (reactive) | 26.04 ± 20.75 | 8.2 | 0.00 | 833.35 | 0.00 | 45 / 456 | 0.0 | 0 | 0 |
| Immune-KS predictive (old) | 17.62 ± 13.04 | 6.0 | 0.00 | 835.91 | 0.00 | 68 / 1297 | 0.0 | 0 | 0 |
| Adaptive + rules | 10.56 ± 2.56 | 2.2 | 0.00 | 847.99 | 0.00 | 114 / 822 | 5.6 | 0 | 0 |
| Adaptive + AI (LLM) | 16.64 ± 13.43 | 1.9 | 0.00 | 848.73 | 0.00 | 140 / 763 | 5.6 | 3627 | 16 |

**Paired Wilcoxon signed-rank tests on forward overload:**

- Adaptive + AI (LLM) vs Paper PSO (reactive): +33.6% reduction, p = 0.001953
- Adaptive + rules vs Paper PSO (reactive): +57.9% reduction, p = 0.001953
- Adaptive + AI (LLM) vs Immune-KS (reactive): +36.1% reduction, p = 0.001953
- Adaptive + rules vs Immune-KS (reactive): +59.4% reduction, p = 0.001953
- Adaptive + AI (LLM) vs Adaptive + rules: -57.6% reduction, p = 0.4375

Reduction vs paper PSO: rules 57.9%, AI 33.6%.

## Per-seed forward overload (MW)

| Seed | Jump | Spike | Outage | Paper PSO (reactive) | Immune-KS (reactive) | Immune-KS predictive (old) | Adaptive + rules | Adaptive + AI (LLM) |
|---:|---:|---|---|---:|---:|---:|---:|---:|
| 0 | +10.5% | bus 12 +10.2 MW | 22-24 | 15.95 | 15.62 | 12.47 | 11.28 | 8.45 |
| 1 | +10.0% | bus 21 +10.6 MW | 3-4 | 64.16 | 65.01 | 41.98 | 12.20 | 42.06 |
| 2 | +9.0% | bus 7 +13.3 MW | 4-12 | 14.75 | 15.60 | 8.54 | 10.61 | 10.61 |
| 3 | +8.3% | bus 7 +13.2 MW | 16-17 | 9.05 | 9.13 | 5.46 | 5.31 | 5.31 |
| 4 | +9.5% | bus 21 +13.6 MW | 16-17 | 20.13 | 20.66 | 12.80 | 10.90 | 10.84 |
| 5 | +11.2% | bus 7 +12.1 MW | 16-17 | 13.31 | 13.94 | 11.10 | 9.55 | 9.55 |
| 6 | +10.2% | bus 12 +11.5 MW | 4-12 | 17.57 | 17.88 | 14.45 | 7.79 | 12.75 |
| 7 | +10.5% | bus 21 +13.1 MW | 3-4 | 63.25 | 69.09 | 44.48 | 15.29 | 44.33 |
| 8 | +11.1% | bus 7 +13.5 MW | 9-10 | 14.15 | 14.02 | 12.68 | 10.23 | 10.23 |
| 9 | +11.3% | bus 21 +10.9 MW | 22-24 | 18.50 | 19.41 | 12.28 | 12.44 | 12.27 |

## Seed 0 trace: Adaptive + AI actions and adaptations

| t | Action | Anomalies detected | AI adaptation (applies next step) |
|---:|---|---|---|
| 0 | PREEMPTIVE_HEAL | - | - |
| 1 | HOLD | - | - |
| 2 | HOLD | - | - |
| 3 | HOLD | - | - |
| 4 | HOLD | - | - |
| 5 | PREEMPTIVE_HEAL | LOAD_JUMP(+21.0MW vs forecast) | [sfp_router/auto] High loading and sudden load jump require increased safety margin. |
| 6 | PREEMPTIVE_HEAL | LOAD_JUMP(-13.9MW vs forecast) | [sfp_router/auto] Raise protection for sudden load jump and high current loading. |
| 7 | PREEMPTIVE_HEAL | LOAD_JUMP(-6.4MW vs forecast) | [sfp_router/auto] Minor negative load jump with high existing loading; slightly adjust safety marg |
| 8 | PREEMPTIVE_HEAL | LOAD_JUMP(+11.3MW vs forecast); LOCAL_SPIKE(bus 12, cos=0.9869) | [sfp_router/auto] Preemptive healing for sudden load jump and bus spike. |
| 9 | PREEMPTIVE_HEAL | LOAD_JUMP(-8.7MW vs forecast) | AI unavailable (Expecting value: line 1 column 1 (char 0) -> rule-based adaptation |
| 10 | PREEMPTIVE_HEAL | TOPOLOGY(outages [30]) | [sfp_router/auto] Topology outage anomaly with high loading requires maximum safety margin. |
| 11 | CURE_NOW | - | - |
| 12 | CURE_NOW | - | - |
| 13 | CURE_NOW | - | - |

![dynamic](dynamic_study.png)
