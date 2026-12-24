# Dynamic Multi-Seed Study (30 randomized scenarios) — paper IEEE 30-bus

Each seed: load ramp 0.85x->1.02x with SCADA noise (scenarios drawn so congestion is clearable by re-dispatch, as in the base paper), **t=5 sudden +8..12% jump**, **t=8 +10..14 MW spike at a random heavy bus**, **t=10 random line outage**. Dispatch from step t is held until load t+1 arrives (forward overload).

| Method | Fwd overload (MW) mean ± std | Steps hit /14 (mean) | Overload at decision time (MW) | Mean cost ($/hr) | Load shed (MW) | Fast loop mean / max (ms) | AI calls / run | AI time (ms) | AI fallbacks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Paper PSO (reactive) | 21.24 ± 15.49 | 8.3 | 0.00 | 831.69 | 0.00 | 1520 / 3049 | 0.0 | 0 | 0 |
| Immune-KS (reactive) | 22.06 ± 16.35 | 8.2 | 0.00 | 833.07 | 0.00 | 39 / 622 | 0.0 | 0 | 0 |
| Immune-KS predictive (old) | 15.04 ± 11.10 | 5.8 | 0.00 | 835.34 | 0.00 | 51 / 957 | 0.0 | 0 | 0 |
| Adaptive + rules | 10.35 ± 3.11 | 2.1 | 0.00 | 849.67 | 0.00 | 89 / 838 | 5.2 | 0 | 0 |
| Adaptive + AI (LLM) | 10.35 ± 3.11 | 2.1 | 0.00 | 849.67 | 0.00 | 91 / 810 | 5.2 | 0 | 0 |

**Paired Wilcoxon signed-rank tests on forward overload:**

- Adaptive + AI (LLM) vs Paper PSO (reactive): +51.3% reduction, p = 3.725e-09
- Adaptive + rules vs Paper PSO (reactive): +51.3% reduction, p = 3.725e-09
- Adaptive + AI (LLM) vs Immune-KS (reactive): +53.1% reduction, p = 1.863e-09
- Adaptive + rules vs Immune-KS (reactive): +53.1% reduction, p = 1.863e-09
- Adaptive + AI (LLM) vs Adaptive + rules: +0.0% reduction, p = nan

Reduction vs paper PSO: rules 51.3%, AI 51.3%.

## Per-seed forward overload (MW)

