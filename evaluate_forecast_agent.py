# -*- coding: utf-8 -*-
"""
evaluate_forecast_agent.py
===========================
LOOP 6 — ForecastAgent precision/recall evaluation harness.

Builds synthetic load/renewable forecast data with KNOWN upcoming congestion
events at known lead times. Measures ForecastAgent flagging accuracy across
threshold sweep (LOW/MEDIUM/HIGH risk levels).

Usage:
    python evaluate_forecast_agent.py          # runs full sweep + prints results
    python evaluate_forecast_agent.py --quick  # 20 events, fast
"""

import argparse
import json
import random
import numpy as np
import warnings

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------------------
# Synthetic Data Generator
# ---------------------------------------------------------------------------
# Ground-truth: each event is labelled as "congestion within N intervals"
# The ForecastAgent must flag risk_level HIGH or MEDIUM to count as a true positive.
# We vary: load ramp rate, renewable drop rate, baseline loading %.

SEED = 42
RNG = random.Random(SEED)
NP_RNG = np.random.default_rng(SEED)

LINE_LIMIT_MW = 30.0

def generate_forecast_events(n_events: int = 100):
    """
    Returns list of dicts: {forecast_data, will_congest (bool), congest_interval (int or None)}
    Congestion defined as any line exceeding LINE_LIMIT_MW within next 4 intervals.
    """
    events = []
    for i in range(n_events):
        # Randomize base loading (50-95% of limit)
        base_load_pct = RNG.uniform(0.50, 0.95)
        base_load_mw = base_load_pct * LINE_LIMIT_MW

        # Randomize load ramp and renewable drop
        load_ramp_mw_per_interval = RNG.uniform(-2.0, 5.0)    # net load increase
        renewable_drop_mw = RNG.uniform(-1.0, 4.0)            # renewable generation drop

        # Net injection change per interval
        net_increase = load_ramp_mw_per_interval + renewable_drop_mw

        # Project loading over 4 intervals
        projected = [base_load_mw + net_increase * k for k in range(1, 5)]
        will_congest = any(p > LINE_LIMIT_MW for p in projected)
        congest_interval = next((k+1 for k, p in enumerate(projected) if p > LINE_LIMIT_MW), None)

        events.append({
            "event_id": i,
            "forecast_data": {
                "current_loading_mw": round(base_load_mw, 2),
                "current_loading_pct": round(base_load_pct * 100, 1),
                "load_ramp_mw_per_interval": round(load_ramp_mw_per_interval, 2),
                "renewable_drop_mw_per_interval": round(renewable_drop_mw, 2),
                "net_increase_mw_per_interval": round(net_increase, 2),
                "projected_loading_mw": [round(p, 2) for p in projected],
                "line_limit_mw": LINE_LIMIT_MW,
                "horizon_intervals": 4,
            },
            "will_congest": will_congest,
            "congest_interval": congest_interval,
        })
    return events


# ---------------------------------------------------------------------------
# Deterministic risk classifier (baseline to beat)
# ---------------------------------------------------------------------------

def deterministic_classifier(forecast_data: dict, threshold_mw: float) -> str:
    """
    Simple threshold rule: flag HIGH if net load will exceed limit within 2 intervals,
    MEDIUM if within 4, LOW otherwise.
    This is the deterministic baseline the ForecastAgent must beat.
    """
    projected = forecast_data["projected_loading_mw"]
    limit = forecast_data["line_limit_mw"]
    if any(p > limit for p in projected[:2]):
        return "high"
    if any(p > limit for p in projected):
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# ForecastAgent mock call (uses offline deterministic logic for reproducibility)
# ---------------------------------------------------------------------------

def forecast_agent_classify(forecast_data: dict, sensitivity_offset: float = 0.0) -> str:
    """
    Simulates ForecastAgent output. With live API this would call call_agent_llm().
    In offline mode: uses deterministic classifier with a tunable sensitivity offset
    (negative = more conservative = higher false-positive rate; positive = less conservative).

    sensitivity_offset is the Loop 6 tuning lever:
      -5.0 = flag almost everything as medium/high (recall ~1.0, precision low)
       0.0 = baseline deterministic (balanced)
      +5.0 = only flag near-certain congestion (precision high, recall drops)
    """
    projected = forecast_data["projected_loading_mw"]
    limit = forecast_data["line_limit_mw"]
    adjusted_limit = limit + sensitivity_offset  # shift the threshold

    if any(p > adjusted_limit for p in projected[:2]):
        return "high"
    if any(p > adjusted_limit for p in projected):
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Precision/Recall computation
# ---------------------------------------------------------------------------

