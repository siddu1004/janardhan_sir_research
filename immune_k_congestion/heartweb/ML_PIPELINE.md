# HeartWeb — ML pipeline design (A–G)

Companion to `SPEC.md` (concept, feasibility verdicts) and `PROTOCOL_WEB_COSTIM.md` (Web Run 1/2). Items marked **[SCHEMA]** depend on the congestion database's schema and are settled once it is known.

---

## 0. Honest corrections to the concept before anything is built

| Concept piece | Problem | What we do |
|---|---|---|
| Harmonics of f0 = 50 Hz | Exist only in waveform / point-on-wave data. SCADA, PMU phasors and power-flow snapshots are already at 50 Hz fundamental; they contain no 50 Hz harmonics. | **[SCHEMA]** If waveforms exist: keep 50 Hz harmonics as a power-quality channel. Otherwise the sinusoids are the **load rhythm** (1/day, 2/day, 3/day, 4/day, 1/week). This is what `heart.py` already does, and it reached 83% of episodes warned 1 h ahead on held-out seeds. |
| Critical slowing down (AR(1), variance, low-frequency power) as the main warning | CSD is the signature of a system approaching a **bifurcation** (voltage collapse, oscillatory instability). A line crossing its thermal rating is a forced drift past a fixed limit, not a bifurcation, so there is no slowing down before it. | CSD becomes the **voltage-stress channel** (with σ_min of the power-flow Jacobian, after Podolsky & Turitsyn) and a **baseline** (Cotilla-Sanchez). Thermal congestion is warned by **forecasting** loading. |
| Kuramoto synchrony r(t) of generator angles | Needs dynamic angle trajectories (PMU, ≥ 10 samples/s). In quasi-static snapshots the angles are set by dispatch, so r(t) is just a function of angle spread. | **[SCHEMA]** If PMU: keep r(t) as an oscillation-stress feature. Otherwise use **angle spread** across the congested corridor. |
| MAS-PSO as the dispatch engine | Paper 1: corrected PSO reaches the same optimum as Immune-KS but is 62–74× slower on 30/57-bus and fails on 300-bus. | Agents stay multi-agent. Each agent's solver is Immune-KS's sensitivity LP/QP, with the **PSO swarm kept as its fallback stage** (as in Immune-KS stage 6). PSO also stays a **baseline**. RL decides only *when* and *how hard* to act. |
| "Every label is congested" | With only positives there is no detection problem to learn, only a lead-time problem, and only if each record contains its pre-event history. | Time-to-event (survival) formulation + PU learning + simulated negatives (Section A). |

---

## A. Learning types: what is learned how

| Module | Learned by | Why |
|---|---|---|
| Phasor / graph-Fourier encoder | **Fixed + self-supervised.** Laplacian eigenvectors are fixed by the network. Rhythm coefficients are fitted online by ridge/RLS on the series itself (no labels). | The basis is physics; the rhythm must adapt to each grid and season. |
| Heart forecaster (loading at t+h) | **Self-supervised regression:** the target is the future measured loading, so every window is a training example and no congestion labels are needed. Ridge/RLS online; an optional PyTorch head for the residual. | Sidesteps the missing-negatives problem for thermal warnings. |
| Heart hazard / lead time | **Discrete-time survival model** (per-window hazard of onset within the next Δ), trained by gradient on time-to-event labels with right-censoring; **nnPU loss** for windows of unknown status (A.3). | The target is lead time, not yes/no; censoring handles windows whose future is not observed. |
| Voltage-stress channel (σ_min(J), AR(1), variance) | **Rule** (computed), with thresholds **calibrated** on calibration seeds/days. | Physics indicators; nothing to learn beyond the threshold. |
| Web memory (HRR binding, recall) | **Online, rule-based Hebbian write** (bind and add). No gradient. | Holographic memory is a write-once store; its value is one-shot recall. |
| Persistence-weighted write η | **Rule** with parameters (η0, T0) tuned on dev seeds; the co-stimulation gate (signal 2) as in Web Run 1. | Run 1: AUROC 0.919 vs 0.706 on held-out seeds. |
| Harmonic gains g_h | **Gradient** (small): g_h scale each harmonic's contribution to recall similarity; trained to maximise recall margin on dev events. | A few parameters; learnable without overfitting. |
| Thread strength s_j, reweave, anchors | **Rule** (Beta-Bernoulli counts). | Transparent, auditable false-alarm control. |
| Forgetting + reconsolidation | **Rule** (power law, exponent α). | — |
| Agent dispatch policy | **Reinforcement learning, only here.** State = HeartWeb outputs; action = {wait, stage pre-dispatch, apply pre-dispatch} × intensity; the cure itself is solved by Immune-KS / fallback PSO. | RL learns the timing/intensity trade-off, which has delayed, uncertain payoff. It never invents a dispatch, so every action passes the AC check. |