| Seed | Jump | Spike | Outage | Paper PSO (reactive) | Immune-KS (reactive) | Immune-KS predictive (old) | Adaptive + rules | Adaptive + AI (LLM) |
|---:|---:|---|---|---:|---:|---:|---:|---:|
| 0 | +10.5% | bus 12 +10.2 MW | 22-24 | 15.95 | 15.62 | 12.47 | 11.28 | 11.28 |
| 1 | +10.0% | bus 21 +10.6 MW | 3-4 | 64.16 | 65.01 | 41.98 | 12.20 | 12.20 |
| 2 | +9.0% | bus 7 +13.3 MW | 4-12 | 14.75 | 15.60 | 8.54 | 10.61 | 10.61 |
| 3 | +8.3% | bus 7 +13.2 MW | 16-17 | 9.05 | 9.13 | 5.46 | 5.31 | 5.31 |
| 4 | +9.5% | bus 21 +13.6 MW | 16-17 | 20.13 | 20.66 | 12.80 | 10.90 | 10.90 |
| 5 | +11.2% | bus 7 +12.1 MW | 16-17 | 13.31 | 13.94 | 11.10 | 9.55 | 9.55 |
| 6 | +10.2% | bus 12 +11.5 MW | 4-12 | 17.57 | 17.88 | 14.45 | 7.79 | 7.79 |
| 7 | +10.5% | bus 21 +13.1 MW | 3-4 | 63.25 | 69.09 | 44.48 | 15.29 | 15.29 |
| 8 | +11.1% | bus 7 +13.5 MW | 9-10 | 14.15 | 14.02 | 12.68 | 10.23 | 10.23 |
| 9 | +11.3% | bus 21 +10.9 MW | 22-24 | 18.50 | 19.41 | 12.28 | 12.44 | 12.44 |
| 10 | +8.1% | bus 21 +13.5 MW | 16-17 | 17.84 | 18.75 | 9.68 | 10.01 | 10.01 |
| 11 | +8.5% | bus 21 +12.4 MW | 22-24 | 15.73 | 16.91 | 11.64 | 10.42 | 10.42 |
| 12 | +8.8% | bus 21 +10.4 MW | 22-24 | 13.40 | 13.80 | 8.25 | 8.95 | 8.95 |
| 13 | +10.2% | bus 21 +11.7 MW | 9-10 | 17.28 | 18.37 | 12.44 | 11.09 | 11.09 |
| 14 | +11.3% | bus 21 +12.8 MW | 16-17 | 25.08 | 25.99 | 18.34 | 14.04 | 14.04 |
| 15 | +10.8% | bus 21 +11.4 MW | 9-10 | 15.98 | 17.51 | 11.50 | 11.19 | 11.19 |
| 16 | +11.3% | bus 21 +13.2 MW | 22-24 | 21.33 | 21.83 | 12.56 | 13.88 | 13.88 |
| 17 | +11.4% | bus 7 +12.2 MW | 16-17 | 12.52 | 12.85 | 9.95 | 0.44 | 0.44 |
| 18 | +11.6% | bus 7 +10.3 MW | 22-24 | 15.37 | 15.74 | 11.54 | 14.16 | 14.16 |
| 19 | +11.6% | bus 21 +12.2 MW | 4-12 | 30.68 | 32.74 | 21.10 | 13.73 | 13.73 |
| 20 | +9.1% | bus 7 +13.0 MW | 22-24 | 15.06 | 14.48 | 12.05 | 10.95 | 10.95 |
| 21 | +11.6% | bus 21 +10.0 MW | 16-17 | 20.29 | 23.74 | 18.54 | 13.02 | 13.02 |
| 22 | +9.5% | bus 21 +10.4 MW | 9-10 | 15.11 | 14.47 | 9.22 | 9.77 | 9.77 |
| 23 | +10.8% | bus 12 +10.5 MW | 16-17 | 7.81 | 8.17 | 3.94 | 7.83 | 7.83 |
| 24 | +9.3% | bus 21 +12.3 MW | 3-4 | 66.98 | 69.29 | 51.11 | 12.88 | 12.88 |
| 25 | +11.9% | bus 7 +10.9 MW | 16-17 | 14.62 | 14.76 | 12.27 | 10.34 | 10.34 |
| 26 | +10.0% | bus 12 +10.3 MW | 4-12 | 16.38 | 16.82 | 11.73 | 7.48 | 7.48 |
| 27 | +10.2% | bus 21 +13.9 MW | 4-12 | 29.95 | 30.99 | 18.79 | 11.82 | 11.82 |
| 28 | +11.6% | bus 7 +10.4 MW | 9-10 | 9.52 | 8.99 | 8.70 | 8.56 | 8.56 |
| 29 | +8.2% | bus 12 +12.1 MW | 16-17 | 5.55 | 5.12 | 1.60 | 4.30 | 4.30 |

## Seed 0 trace: Adaptive + AI actions and adaptations

| t | Action | Anomalies detected | AI adaptation (applies next step) |
|---:|---|---|---|
| 0 | PREEMPTIVE_HEAL | - | - |
| 1 | HOLD | - | - |
| 2 | HOLD | - | - |
| 3 | HOLD | - | - |
| 4 | HOLD | - | - |
| 5 | PREEMPTIVE_HEAL | LOAD_JUMP(+21.0MW vs forecast) | rule-based adaptation |
| 6 | PREEMPTIVE_HEAL | LOAD_JUMP(-13.9MW vs forecast) | rule-based adaptation |
| 7 | PREEMPTIVE_HEAL | LOAD_JUMP(-6.4MW vs forecast) | rule-based adaptation |
| 8 | PREEMPTIVE_HEAL | LOAD_JUMP(+11.3MW vs forecast); LOCAL_SPIKE(bus 12, cos=0.9869) | rule-based adaptation |
| 9 | PREEMPTIVE_HEAL | LOAD_JUMP(-8.7MW vs forecast) | rule-based adaptation |
| 10 | PREEMPTIVE_HEAL | TOPOLOGY(outages [30]) | rule-based adaptation |
| 11 | PREEMPTIVE_HEAL | - | - |
| 12 | PREEMPTIVE_HEAL | - | - |
| 13 | CURE_NOW | - | - |

![dynamic](dynamic_study.png)
