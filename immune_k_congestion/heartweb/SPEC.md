# Paper 2 — HeartWeb: preventing congestion before it happens (design spec v0)

Branch `paper-2`. Source idea: the "HeartWeb Algorithm" doc (2026-12-08, co-design session).
Builds on Immune-KS (Paper 1) as the cure engine and on the antigen-packet record
(`../ANTIGEN_PACKET_SPEC.md`) as the event memory.

**One line:** the heart says *when* to worry, the spider web says *what and where*, and the
Immune-KS agents act *before* the line hits its limit.

See `ML_PIPELINE.md` for the learning design, parameters, evaluation and experiments (A–G).

---

## 1. Reality check: what our data actually contains

Our condition database is built from **AC power flow snapshots** (one operating point per time
step): bus P, Q, |V|, angle, line Pf/Pt/Qf/Qt, generator P/Q, congestion events. That decides which
parts of the doc work as written.

| Doc component | Verdict | Why / what changes |
|---|---|---|
| Harmonics of f₀ = 50 Hz | **Not feasible as written** | Power flow is fundamental-frequency phasors only. There are no 50 Hz waveforms or harmonics in our data. |
| → **Re-anchored: the grid's heartbeat = the daily load rhythm** | **Feasible, strong** | The sinusoids that really exist in congestion data are load cycles: f₀ = 1/day, harmonics 12 h, 8 h, 6 h…, plus weekly. Congestion is born on these rhythms. |
| Critical slowing down before **thermal** congestion | **Not feasible** | A line reaching its MW limit is not a bifurcation, so there is no slowing down before it. It needs a forecast, not a CSD signal. |
| Critical slowing down before **voltage collapse** | **Feasible (static proxy)** | Podolsky & Turitsyn tie the slowing down to the power-flow Jacobian's smallest singular value. We already compute that Jacobian at every step. |
| Kuramoto synchrony over generator angles | **Partly** | In power flow, angles are static (set by dispatch). Their spread is a real stress indicator (heavily loaded corridors), not dynamic synchrony. Keep as "angle spread". |
| Graph-Fourier basis (Laplacian modes) | **Feasible** | We have the network. Bus-load deviations decompose cleanly into grid modes. |
| Holographic memory (binding, recall) | **Feasible** | Memory items = antigen packets (congestion events), bound to context (hour, day, bus mode). |
| Persistence-weighted write (wind vs butterfly) | **Feasible** | Needs time series with labelled outcomes; the simulator gives those. |
| Harmonic gains + reweave + anchors | **Feasible** | Gains on rhythm harmonics × graph modes; reweave on false alarms; anchors = fundamental (1/day), weak buses (critical eigenvector), threads with confirmed catches. |
| Fractional (power-law) forgetting | **Feasible, trivial** | — |
| Agent pre-dispatch | **Feasible** | Immune-KS solves the *forecast* operating point at lead time τ and stages the dispatch. |

**Honest consequence:** the novelty claim moves from "harmonics of 50 Hz" to "a sinusoid-native
model of the grid's load rhythm across graph modes, with holographic event memory, and
prevention by pre-dispatch". The CSD channel covers voltage stress only.

---

## 2. Architecture (heart + web + agents)

```
condition DB time series  ──►  Phasor encoding  Z_t(k, h)
                                 k = graph mode (Laplacian eigenvector)
                                 h = rhythm harmonic (1/day, 2/day, … , 1/week)
                               │
          ┌────────────────────┴────────────────────┐
          ▼                                         ▼
   HEART (when)                              SPIDER WEB (what / where)
   - rhythm forecast of each line's          - holographic memory of past
     loading over horizon H, with              congestion events (antigen packets)
     uncertainty band                        - recall by resonance: event type,
   - arrhythmia score = deviation from         location, wind vs real
     the learned rhythm                       - persistence-weighted write,
   - voltage stress: σ_min(J)                   reweave on false alarms, anchors
   → risk S(t), lead time τ, confidence      → label, location, similarity
          └────────────────────┬────────────────────┘
                               ▼
                AGENTS (prevent): Immune-KS solves the forecast state at t+τ,
                stages the dispatch, applies it before the limit is reached
                               │
                               ▼
                LEARNING: outcomes write memory, tune gains, trigger reweave
```

## 3. Build order (one part at a time)

| Part | What | Done when |
|---|---|---|
| 0 | **Body:** time-series simulator on IEEE 30/118: per-bus daily + weekly load rhythm, noise, and events (ramps, spikes, outages, "wind" transients), power flow each step, outcome labels (congestion within H steps) | 30 days × 15-min data, labelled, reproducible by seed |
| 1 | **Heart:** rhythm model (learnable harmonics × graph modes) → line-loading forecast with band → lead time τ | Beats persistence and our Kalman tracker on lead time at equal false-alarm rate |
| 2 | **Web:** holographic memory of antigen packets; recall; persistence-weighted write | Recognises repeat event types; wind is written weakly |
| 3 | **Learning:** harmonic gains, thread strength, reweave, anchors, forgetting | Ablation shows each mechanism's effect |
| 4 | **Prevention loop:** pre-dispatch with Immune-KS | Less congestion (MW·steps) than reactive Immune-KS at similar cost |
| 5 | Baselines + paper numbers: threshold alarm, Kalman, LSTM, isolation forest, GSP detector | All with paired tests over seeds |

### Status

| Part | Result |
|---|---|
| 0 | Done on 30-bus (`body.py`, `results/body_s0.md`). 118-bus handed to Antigravity (`PROMPT_ANTIGRAVITY_BODY118.md`). |
| 1 | Done on 30-bus (`heart.py`, `run_heart.py`, `results/heart_part1.md`). Run 2 (fresh seeds 30-49): heart warns 83.0% of new congestion episodes 1 h ahead at <= 1 false-alarm hour/day, vs 43-50% for persistence, seasonal naive, Kalman and the heart without drift (better on 20/20 seeds, p = 8.8e-5). Run 1 (pre-declared k = 1 band) lost to seasonal naive (31.9% vs 44.8%, p = 0.014): the error band is dropped (k = 0), chosen on calibration seeds only. |

## 4. Rules

- Observer first: HeartWeb never changes an Immune-KS decision until Part 4.
- No number in a report that a script here did not produce.
- Synthetic load rhythms are disclosed as synthetic; a public real-load dataset is preferred if one
  fits (to decide in Part 0).
- Never expand or explain the "KS" in Immune-KS.
