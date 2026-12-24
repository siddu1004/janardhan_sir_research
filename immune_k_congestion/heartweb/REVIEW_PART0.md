# HeartWeb Part 0 & SPEC Review (`body.py`, branch `paper-2`)

> **Synthetic data disclosure:** `heartweb/body.py` generates synthetic 15-minute multi-day load trajectories on IEEE 30-bus (`case30`) because no public real substation load dataset is yet wired into Part 0.

## 1. Unit Test & Multi-Seed Simulation Audit

- **Unit tests (`pytest immune_k_congestion/heartweb/test_body.py -q`):** **8/8 passed** (reproducibility by seed, spectral 3-area partition, area peak profiles, equal-incremental-cost dispatch bounds and offline handling, 100% power-flow convergence on 7-day smoke test, consistent congestion labels, single-step `wind` transients with `real=False`, and smooth midnight interpolation).
- **5-seed × 30-day diagnostic (`14,400` total AC power flows):**

| Seed | Converged | Congested steps | Persistent (>=30 min) | Max loading (%) | `sigma_min(J)` range | `wind` (cong) | `heatwave` (cong) | `demand_spike` (cong) | `line_outage` (cong) | `gen_trip` (cong) |
|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 0 | 2880/2880 | 148 (5.1%) | 140 (4.9%) | 112.7% | 0.186–0.219 | 137 (10) | 3 (45) | 4 (0) | 3 (20) | 2 (0) |
| 1 | 2880/2880 | 159 (5.5%) | 149 (5.2%) | 136.5% | 0.213–0.219 | 107 (7) | 3 (70) | 4 (4) | 3 (6) | 2 (23) |
| 2 | 2880/2880 | 151 (5.2%) | 147 (5.1%) | 130.1% | 0.152–0.220 | 122 (9) | 3 (69) | 4 (0) | 3 (8) | 2 (8) |
| 3 | 2880/2880 | 239 (8.3%) | 236 (8.2%) | 139.4% | 0.210–0.219 | 141 (9) | 3 (44) | 4 (5) | 3 (4) | 2 (13) |
| 4 | 2880/2880 | 223 (7.7%) | 213 (7.4%) | 129.8% | 0.103–0.219 | 101 (7) | 3 (66) | 4 (0) | 3 (32) | 2 (8) |

## 2. Spec & Design Strengths

1. **Physically honest re-anchoring (`SPEC.md` Sec. 1):** Replacing 50 Hz harmonic claims with daily/weekly load cycles (`24h`, `12h`, `8h`, `6h`, weekly), static Jacobian singular value `sigma_min(J)` for voltage stress, and generator bus angle spread (`max(Va)-min(Va)`) avoids impossible AC-power-flow claims.
2. **Non-sinusoidal truth signal:** Area shapes (`residential`, `industrial`, `commercial`) use smooth Gaussian bumps and plateaus (`body.py`), so Fourier/harmonic models in Part 1 must genuinely learn coefficients from data rather than recovering planted sinusoids.
3. **Rich per-step observability (`body.py` outputs):** Provides `Vm`, `Va`, `Pg`, `Qg`, `Pf`, `Pt`, `loading`, `sigma_min`, `max_loading`, `vmin`, `converged`, `line_out`, `gen_on`, `Pd`, `Qd`, `areas`, `congested`, `congested_persistent`, and `event_active` — allowing Part 1 (Heart) and Part 2 (Web) to operate purely as observers with zero extra power-flow calls.

## 3. Gaps / Technical Notes for Parts 1–5

1. **IEEE 30-bus only on `paper-2` right now:** `body.py` imports `load_case30` only (`case118_pypower.py` lives on branch `exp/ablation-largecases`). Extending `body.py` to IEEE 118-bus requires cherry-picking/importing `load_case118` and calibrating `line_limit`/`peak_scale` in a future commit.
2. **Single-event vs. congestion overlap:** On several seeds (`0`, `2`, `4`), localized `demand_spike` events (+20–35% on a single bus) often occur outside peak area hours and yield `0` congested steps while active; therefore Part 2 event evaluation should separate (a) **event-type resonance classification** during active events and (b) **congestion-causing event filtering** (`wind` vs persistent threats).
3. **Thermal vs. voltage CSD boundary:** As `SPEC.md` notes, `sigma_min(J)` reflects voltage margin drop (seen clearly in seed 4 dropping to `0.103` during severe stress), whereas thermal overloads (`loading > 1.0`) require direct horizon forecasting (`loading_hat(t+1..t+H)`).