### A.1 Time-to-event relabelling **[SCHEMA: needs pre-event history in each record]**

For a record with onset time t_on (first step of loading > 100% lasting ≥ D_min), each window ending at t gets
- time-to-event T = t_on − t (minutes);
- class: `normal` T > 30, `precursor` 5 < T ≤ 30, `imminent` 0 < T ≤ 5, `event` T ≤ 0 (cut-offs are parameters; 30/5 are your proposal);
- for the survival model: event indicator δ = 1 if onset is observed within the record, else **right-censored** at the record end.

If the database holds only congested snapshots (no history), it cannot teach lead time at all. It can then only teach **what congestion looks like** (signatures for the Web) and **where** (location). Lead time must then come from simulation and from any normal-operation history.

### A.2 Simulated negatives and controls

- Grids: IEEE 14 (sanity), 30 (development), 118 (main test, held out as a whole grid for transfer). pandapower/PyPower via our NR solver (matches `pandapower.runpp` to 10⁻¹² MW).
- Load: per-area daily + weekly rhythm (`body.py`), AR(1) weather, OU bus noise; **[SCHEMA]** replaced or calibrated by real load curves if available.
- Renewables: wind/PV with ramps and clouds; N-1 line outages and generator trips; heatwaves; demand spikes.
- **Wind controls (must not alarm):** 1-step spikes, switching transients, measurement noise bursts, stuck/biased sensor, single-sample dropouts.
- Each run produces labelled positives *and* the real negatives the database lacks, with exact onset times.

### A.3 PU or one-class?

- **PU learning (chosen for real data).** "Far" windows in congestion records are **unlabelled, not negative**: a precursor may start earlier than 30 min. Treating them as negatives biases the model toward late warnings. nnPU (Kiryo et al., 2017) trains with labelled positives (imminent/event windows) and unlabelled windows, given a class prior π. π is estimated from simulation (fraction of windows within H of an onset) and checked with a sensitivity sweep (π × {0.5, 1, 2}).
- **One-class only for "wind" rejection.** A model of normal fluctuation (rhythm residual distribution) flags departures. It cannot separate harmful from harmless departures, so it is a feature, not the detector.
- With simulation, negatives are labelled, so training on simulated data is ordinary supervised. PU is needed for the **real** database and for mixing real positives with simulated negatives without trusting that far windows are clean.

### A.4 Leakage control

- Split **by event** (all windows of one event in one fold) **and by day** (whole days), never randomly by window.
- **Purge + embargo:** drop windows within H before and after any split boundary, so no overlapping horizon crosses folds.
- Simulation: split **by seed** (and test on a held-out **grid**: train 30-bus, test 118-bus).
- Everything fitted from data (rhythm, scalers, π, thresholds) is fitted on training folds only and applied causally (step t sees ≤ t). Calibration seeds/days are separate from test.
- Features may not use the label stream: the Web leak (true event duration fed into the query) is the exact failure to guard against; `test_no_label_leak` will perturb future labels and assert identical outputs.

---

## B. Parameters

Initial values come from physics or dev seeds. **Online** means the value adapts during deployment. Sensitivity: one-at-a-time sweep ×{0.5, 0.75, 1.5, 2} on **dev seeds only**, then a Morris screen of all parameters; report the change in event-F1 and false alarms/day.

