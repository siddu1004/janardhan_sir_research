# Healing Study — damage-based vs uniform safety margin (paper IEEE 30-bus case)

Resilience = overload when load later grows with the dispatch held fixed (no re-dispatch).

| Method | Margin budget | Max / mean margin applied | Cost ($/hr) | Extra cost | Feasible | Min headroom (MW) | Over @ +5% load (MW) | Max loading @ +5% | Over @ +10% load (MW) | Max loading @ +10% | AC flows |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| No margin (pure cure) | 0% | 0.0% / 0.0% | 806.46 | +0.00 | True | 0.01 | 0.06 | 100.2% | 5.95 | 119.4% | 4 |
| Damage-based | 5% | 2.5% / 0.2% | 806.88 | +0.42 | True | 0.43 | 0.00 | 98.8% | 6.30 | 121.0% | 4 |
| Uniform | 5% | 5.0% / 5.0% | 808.78 | +2.32 | True | 1.51 | 0.00 | 99.8% | 6.73 | 122.4% | 4 |
| Damage-based | 10% | 5.0% / 0.4% | 807.60 | +1.13 | True | 0.85 | 0.00 | 99.2% | 6.53 | 121.8% | 4 |
| Uniform | 10% | 10.0% / 10.0% | 811.82 | +5.36 | True | 3.01 | 0.39 | 101.3% | 7.25 | 123.9% | 4 |
| Damage-based | 15% | 7.5% / 0.6% | 808.36 | +1.90 | True | 1.28 | 0.00 | 99.6% | 6.66 | 122.2% | 4 |
| Uniform | 15% | 15.0% / 15.0% | 818.22 | +11.76 | True | 4.51 | 0.00 | 98.4% | 6.32 | 121.1% | 4 |
| Damage-based | 20% | 10.0% / 0.8% | 809.16 | +2.69 | True | 1.70 | 0.00 | 100.0% | 6.79 | 122.6% | 4 |
| Uniform | 20% | 20.0% / 20.0% | 833.90 | +27.44 | True | 6.00 | 0.00 | 94.5% | 5.14 | 117.1% | 4 |
| Paper PSO (as published) | - | - | 817.45 | +10.99 | False | -0.03 | 9.35 | 122.8% | 22.91 | 145.6% | 1301 |

![healing](healing_study.png)
