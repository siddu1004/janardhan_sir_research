# Antigen Packet — congestion-event record for the prevention paper (design spec, v0)

Status: design agreed in co-design session 2026-12-08; to be built for the **next paper (prevention)**.
Not part of the current manuscript.

## Idea (biology → grid)

A dendritic cell does not carry the whole pathogen to the lymph node. It cuts it into a small
fragment (peptide on MHC), adds a danger signal (co-stimulation) and context (cytokines), and
presents only that. The grid equivalent: when a **congestion event** happens, record only the
stressed corridor and its context — never a full grid snapshot.

**Scope: congestion events only.** A packet is written when the base dispatch violates a line
limit (the solver is invoked). Normal operation writes nothing.

## 1. Self record (stored once per case — "self antigens")

Static data, keyed by a hash of the case arrays. Never repeated per event.

| Field | Content |
|---|---|
| `case_hash`, `n_bus`, `n_gen`, `n_branch`, `base_mva` | identity |
| lines | from, to, R, X, B, tap, rating used (MW or MVA) |
| generators | bus, Pmin, Pmax, Qmin, Qmax, Vset, cost a/b/c |
| buses | Vmin, Vmax, type |

## 2. Event packet (one per congestion event)

| Part | Biology | Contents | Size (30-bus, typical) |
|---|---|---|---|
| **A. Peptide** (matching vector, fixed length) | peptide on MHC | infected + danger lines (≥ 85 %) with loading % at the worse end; for each infected line the top-3 relieving generators (dP_line/dPg); normalized bus demand profile | ~40–60 numbers |
| **B. Co-stimulation** (severity) | danger signal | max loading ratio; total MW over; system Vmin/Vmax and margin to limits; generators at a Q limit (PV→PQ) with which limit; slack headroom | ~15 numbers |
| **C. Cytokines** (context, key for prevention) | threat type | cause class {load growth, line outage, demand spike, generator trip, unknown}; last N loading samples of each infected line; approach rate (MW/step); estimated steps to overload; outages in service; timestamp / step index | ~15 numbers |
| **D. Detail** (variable, JSON) | — | stressed lines only: Pf, Pt, Qf, Qt; top-5 buses by demand change: Pd, Qd, ΔPd; buses within 0.03 pu of a V limit: Vm; generators: Pg, Qg, headroom up/down (P and Q) | variable |
| **E. Outcome** (memory B cell) | memory | cure dispatch (ctrl Pg), cost, method/audit status (`fresh_audit`), margin left on infected lines after cure, MW shed | ~15 numbers |

Target: peptide + co-stimulation + cytokines ≤ ~100 numbers per event (full snapshot ≈ 1,500).

## 3. Rules

- **Source:** every field comes from the power flow and `compute_ac_sensitivities` already
  computed during the solve. **No extra power flows per event.**
- Reactive "requirement vs load" curves (Q–V / P–V) need extra power flows: compute **offline** in
  the prevention study only, not per event. Per event store the Q state + dVm/dPg instead.
- Never store a full grid snapshot per step.
- Recording must not change any solver decision (observer only).

## 4. Storage

SQLite in the lymph-node vault (`lymph_node_server.py`): new tables `self_antigens` and
`congestion_events` (fixed fields as columns, part D and long lists as JSON). Existing tables
unchanged.

## 5. Open question (decide before building the trigger for prevention)

In the body, a presented antigen activates T cells only with co-stimulation ("danger");
otherwise tolerance. Should the prevention system also record **near-miss** events — a line
≥ 85 % **and** trending toward its limit — or only actual overloads? (v0: actual overloads only;
near-miss is a flagged extension.)