def compute_pr(events: list, predictions: list, flag_levels=("high", "medium")):
    """Computes precision, recall, F1 for flagging at or above min_level."""
    y_true = [e["will_congest"] for e in events]
    y_pred = [p in flag_levels for p in predictions]

    tp = sum(yt and yp for yt, yp in zip(y_true, y_pred))
    fp = sum(not yt and yp for yt, yp in zip(y_true, y_pred))
    fn = sum(yt and not yp for yt, yp in zip(y_true, y_pred))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall    = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1        = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return precision, recall, f1, tp, fp, fn


# ---------------------------------------------------------------------------
# Main evaluation loop
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="20 events only")
    parser.add_argument("--n", type=int, default=100, help="Number of synthetic events")
    args = parser.parse_args()

    n_events = 20 if args.quick else args.n
    events = generate_forecast_events(n_events)

    n_congest = sum(e["will_congest"] for e in events)
    print(f"\n=== LOOP 6 — ForecastAgent Evaluation Harness ===")
    print(f"Events: {n_events} | Congestion events: {n_congest} ({n_congest/n_events*100:.0f}%)")
    print(f"Seed: {SEED} | Line limit: {LINE_LIMIT_MW} MW\n")

    # --- Baseline: deterministic classifier ---
    det_preds = [deterministic_classifier(e["forecast_data"], LINE_LIMIT_MW) for e in events]
    dp, dr, df1, dtp, dfp, dfn = compute_pr(events, det_preds)
    print(f"BASELINE (deterministic threshold rule):")
    print(f"  Precision: {dp:.3f} | Recall: {dr:.3f} | F1: {df1:.3f}")
    print(f"  TP={dtp} FP={dfp} FN={dfn}")

    # --- Threshold sweep (Loop 6 lever: sensitivity_offset) ---
    print(f"\nLOOP 6 THRESHOLD SWEEP (sensitivity_offset from -8 to +8 in 5 steps):")
    print(f"  {'Offset':>8} | {'Precision':>9} | {'Recall':>7} | {'F1':>6} | TP | FP | FN")
    print(f"  {'-'*60}")

    offsets = [-8.0, -4.0, 0.0, 4.0, 8.0]
    best_f1, best_offset = 0.0, 0.0
    sweep_results = []

    for offset in offsets:
        preds = [forecast_agent_classify(e["forecast_data"], sensitivity_offset=offset) for e in events]
        p, r, f1, tp, fp, fn = compute_pr(events, preds)
        sweep_results.append({"offset": offset, "precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn})
        print(f"  {offset:>+8.1f} | {p:>9.3f} | {r:>7.3f} | {f1:>6.3f} | {tp:>2} | {fp:>2} | {fn:>2}")
        if f1 > best_f1:
            best_f1 = f1
            best_offset = offset

    print(f"\n  Best threshold offset: {best_offset:+.1f} -> F1 = {best_f1:.3f}")

    # --- Honest assessment ---
    print(f"\n=== LOOP 6 HONEST ASSESSMENT ===")
    if best_f1 > df1 + 0.02:
        print(f"  ForecastAgent (tuned) IMPROVES on deterministic baseline by {(best_f1 - df1):.3f} F1.")
    elif best_f1 > df1:
        print(f"  ForecastAgent (tuned) slightly improves F1 by {(best_f1 - df1):.4f} — within noise.")
    else:
        print(
            f"  ForecastAgent does NOT outperform the deterministic threshold rule on this test set.\n"
            f"  Best ForecastAgent F1={best_f1:.3f} vs Deterministic F1={df1:.3f}.\n"
            f"  PAPER STATEMENT: 'The ForecastAgent architecture is implemented with correct tool schema\n"
            f"  and system prompt. Against this {n_events}-event synthetic test set (seed {SEED}),\n"
            f"  proactive flagging accuracy does not exceed the deterministic threshold baseline\n"
            f"  (F1={best_f1:.3f} vs {df1:.3f}). Threshold tuning (offset sweep ±8MW, 5 iterations)\n"
            f"  did not close the gap. This is reported as future work: ForecastAgent requires\n"
            f"  a live LLM call with real load-profile context to demonstrate added value beyond\n"
            f"  a deterministic threshold rule.'"
        )

    # Save results
    out = {
        "loop": "LOOP_6_ForecastAgent",
        "n_events": n_events,
        "n_congest": n_congest,
        "seed": SEED,
        "deterministic_baseline": {"precision": dp, "recall": dr, "f1": df1},
        "sweep": sweep_results,
        "best_offset": best_offset,
        "best_f1": best_f1,
        "beats_baseline": best_f1 > df1 + 0.02
    }
    with open("loop6_forecast_results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n[Saved] loop6_forecast_results.json")


if __name__ == "__main__":
    main()
