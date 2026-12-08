# Immune-KS Revision Numbers (Ready-to-Paste Slots for `congestion_manuscript_revised.docx`)

All numbers below were reproduced on branch `exp/ablation-largecases` after merging the fresh-power-flow audit (`_fresh_audit`, PR #3) and `baseline_acopf.py` (`origin/claude/congestion-algorithm-questions-bd444d`), using single-threaded BLAS (`OMP/OPENBLAS/MKL/NUMEXPR=1`) and `--no-llm` for dynamic runs. Where `--workers 8` was used for 30-seed dynamic sweeps and 10-seed large-case PSO runs, each worker process pinned single-threaded BLAS and Immune-KS / AC-OPF large-case timings remained strictly serial.

---

## 1. Timing Hygiene Reconciliation (Sec. VII-A Yellow Highlight)

**Explanation to paste in Sec. VII-A:**
> All Case 1 timings originate from the identical codebase (`ImmuneKSolver`) after adding the fresh-power-flow `_fresh_audit` verification (`5` AC flows on Case 1, `13` AC flows on Case 2). In the earlier `paper_headtohead.py` run, timings were collected without uniform single-thread BLAS pinning and warmup hygiene, while Case 2 PSO ran inside a 14-worker pool. Under uniform timing hygiene (one warm-up solve, single-threaded BLAS, serial execution; Table below), Immune-KS solves Case 1 (30 seeds) in **45.76 ms mean (46.52 ms median)** versus **2,564.1 ms mean (2,566.4 ms median)** for serial Corrected PSO (**55–56x speedup**), matching exact `AC-OPF (fixed V)` cost (`$806.46/hr`, `616.6 ms`) while **13.3x faster**. On Case 2 (10 seeds), Immune-KS solves in **180.92 ms mean (181.29 ms median)** at **$42,023.28/hr** versus **$42,022.65/hr** for `AC-OPF (fixed V)` (+$0.63/hr, +0.0015%, **4.3x faster** than `772.8 ms` AC-OPF) and versus **6,364.8 ms mean (5,550.0 ms median)** for serial Corrected PSO (**31–35x speedup**).

| Case | Method | Seeds | Feasible | Cost ($/hr) | AC Flows | Mean (ms) | Median (ms) |
|---|---|---:|---|---:|---:|---:|---:|
| 30-bus 1.00x | Immune-KS | 30 | 30/30 | 806.46 | 5.0 | 45.76 | 46.52 |
| 30-bus 1.00x | Corrected PSO (serial) | 30 | 30/30 | 806.46 | 1301 | 2,564.1 | 2,566.4 |
| 30-bus 1.00x | AC-OPF (fixed V) | 1 | True | 806.46 | — | 616.6 | 616.6 |
| 30-bus 1.00x | AC-OPF (free V) | 1 | True | 804.91 | — | 845.3 | 845.3 |
| 57-bus 1.00x | Immune-KS | 10 | 10/10 | 42,023.28 | 13.0 | 180.92 | 181.29 |
| 57-bus 1.00x | Corrected PSO (serial) | 10 | 10/10 | 42,029.87 | 1301 | 6,364.8 | 5,550.0 |
| 57-bus 1.00x | AC-OPF (fixed V) | 1 | True | 42,022.65 | — | 772.8 | 772.8 |
| 57-bus 1.00x | AC-OPF (free V) | 1 | True | 41,907.52 | — | 368.8 | 368.8 |

*(Source: `results/ablation_static.md`, Sec. 4 / `results/ablation_timing_hygiene.csv`.)*

---

## 2. Sec. VII-F — Component Ablation (Ready-to-Paste Text & Tables IX–X)

**Paragraph to paste in Sec. VII-F:**
> Tables IX and X report one-at-a-time component ablations across the 30-seed dynamic benchmark (with Holm–Bonferroni adjusted two-sided paired Wilcoxon *p*-values against the full controller) and static hard cases under the fresh-audit solver. Five findings emerge:
> 1. **Forecasting and anomaly adaptation matter dynamically:** removing forecast/hold degrades forward overload from **10.35 ± 3.11 MW** to **16.75 ± 11.98 MW** ($p_{\text{Holm}} = 2.24 \times 10^{-8}$), and removing anomaly adaptation degrades overload to **12.19 ± 5.68 MW** ($p_{\text{Holm}} = 5.35 \times 10^{-4}$), nearly doubling run-to-run standard deviation.
> 2. **`HOLD` trade-off (control switching vs. inter-step overload):** disabling `HOLD` alone (re-solving every interval against the forecast envelope) cuts cumulative forward overload to **4.13 ± 2.55 MW** ($p_{\text{Holm}} = 1.28 \times 10^{-5}$) at virtually identical mean fuel cost (**\$848.36/hr** vs **\$849.67/hr**). Quantifying generator switching directly resolves the trade-off honestly: `HOLD` eliminates **32.9% of redispatch events** (**9.40/14** vs **14.00/14** steps with any controllable movement > 0.01 MW) and lowers mean step latency (**130.1 ms** vs **169.8 ms**), whereas cumulative generator travel `sum(|ΔPg|)` is nearly identical (**257.8 ± 42.6 MW** with `HOLD` vs **260.8 ± 42.6 MW** without `HOLD`, −1.2%). Thus `HOLD` justifies itself by cutting switching frequency and compute cycles on calm intervals, at the measured cost of higher inter-step overload exposure within the safe envelope.
> 3. **Stress-weighted margins beat equal-headroom uniform tightening:** replacing targeted per-line margins with a uniform margin of equal total network headroom worsens dynamic overload to **13.64 ± 5.90 MW** (4.13 steps hit, $p_{\text{Holm}} = 1.28 \times 10^{-5}$). Applying a full uniform 5% margin to every branch lowers overload slightly to **8.98 ± 2.40 MW** ($p_{\text{Holm}} = 5.35 \times 10^{-4}$) but raises fuel cost from **\$849.67/hr** to **\$857.20/hr** (+\$7.53/hr). In static 30-bus healing at a 5% budget, targeted margins eliminate +5% load-growth overload (**0.00 MW**) for **+\$0.42/hr**, whereas equal-headroom uniform tightening (0.18% on all lines, +\$0.03/hr) fails to eliminate +5% overload (**0.01 MW**) and full 5% uniform tightening costs **+\$2.32/hr**.
> 4. **Fallback search, QP refinement, and load shedding govern hard static regimes:** on 57-bus at 1.05x load, removing fallback search collapses feasibility from **10/10** (\$46,569.66/hr, 148.1 flows) to **0/10**; on non-smooth 30-bus valve-point+POZ (S7), removing fallback worsens cost from **\$829.94/hr** to **\$881.47/hr**; on outage crisis S6, removing load shedding drops feasibility from **10/10** (15.43 MW shed) to **0/10**. Removing QP refinement degrades 57-bus 1.00x LP-only cost from **\$42,023.28/hr** to **\$42,700.81/hr** (+\$677.53/hr) and forces 88-flow swarm recovery on 30-bus 1.00x (\$808.52/hr vs \$806.46/hr).
> 5. **Recall shows zero benefit in isolated or default per-step solves:** because the dynamic executor instantiates an ephemeral vault inside each `heal()` call and cold single-shot benchmarks start empty, disabling recall yields identical metrics (**10.35 ± 3.11 MW**, $p_{\text{Holm}} = 1.0$; 0 cold hits). Recall provides step-latency and flow savings (`49.30 -> 32.27 -> 36.73 -> 26.02 ms`; `5 -> 5 -> 5 -> 4` flows vs `5` throughout without recall) only when sequential operating points (`1.00x -> 1.02x -> 1.05x -> 1.002x`) share a persistent vault.

### Table IX — Dynamic Ablation, IEEE 30-Bus (`n = 30` seeds; `n = 10` continuity included)

| Variant (one component off) | Fwd. overload (MW) `n=30` | Steps hit (/14) | Total \|ΔPg\| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | Mean / Med step (ms) | *p* raw vs full | *p* (Holm) vs full | `n=10` Fwd. overload |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full method | 10.35 ± 3.11 | 2.10 | 257.8 ± 42.6 | 9.40 | 849.67 | 130.1 / 99.0 | — | — | 10.56 ± 2.56 |
| Without recall | 10.35 ± 3.11 | 2.10 | 257.8 ± 42.6 | 9.40 | 849.67 | 124.2 / 93.3 | 1 | 1 | 10.56 ± 2.56 |
| Without stress-weighted margins (equal headroom) | 13.64 ± 5.90 | 4.13 | 241.5 ± 54.8 | 10.03 | 840.32 | 125.7 / 98.1 | 2.563e-06 | 1.282e-05 | 14.69 ± 6.67 |
| Without stress-weighted margins (uniform 5%) | 8.98 ± 2.40 | 1.80 | 256.5 ± 32.5 | 7.77 | 857.20 | 105.4 / 67.6 | 0.0002563 | 0.000535 | 9.54 ± 1.89 |
| Without forecast and hold logic | 16.75 ± 11.98 | 3.00 | 191.6 ± 34.8 | 14.00 | 836.92 | 130.8 / 108.7 | 3.725e-09 | 2.235e-08 | 20.29 ± 15.24 |
| Without hold only | 4.13 ± 2.55 | 1.77 | 260.8 ± 42.6 | 14.00 | 848.36 | 169.8 / 109.0 | 2.563e-06 | 1.282e-05 | 4.09 ± 2.61 |
| Without anomaly adaptation | 12.19 ± 5.68 | 2.37 | 220.3 ± 28.8 | 8.37 | 842.49 | 89.9 / 89.9 | 0.0001783 | 0.000535 | 14.41 ± 7.24 |

### Table X — Static Ablation on Standard & Hard Cases (`n = 30` for 30-bus base, `n = 10` others)

| Case / load | Variant | Cost ($/hr) | Feasible | AC flows | Mean / Med time (ms) | Shed (MW) |
|---|---|---:|---|---:|---:|---:|
| 30-bus 1.00x | Full | 806.46 ± 0.00 | 30/30 | 5.0 | 51.09 / 49.84 | 0.00 |
| 30-bus 1.00x | Without QP refinement | 808.52 ± 1.46 | 30/30 | 88.0 | 180.80 / 178.61 | 0.00 |
| 57-bus 1.00x | Full | 42,023.28 ± 0.00 | 10/10 | 13.0 | 162.75 / 162.59 | 0.00 |
| 57-bus 1.00x | Without QP refinement | 42,700.81 ± 0.00 | 10/10 | 4.0 | 50.35 / 49.47 | 0.00 |
| 57-bus 1.05x | Full | 46,569.66 ± 153.74 | 10/10 | 148.1 | 454.45 / 403.63 | 0.00 |
| 57-bus 1.05x | Without fallback search | 44,968.17 ± 0.00 | 0/10 | 5.0 | 36.92 / 37.70 | 0.00 |
| 57-bus 1.05x | Without QP refinement | 47,189.62 ± 0.00 | 10/10 | 4.0 | 31.43 / 30.85 | 0.00 |
| 30-bus valve-point | Full | 835.05 ± 10.92 | 10/10 | 115.0 | 131.57 / 131.05 | 0.00 |
| 30-bus valve-point | Without fallback search | 882.34 ± 0.00 | 10/10 | 15.0 | 27.56 / 26.67 | 0.00 |
| 30-bus POZ | Full | 808.40 ± 0.92 | 10/10 | 101.0 | 119.08 / 115.79 | 0.00 |
| 30-bus POZ | Without fallback search | 817.68 ± 0.00 | 10/10 | 12.0 | 37.77 / 37.45 | 0.00 |
| 30-bus VP+POZ (S7) | Full | 829.94 ± 5.13 | 10/10 | 115.0 | 109.72 / 115.82 | 0.00 |
| 30-bus VP+POZ (S7) | Without fallback search | 881.47 ± 0.00 | 10/10 | 15.0 | 30.47 / 31.55 | 0.00 |
| 30-bus crisis (S6) | Full | 1,029.10 ± 0.02 | 10/10 | 239.0 | 201.59 / 211.09 | 15.43 |
| 30-bus crisis (S6) | Without load shedding | 1,080.53 ± 5.57 | 0/10 | 237.0 | 198.51 / 198.47 | 0.00 |

*(Source: `results/ablation_static.md`, `results/ablation_dynamic.md`.)*

---

## 3. Sec. VII-G — Corrected PSO Given the Same Forecast (Ready-to-Paste Text & Table XI)

**Paragraph to paste in Sec. VII-G:**
> To separate (1) forecasting, (2) the redispatch optimizer, and (3) margin design, Table XI evaluates Corrected PSO coupled to the identical 2-state Kalman forecaster, non-anomalous EMA error tracker, and anomaly detector (`n = 30` seeds).
> 1. **Effect of forecasting:** giving Corrected PSO the Kalman envelope alone cuts its forward overload by **52.8%**, from **21.24 ± 15.49 MW** to **10.02 ± 7.57 MW** ($p = 1.863 \times 10^{-9}$), statistically matching the default `Full` Immune-KS executor (**10.35 ± 3.11 MW**, $p = 0.0961$), confirming that short-horizon forecasting—rather than optimizer choice alone—drives the inter-step gain over reactive baselines.
> 2. **Forecast+uniform PSO vs. Full Immune-KS (honest trade-off):** adding a uniform 5% margin to forecast PSO reaches lower forward overload than the default `Full` method (**5.30 ± 4.47 MW** vs **10.35 ± 3.11 MW**, $p = 3.148 \times 10^{-7}$), at **22.4x higher mean step time** (**2,908.6 ms** vs **130.1 ms**; **18.6x median**: **1,836.9 ms** vs **99.0 ms**) and higher generator switching (**320.4 MW** across **14.00/14** redispatch steps vs **257.8 MW** across **9.40/14** steps). Two factors explain this difference: `PSO + envelope + uniform margin` re-solves every interval without `HOLD`, and applies a uniform 5% margin to all lines. When `HOLD` is similarly disabled in Immune-KS (`Without hold only`, Table IX), Immune-KS achieves lower forward overload than `PSO + envelope + uniform margin` (**4.13 ± 2.55 MW** vs **5.30 ± 4.47 MW**) with less generator travel (**260.8 MW** vs **320.4 MW**) at **~17x lower step latency** (**109.0 ms** median / **169.8 ms** mean vs **1,836.9 ms** / **2,908.6 ms**). Meanwhile, with `HOLD` enabled, targeted stress-weighted margins protect binding corridors with **58.9% lower overload std** than envelope-only PSO (**3.11 MW** vs **7.57 MW**) and **\$7.53/hr lower cost** than uniform 5% tightening in Immune-KS (**\$849.67/hr** vs **\$857.20/hr**).

### Table XI — Forecast-Equipped PSO Baseline (`n = 30` seeds; `n = 10` continuity included)

| Method | Fwd. overload (MW) `n=30` | Steps hit `n=30` | Total \|ΔPg\| (MW) | Redisp. steps (/14) | Mean cost ($/hr) | Mean / Med step (ms) | *p* vs Full | `n=10` Fwd. overload |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Corrected PSO, reactive | 21.24 ± 15.49 | 8.27 | 200.1 | 14.00 | 831.69 | 1,812.5 / 1,809.8 | 3.725e-09 | 25.08 ± 19.53 |
| Corrected PSO + forecast envelope | 10.02 ± 7.57 | 4.50 | 296.7 | 14.00 | 839.32 | 3,697.4 / 1,825.2 | 0.0961 | 12.04 ± 8.57 |
| Corrected PSO + envelope + uniform margin | 5.30 ± 4.47 | 1.80 | 320.4 | 14.00 | 847.46 | 2,908.6 / 1,836.9 | 3.148e-07 | 6.65 ± 6.10 |
| Immune-KS (reactive) | 22.06 ± 16.35 | 8.23 | 185.4 | 14.00 | 833.07 | 43.9 / 31.1 | 1.863e-09 | 26.04 ± 20.75 |
| Proposed, forecast-driven (`Full`, with `HOLD`) | 10.35 ± 3.11 | 2.10 | 257.8 | 9.40 | 849.67 | 130.1 / 99.0 | — | 10.56 ± 2.56 |
| Proposed, forecast-driven (`Without hold only`) | 4.13 ± 2.55 | 1.77 | 260.8 | 14.00 | 848.36 | 169.8 / 109.0 | 2.563e-06 | 4.09 ± 2.61 |

*(Source: `results/forecast_pso.md` and `results/ablation_dynamic.md`.)*

---

## 4. Sec. VII-H — Larger Systems: IEEE 118- and 300-Bus (Ready-to-Paste Text & Table XII)

**Paragraph to paste in Sec. VII-H:**
> Both systems were exported from `pandapower.networks` (`trafo_model='pi'`). At base dispatch, our AC-NR solver matches `pandapower.runpp` within **4.11 × 10⁻¹² MW** (`max |ΔPf|`, Q-limits ON) on IEEE 118-bus and **4.88 × 10⁻⁸ MW** (`max |ΔPf|`) on IEEE 300-bus (well below 0.1 MW). **300-bus reactive-limit relaxation:** IEEE 300-bus runs with generator Q-limits disabled (`enforce_q_limits=False`, matching `pandapower.runpp`, which diverges under enforced Q-limits due to base-case reactive violations), and the AC-OPF baseline widens `Qmin=-1e6, Qmax=1e6` Mvar in the same test case for a strictly like-for-like comparison. Voltage limits retain `[0.94, 1.06]` pu on 118-bus (`[0.9430, 1.0500]` pu base) and are widened equally from `[0.94, 1.06]` to `[0.87, 1.09]` pu on 300-bus (`[0.8890, 1.0735]` pu base). Uniform MW branch limits set peak base loading to $X = 110\%$ (**409.09 MW** on 118-bus, **1,174.55 MW** on 300-bus) and $X = 125\%$ (**360.00 MW** on 118-bus, **1,033.60 MW** on 300-bus), creating **2 congested branches** at base dispatch in every configuration.
> On IEEE 118-bus (53 controllable generators, Q-limits ON), Immune-KS achieves **10/10 feasibility** at **\$130,175.94/hr** ($X=110\%$, **8.0 AC flows**, **0.169 s** median) and **\$130,222.73/hr** ($X=125\%$, **8.0 AC flows**, **0.178 s** median)—within **+0.027% (+\$34.73/hr)** and **+0.030% (+\$39.34/hr)** of `AC-OPF (fixed V)` (**\$130,141.21/hr** in **1.215 s** and **\$130,183.39/hr** in **0.720 s**) while solving **4.0–7.2x faster**—whereas Corrected PSO incurs **\$135,386.74/hr** (`12.06 s` median) and **\$134,587.23/hr** (`11.98 s` median). On IEEE 300-bus (**Q-limits OFF**, 68 controllable generators), Immune-KS attains **10/10 feasibility** with zero load shedding in **9.0 AC flows** at **0.681 s median** (**\$722,019.85/hr**, $X=110\%$) and **0.516 s median** (**\$722,128.78/hr**, $X=125\%$)—within **+0.172%** and **+0.127%** of relaxed `AC-OPF (fixed V)` (**\$720,776.86/hr** in **0.855 s** and **\$721,214.84/hr** in **0.611 s**)—while unguided Corrected PSO achieves **0/10 feasibility** (`inf` cost) across both severities in **304.32 s / 218.63 s median** (single-core worker time; ~420–450x slower).

### Table XII — Larger Systems (`n = 10` seeds for Immune-KS & PSO; IEEE 300-bus runs with generator Q-limits OFF)

> **Important disclosure:** All IEEE 300-bus rows below (Immune-KS, Corrected PSO, and AC-OPF) run with generator reactive-power limits **disabled** (`enforce_q_limits=False` for NR/Immune-KS/PSO; widened `Qmin=-1e6, Qmax=1e6` Mvar for `AC-OPF (fixed V)`).

| System | Q-Limits | Severity $X$ | Limit (MW) | Method | Feasible | Cost ($/hr, mean ± std) | AC flows | Mean / Median Time (s) |
|---|---|---:|---:|---|---|---:|---:|---:|
| IEEE 118-bus | ON | 110% | 409.09 | Proposed method (Immune-KS) | 10/10 | 130,175.94 ± 0.00 | 8.0 | 0.165 / 0.169 |
| IEEE 118-bus | ON | 110% | 409.09 | Corrected PSO | 10/10 | 135,386.74 ± 1,270.01 | 1301 | 11.93 / 12.06 |
| IEEE 118-bus | ON | 110% | 409.09 | AC-OPF (fixed V) | True | 130,141.21 ± 0.00 | — | 1.215 / 1.215 |
| IEEE 118-bus | ON | 125% | 360.00 | Proposed method (Immune-KS) | 10/10 | 130,222.73 ± 0.00 | 8.0 | 0.198 / 0.178 |
| IEEE 118-bus | ON | 125% | 360.00 | Corrected PSO | 10/10 | 134,587.23 ± 1,540.17 | 1301 | 11.87 / 11.98 |
| IEEE 118-bus | ON | 125% | 360.00 | AC-OPF (fixed V) | True | 130,183.39 ± 0.00 | — | 0.720 / 0.720 |
| IEEE 300-bus (Q-limits OFF) | OFF | 110% | 1,174.55 | Proposed method (Immune-KS) | 10/10 | 722,019.85 ± 0.00 | 9.0 | 0.681 / 0.681 |
| IEEE 300-bus (Q-limits OFF) | OFF | 110% | 1,174.55 | Corrected PSO | 0/10 | inf | 1301 | 273.95 / 304.32 |
| IEEE 300-bus (Q-limits OFF) | OFF (widened) | 110% | 1,174.55 | AC-OPF (fixed V) | True | 720,776.86 ± 0.00 | — | 0.855 / 0.855 |
| IEEE 300-bus (Q-limits OFF) | OFF | 125% | 1,033.60 | Proposed method (Immune-KS) | 10/10 | 722,128.78 ± 0.00 | 9.0 | 0.523 / 0.516 |
| IEEE 300-bus (Q-limits OFF) | OFF | 125% | 1,033.60 | Corrected PSO | 0/10 | inf | 1301 | 206.17 / 218.63 |
| IEEE 300-bus (Q-limits OFF) | OFF (widened) | 125% | 1,033.60 | AC-OPF (fixed V) | True | 721,214.84 ± 0.00 | — | 0.611 / 0.611 |

*(Source: `results/large_cases.md` / `results/large_cases.csv`.)*

---

## 5. Abstract, Sec. VIII-B, and Conclusion Ready-to-Paste Sentences

- **Abstract addition:**
  > Across 30 randomized dynamic scenarios, forecasting drives the overload reduction (21.24 → 10.02 MW for forecast-equipped PSO, $p = 1.86 \times 10^{-9}$), while the proposed controller without `HOLD` betters forecast+uniform PSO (4.13 vs 5.30 MW) at 16.9x lower median step latency (109.0 ms vs 1,836.9 ms), and `HOLD` eliminates 32.9% of redispatch intervals (9.40 vs 14.00 / 14). On IEEE 118- and 300-bus grids (300-bus with generator Q-limits disabled equally across all solvers) under mild (110%) and severe (125%) base congestion, the method achieves 10/10 fresh-power-flow feasibility in 8–9 AC flows (0.169–0.681 s median)—within 0.027–0.172% of exact `AC-OPF (fixed V)`—whereas Corrected PSO incurs +3.4–4.0% higher cost on 118-bus and fails (0/10 feasible) in >218 s on 300-bus.
- **Sec. VIII-B revision note:**
  > The 30-seed forecast-PSO factorization shows that roughly 53% of the dynamic reduction comes directly from the shared Kalman envelope (`21.24 -> 10.02 MW`), targeted margins cut equal-headroom overload by 24.1% (`10.35 vs 13.64 MW`) while avoiding the +\$7.53/hr uniform penalty, and the `HOLD` rule reduces switching frequency by 32.9% (`9.40` vs `14.00` steps) while trading 6.22 MW of cumulative inter-step exposure (`10.35 vs 4.13 MW`) relative to per-step re-solving (`Without hold only`). When `HOLD` is disabled in both, Immune-KS reaches lower forward overload (`4.13 vs 5.30 MW`) with less generator movement (`260.8 vs 320.4 MW`) and 16.9x lower median step latency than forecast+uniform PSO (`109.0 vs 1,836.9 ms`).
- **Conclusion sentence addition:**
  > Component ablations confirm that forecasting, anomaly adaptation, fallback search (on 1.05x 57-bus and non-smooth cases), QP refinement, and load shedding (on crisis S6) are essential, whereas unpersisted vault recall offers zero gain on cold/per-step runs; static 118- and 300-bus tests (300-bus with Q-limits disabled) confirm 10/10 fresh-audited feasibility within 0.027–0.172% of `AC-OPF (fixed V)` (`0.169–0.681 s`) where PSO stalls (`0/10` feasible on 300-bus).

---

## 6. Sec. IX Limitations Verdict

- **System scale:** **Narrow (do NOT delete).** Update to state: *Static benchmarks cover IEEE 30-, 57-, 118-, and 300-bus grids (with IEEE 300-bus evaluated under `enforce_q_limits=False` across Immune-KS, PSO, and relaxed AC-OPF), whereas tissue-damage healing (except static 57-bus margins in Sec. VII-F) and closed-loop dynamic studies remain tested on IEEE 30-bus.*
- **Dynamic baselines and ablation:** **Delete once Sec. VII-F & VII-G are pasted.** Both reactive/forecast-equipped PSO baselines and all one-component-off dynamic/static ablations are completed (`n = 30`), including switching-frequency and generator-travel measurements for `HOLD`.
- **Statistical power:** **Delete once `n = 30` numbers are pasted.** With $n = 30$ dynamic seeds, exact Wilcoxon *p*-values reach $1.86 \times 10^{-9}$ (no longer floored at $p = 0.00195$).
- **Timing note (Sec. VII-A):** Resolved via serial single-threaded warmed measurements (`45.76 / 46.52 ms` on 30-bus; `180.92 / 181.29 ms` on 57-bus) under the `_fresh_audit` solver.