| Parameter | Meaning | Initial | Online adaptation | Expected sensitivity |
|---|---|---|---|---|
| W | window length | 4 steps (1 h at 15 min) **[SCHEMA]** | fixed | medium |
| Δt | step | data rate **[SCHEMA]** | fixed | — |
| K | graph modes kept | smallest K covering 95% of bus-load deviation energy on train data (≈ 6–10 on 30-bus) | refit monthly | low above 95% energy |
| N_h | rhythm harmonics | 4 daily + 1 weekly | fixed | low (Run 2 heart) |
| H | warning horizon | 2 h | fixed | defines the task |
| τ_min | minimum useful lead time | 15 min (time to stage a dispatch) | fixed | defines TP |
| k_hop | location tolerance | 2 hops | fixed | defines location accuracy |
| S* | alarm threshold on risk S(t) | set on calibration data at ≤ 1 false alarm/day | re-calibrated weekly on recent data | **high** |
| w1..w4 | risk weights: forecast exceedance, hazard, voltage stress, Web recall | learned by logistic regression on dev (w ≥ 0) | slow SGD with L2 toward the dev values | medium |
| k_σ | forecast band (σ multiplier) | 0 (Heart Run 2 choice) | fixed per site | high (Run 1 vs Run 2) |
| π | PU class prior | from simulation | re-estimated per season | medium; sweep ×{0.5, 1, 2} |
| η0 | base write strength | 1.0 | fixed | low |
| T0 | persistence time constant | 2 steps | fixed | **high** for wind vs butterfly |
| τ_c, β | co-stimulation threshold, weight | 0.5, 2.0 (Web protocol) | fixed | medium |
| α | forgetting exponent | 0.25 | fixed | low–medium |
| ρ | reconsolidation gain on recall | 0.2 | fixed | low |
| g_h | harmonic gains | 1.0 | SGD on recall margin, clipped [0, 3] | low |
| s_j | thread strength | Beta(1,1) prior → 0.5 | (catches+1)/(catches+FA+2) | — |
| s_min | prune thread below | 0.2 | fixed | medium |
| s* | anchor if strength above | 0.8 with ≥ 3 catches | fixed | low |
| F* | reweave trigger | false alarms in a sliding 7-day window > 2× calibrated rate | fixed | **high** (reweave churn) |
| γ_RL, λ_cost, λ_FD | RL discount, control-cost and false-dispatch weights | 0.95, from $/MWh, from operator survey | fixed per run | high; report Pareto front |

---

## C. Training and inference loop

### C.1 Module structure

```
heartweb/
  data/        schema.py (DB loader, unit checks)  relabel.py (time-to-event, censoring)  splits.py (event/day folds, purge+embargo)
  sim/         body.py (exists)  scenarios.py (renewables, N-1, wind controls)  grids.py (14/30/118)
  encode/      graph_basis.py (Laplacian modes)  phasor.py (rhythm harmonics x modes -> Z_t)
  heart/       forecast.py (heart.py, exists)  stress.py (sigma_min, AR1, variance)  hazard.py (torch: discrete-time survival + nnPU)  risk.py (S(t), tau, confidence)
  web/         hrr.py (bind/unbind)  memory.py (web.py, exists)  threads.py (strength, reweave, anchors)
  agents/      env.py (gym-style wrapper around body + Immune-KS)  policy.py (RL)  prevent.py (stage/apply dispatch)
  eval/        events.py (event-level matching)  metrics.py  baselines/ (threshold, cotilla, lstm, iforest, gsp, hrr)
  run/         train.py  evaluate.py  experiments.py (E1..E13)
```

### C.2 Inference (one step, causal)

```
for each new step t:
    x_t  <- measurements at t                       # data <= t only
    Z_t  <- phasor_encode(x_t, rhythm_model)          # modes x harmonics, complex
    L_hat[t+1..t+H] <- heart.forecast(history <= t)   # loading forecast with band
    h_t  <- hazard_net(Z_window, L_hat, stress_t)     # P(onset in (t, t+Δ]) for each Δ
    v_t  <- stress(sigma_min_t, AR1_t, var_t)         # voltage channel
    rec  <- web.query(packet_t)                        # type, location, similarity, real_prob (needs t+1 for signal 2)
    S_t  <- sigmoid(w1*exceed(L_hat) + w2*logit(h_t) + w3*v_t + w4*rec.real_prob*rec.sim)
    tau_t <- first h with forecast exceedance or hazard CDF > 0.5;  conf_t <- calibrated
    if S_t > S* and tau_t >= tau_min:
        alarm(location = rec.location or argmax line in L_hat)
        action <- policy(state = [S_t, tau_t, conf_t, location, cost_now])
        if action != wait: prevent.stage_or_apply(Immune-KS solve at forecast load t+tau_t)
    # learning (after the outcome is known)
    when an alarm's horizon expires:
        outcome <- event observed within H at location ± k_hop ?
        threads.update(outcome); web.write(packet, kind, duration, is_real, eta(T, coherence, intensity))
        if false_alarms_7d > F*: threads.reweave(keep = anchors)
    rhythm_model.update(x_t) daily; forgetting applied on each write; reconsolidate on each recall
```

### C.3 Training

```
1. Simulate: grids x seeds x scenarios -> series + exact onsets. Split by seed (train / calib / test) and grid (118 held out).
2. Fit encoder: Laplacian modes (fixed); rhythm by ridge on train days only.
3. Heart forecaster: online RLS on train series (self-supervised).
4. Hazard net (PyTorch, small MLP/1-D conv over W windows):
     loss = discrete-time survival NLL (sim, censoring)  +  lambda * nnPU(real DB windows, prior pi)
     early-stop on calib event-F1. Calibrate probabilities (isotonic) on calib.
5. Risk weights w1..w4: logistic regression on calib alarms vs event-level outcome; S* at <= 1 FA/day on calib.
6. Web: replay train events online (write); tune eta0, T0, tau_c on dev seeds; freeze.
7. RL policy: offline pre-training on logged sim trajectories (behaviour = rule policy), then on-policy PPO/DQN in env.py;
     reward = MW-steps of congestion avoided - lambda_cost * redispatch cost - lambda_FD * [dispatch with no event within H].
     Every action goes through Immune-KS + fresh AC check; infeasible actions are masked.
8. Freeze all; run test seeds and test grid once.
```

---

## D. Evaluation (event level)

**Event:** onset of loading > 100% lasting ≥ D_min (30 min), after ≥ 2 h without congestion on that line (episode definition already used by `heart.py`).

**Alarm:** the first step at which S(t) > S*; consecutive alarm steps within 30 min merge into one alarm, with its predicted location set L_a.

| Outcome | Definition |
|---|---|
| **TP** | An event e has at least one alarm a with t_on(e) − H ≤ t(a) ≤ t_on(e) − τ_min, and loc(e) within k_hop hops of L_a. Each event is matched to at most one alarm (earliest). |
| **TP-late** (reported separately, not counted as TP) | Alarm within (t_on − τ_min, t_on]: detected but too late to act. |
| **FP** | An alarm with no event within (t(a), t(a) + H] within k_hop of L_a. |
| **FN** | An event with no TP alarm. |
| **TN** | Count of **quiet windows**: non-overlapping H-length windows with no event and no alarm. Reported for completeness; **false alarms per day** is the headline negative metric because TN depends on window length. |

Metrics: precision = TP/(TP+FP); recall = TP/(TP+FN); F1; false alarms/day; lead time t_on − t(a) over TPs (mean, median, and **with misses counted as 0** to avoid the survivorship bias found in `heart_modes`); location accuracy at k = 0, 1, 2 hops; congestion avoided = MW·steps above limit, with vs without agent action, at equal or lower cost; redispatch cost; compute time per step (median, p99, single thread).

Statistics: paired Wilcoxon over seeds/days (n ≥ 20 so that p < 0.05 is reachable; with n = 5 the floor is 0.0625); Holm correction within each table; 95% bootstrap CIs over events.

---

## E. Baselines and ablations

| Baseline | What it is |
|---|---|
| Threshold alarm | alarm when present loading > θ (θ at the same FA/day) |
| Persistence / seasonal naive | loading now / same time yesterday, as forecasts |
| Kalman (Paper 1) | existing 2-state per-bus Kalman |
| Cotilla-Sanchez | rolling AR(1) + variance of line flows / voltages, threshold on Kendall τ trend |
| LSTM forecaster | sequence → loading at t+1..H; same alarm rule |
| Isolation forest | on window features; anomaly score → alarm |
| GSP local smoothness | graph-signal smoothness of bus deviations (IEEE 118 GSP paper style) |
| Plain HRR | Web without persistence weighting, co-stimulation, threads or reweave |
| MAS-PSO pre-dispatch | the same alarms, PSO instead of Immune-KS for the action |

All baselines get the same threshold-calibration procedure (same FA/day on calibration data).

**Ablations (one off at a time):** rhythm harmonics; drift term; graph modes (bus-level instead); hazard net; voltage channel; Web recall in S(t); persistence weighting; co-stimulation; thread strengths; reweave; anchors; forgetting; reconsolidation; RL (replace with fixed rule "act if S > S* and τ ≥ τ_min").

---

## F. Experiments that prove each claim

| # | Claim | Run | Plot |
|---|---|---|---|
| E1 | Relabelling is leak-free | perturb future labels; outputs identical; random-window split vs event split gap | bar: F1 random vs event split |
| E2 | Heart warns earlier than baselines at equal false alarms | 20 test seeds, 30-bus; then 118-bus held-out grid | recall vs FA/day curves; lead-time CDF (misses = 0) |
| E3 | Rhythm harmonics × graph modes matter | ablations of E2 | forest plot of Δrecall with CIs |
| E4 | Voltage channel adds warnings that thermal forecasting misses | scenarios with voltage stress (high load + outage) | timeline: σ_min, AR(1), alarms |
| E5 | Wind vs butterfly separation | wind controls vs real events, matched FA | ROC; write-weight histogram by class; trace-energy share |
| E6 | Reweave reduces false alarms over time | 90-day runs with a regime shift on day 45 (new load pattern) | FA/day vs day, with/without reweave; anchors kept vs dropped |
| E7 | Memory recall recognises repeat events and locations | leave-one-seed-out, on Heart alarms (no oracle segmentation) | confusion matrix by type; location accuracy vs k |
| E8 | Forgetting avoids stale recall | season shift | recall precision vs memory age |
| E9 | PU beats naive "far = negative" on real data **[SCHEMA]** | real records, event-split | recall at fixed FA; lead-time distribution |
| E10 | Prevention: less congestion at similar cost | Immune-KS pre-dispatch vs reactive vs PSO pre-dispatch | MW·steps vs cost (Pareto); per-seed paired bars |
| E11 | RL adds value over a fixed rule | same env, policy vs rule | reward, false dispatches/day, cost |
| E12 | Real time | single-thread timing per step, 30 and 118 bus | box plot, p99 |
| E13 | Robustness | sensor noise ×{1, 2, 4}, missing data 5–20%, wrong π | F1 vs perturbation |

Parameter sensitivity (Section B) is reported as a separate figure set on dev seeds only.

---

## G. Weaknesses, failure modes, fixes

1. **Positive-only database.** Without pre-event history it cannot teach lead time. *Fix:* time-to-event + censoring if history exists; otherwise use it for signatures/location only, and get lead time from simulation plus any normal-operation history.
2. **Synthetic-to-real gap.** All current numbers are on synthetic load. *Fix:* calibrate `body.py` to real load curves (public datasets) and report a sim-trained, real-tested result as the headline.
3. **CSD does not apply to thermal congestion.** Claiming it would be wrong. *Fix:* restrict CSD to the voltage channel; say so in the paper.
4. **50 Hz harmonics / Kuramoto need waveforms/PMU.** *Fix:* depends on the schema; otherwise load-rhythm harmonics and angle spread.
5. **Many parameters, few events.** Risk of overfitting thresholds. *Fix:* freeze on dev, calibrate on separate seeds, test once; report Run 1 (pre-declared) and any Run 2.
6. **Reweave instability.** Frequent reweaves can erase useful threads. *Fix:* anchors, a minimum gap between reweaves, and E6 with a regime shift.
7. **Oracle segmentation in the Web.** Current Web results classify known events. *Fix:* run the Web on every alarm from the Heart (end-to-end), as E7.
8. **RL reward hacking / unsafe actions.** *Fix:* action masking via Immune-KS + fresh AC check; RL chooses timing/intensity only; compare to a fixed rule (E11).
9. **Novelty risk.** CSD, GSP detection and HRR exist separately. *Fix:* the novelty claim must be backed by E3/E5/E6/E10 ablations showing each piece adds value; any piece that does not add value is dropped from the claim.
10. **Statistical power.** n = 5 cannot reach p < 0.05. *Fix:* n ≥ 20 seeds/days everywhere.

**What would make it stronger:** a real-load test; end-to-end prevention numbers on 118-bus; a clear negative result where it applies (e.g. CSD for thermal); one operator-facing output (alarm with location, lead time and a staged dispatch).

---

## Build order (incremental)

1. **Data pipeline + relabelling** — `data/schema.py`, `relabel.py`, `splits.py`, leak test (E1). *Blocked on the schema.*
2. **Heart** — wrap `heart.py`, add `stress.py`, `hazard.py`, `risk.py`; E2–E4.
3. **Web** — wrap `web.py` (co-stimulation), add threads/reweave; run end-to-end on Heart alarms; E5–E8.
4. **Agents** — `env.py`, rule policy, then RL; E10–E11.
