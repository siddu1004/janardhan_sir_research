# -*- coding: utf-8 -*-
"""
test_validator.py
=================
Pytest suite for the validate_llm_decision guardrail layer (Phase 1C requirement).

Tests cover:
1. Empty scope → rejected
2. Invalid gen_id (out of range) → rejected
3. Scope missing highest-PTDF generator → rejected
4. Valid scope accepted (mocked PSO dry-run to avoid long runtime)
5. Tool layer: propose_generation_adjustment records raw bid (no clamp by tool itself)
6. Downstream validator/optimizer is the layer that enforces limits (not the tool)
"""

import json
import sys
import os
import numpy as np
import pytest
from unittest.mock import patch, MagicMock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

# ---------------------------------------------------------------------------
# Minimal fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def simple_ptdf_matrix():
    """PTDF matrix for a 5-generator system. Gen 4 has highest sensitivity on line 16."""
    return {
        "0": {"16": 0.1},
        "1": {"16": 0.2},
        "2": {"16": 0.15},
        "3": {"16": 0.05},
        "4": {"16": 1.0},  # Highest sensitivity — must be in scope
    }

@pytest.fixture
def simple_gen_states():
    """Generator states for 5-gen (30-bus-like) system within valid bounds."""
    return {
        "0": {"P": 30.0, "Pmin": 20.0, "Pmax": 80.0, "cost_coeffs": [0.0175, 1.75, 60.0]},
        "1": {"P": 25.0, "Pmin": 15.0, "Pmax": 50.0, "cost_coeffs": [0.015,  1.5,  70.0]},
        "2": {"P": 20.0, "Pmin": 10.0, "Pmax": 55.0, "cost_coeffs": [0.025,  3.0,  40.0]},
        "3": {"P": 10.0, "Pmin": 10.0, "Pmax": 30.0, "cost_coeffs": [0.03,   3.5,  30.0]},
        "4": {"P": 12.0, "Pmin": 12.0, "Pmax": 40.0, "cost_coeffs": [0.02,   3.0,  20.0]},
    }

@pytest.fixture
def pmin():
    return np.array([20.0, 15.0, 10.0, 10.0, 12.0])

@pytest.fixture
def pmax():
    return np.array([80.0, 50.0, 55.0, 30.0, 40.0])

@pytest.fixture
def p_base():
    return np.array([30.0, 25.0, 20.0, 10.0, 12.0])


# ---------------------------------------------------------------------------
# Tests for validate_llm_decision
# ---------------------------------------------------------------------------

class TestValidateLLMDecision:

    def test_empty_scope_rejected(self, simple_ptdf_matrix, simple_gen_states, pmin, pmax, p_base):
        """Rule 1: Empty scope must always be rejected."""
        import pandapower.networks as pn
        from validate_llm_decision import validate_llm_decision
        net = pn.case30()
        validated, fallback, reason = validate_llm_decision(
            proposed_scope=[],
            ptdf_matrix=simple_ptdf_matrix,
            gen_states=simple_gen_states,
            net_ref=net,
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=(
                np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
                np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
                np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
                0.02, 2.0, 50.0
            ),
            congested_line_ids=[16]
        )
        assert fallback is True, "Empty scope must trigger fallback"
        assert "empty" in reason.lower()

    def test_invalid_gen_id_rejected(self, simple_ptdf_matrix, simple_gen_states, pmin, pmax, p_base):
        """Rule 2: Scope containing an out-of-range gen_id must be rejected."""
        import pandapower.networks as pn
        from validate_llm_decision import validate_llm_decision
        net = pn.case30()
        validated, fallback, reason = validate_llm_decision(
            proposed_scope=[4, 99],  # 99 is invalid for 5-gen system
            ptdf_matrix=simple_ptdf_matrix,
            gen_states=simple_gen_states,
            net_ref=net,
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=(
                np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
                np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
                np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
                0.02, 2.0, 50.0
            ),
            congested_line_ids=[16]
        )
        assert fallback is True, "Invalid gen_id must trigger fallback"
        assert "invalid" in reason.lower() or "99" in reason

    def test_missing_highest_ptdf_gen_rejected(self, simple_ptdf_matrix, simple_gen_states, pmin, pmax, p_base):
        """Rule 3: Scope missing the highest-PTDF-sensitivity generator must be rejected."""
        import pandapower.networks as pn
        from validate_llm_decision import validate_llm_decision
        net = pn.case30()
        # Gen 4 has PTDF=1.0 (highest) but is excluded here
        validated, fallback, reason = validate_llm_decision(
            proposed_scope=[0, 1, 2],  # Gen 4 deliberately excluded
            ptdf_matrix=simple_ptdf_matrix,
            gen_states=simple_gen_states,
            net_ref=net,
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=(
                np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
                np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
                np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
                0.02, 2.0, 50.0
            ),
            congested_line_ids=[16]
        )
        assert fallback is True, "Scope missing highest-PTDF gen must trigger fallback"
        assert "4" in reason or "sensitivity" in reason.lower() or "highest" in reason.lower()

    @patch("validate_llm_decision.run_pso_validation", return_value=True)
    def test_valid_scope_accepted(self, mock_pso, simple_ptdf_matrix, simple_gen_states, pmin, pmax, p_base):
        """Rule 4: A valid scope (includes gen 4, valid IDs, non-empty) should be accepted."""
        import pandapower.networks as pn
        from validate_llm_decision import validate_llm_decision
        net = pn.case30()
        validated, fallback, reason = validate_llm_decision(
            proposed_scope=[4],  # Gen 4 is highest PTDF — valid 1D scope
            ptdf_matrix=simple_ptdf_matrix,
            gen_states=simple_gen_states,
            net_ref=net,
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=(
                np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
                np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
                np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
                0.02, 2.0, 50.0
            ),
            congested_line_ids=[16]
        )
        assert fallback is False, "Valid scope should NOT trigger fallback"
        assert validated == [4]
        assert "success" in reason.lower() or reason == "Success"
        mock_pso.assert_called_once()


# ---------------------------------------------------------------------------
# Tests for the Tool Layer (Phase 1C tool-layer boundary)
# ---------------------------------------------------------------------------

class TestToolLayer:
    """
    Critical boundary tests: the tool layer records raw proposals faithfully.
    Clamping/rejection is EXCLUSIVELY the downstream validator's job.
    'Which layer enforces limits' is exactly the ambiguity that causes silent bugs in MAS.
    """

    def setup_method(self):
        """Reset the global state store before each test."""
        from llm.client import _current_grid_state
        _current_grid_state["pending_bids"].clear()
        _current_grid_state["bid_justifications"].clear()
        _current_grid_state["gen_states"] = {
            "4": {"P": 12.0, "Pmin": 12.0, "Pmax": 40.0}
        }

    def test_tool_records_out_of_bounds_bid_without_clamping(self):
        """
        Tool: propose_generation_adjustment MUST record raw proposal as-is.
        Gen 4 has Pmax=40, current P=12. Pmax-P=28, so +100 MW is out-of-bounds.
        The TOOL must record +100, not silently clamp it.
        """
        from llm.client import propose_generation_adjustment, _current_grid_state
        result = propose_generation_adjustment(
            gen_id=4,
            proposed_delta_p_mw=100.0,  # Clearly exceeds Pmax-P=28
            justification="Deliberate out-of-bounds test bid"
        )
        parsed = json.loads(result)
        assert parsed["status"] == "Success", "Tool should accept raw proposal without error"
        recorded_bid = _current_grid_state["pending_bids"].get(4)
        assert recorded_bid == 100.0, (
            f"Tool must record raw bid 100.0 MW (not clamped). Got: {recorded_bid}"
        )

    def test_validator_clamps_out_of_bounds_bid(self, simple_gen_states, pmin, pmax, p_base):
        """
        Validator/optimizer is the layer that clamps or rejects over-limit bids.
        After gen 4 bids +100 MW (recorded faithfully by tool),
        the PSO optimizer clips it to Pmax=40 before execution.
        """
        from llm.client import _current_grid_state
        # Simulate a raw +100 MW bid recorded by the tool
        _current_grid_state["pending_bids"][4] = 100.0

        import pandapower.networks as pn
        from main_llm_orchestrated import run_pso_with_scope
        net = pn.case30()
        cost_args = (
            np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
            np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
            np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
            0.02, 2.0, 50.0
        )
        converged, iters, rt, cost_final, atc_final, net_final, _ = run_pso_with_scope(
            net_ref=net,
            active_idx=[4],
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=cost_args,
            pending_bids={4: 100.0}  # Out-of-bounds bid passed to optimizer
        )
        # PSO must clip the proposed position — final gen 4 output cannot exceed Pmax=40
        final_p4 = net_final.gen.at[4, "p_mw"]
        assert final_p4 <= 40.0 + 0.5, (
            f"Optimizer must clip gen 4 to Pmax=40. Got {final_p4:.2f} MW. "
            "Tool records raw; optimizer enforces limits."
        )

    def test_tool_records_justification_faithfully(self):
        """Tool must record justification text exactly as provided."""
        from llm.client import propose_generation_adjustment, _current_grid_state
        justification_text = "Test justification: reducing output to relieve Line 16 overload."
        propose_generation_adjustment(
            gen_id=4,
            proposed_delta_p_mw=-5.0,
            justification=justification_text
        )
        recorded = _current_grid_state["bid_justifications"].get(4)
        assert recorded == justification_text, (
            f"Justification must be recorded verbatim. Got: {recorded}"
        )

    def test_read_only_tools_do_not_modify_bids(self):
        """get_own_generator_state and get_ptdf_sensitivity must not alter pending_bids."""
        from llm.client import (
            get_own_generator_state, get_ptdf_sensitivity, _current_grid_state
        )
        _current_grid_state["pending_bids"][4] = 5.0  # Pre-existing bid
        _current_grid_state["ptdf_matrix"] = {"4": {"16": 0.9}}

        get_own_generator_state(gen_id=4)
        get_ptdf_sensitivity(gen_id=4, congested_line_ids=[16])

        assert _current_grid_state["pending_bids"].get(4) == 5.0, (
            "Read-only tools must not alter pending_bids"
        )


# ---------------------------------------------------------------------------
# Compliance Agent tests
# ---------------------------------------------------------------------------

class TestComplianceAgent:

    def test_empty_scope_rejected_by_compliance(self):
        """ComplianceAgent.validate() must reject empty proposed scope."""
        from llm_manager_agent import ComplianceAgent
        agent = ComplianceAgent()
        result = agent.validate(
            proposed_scope=[],
            gen_states={"0": {"P": 30.0, "Pmin": 20.0, "Pmax": 80.0}},
            pmin=np.array([20.0]),
            pmax=np.array([80.0]),
            congested_line_ids=[16]
        )
        assert result["verdict"] == "reject"
        assert result["fallback_recommended"] is True
        assert any("empty" in v.lower() for v in result["violated_constraints"])

    def test_valid_scope_accepted_by_compliance(self):
        """ComplianceAgent.validate() must accept a valid, in-bounds scope."""
        from llm_manager_agent import ComplianceAgent
        agent = ComplianceAgent()
        result = agent.validate(
            proposed_scope=[0],
            gen_states={"0": {"P": 30.0, "Pmin": 20.0, "Pmax": 80.0}},
            pmin=np.array([20.0]),
            pmax=np.array([80.0]),
            congested_line_ids=[16]
        )
        assert result["verdict"] == "accept"
        assert result["is_compliant"] is True
        assert result["fallback_recommended"] is False

    def test_exempt_zone_role_check(self, simple_ptdf_matrix, simple_gen_states, pmin, pmax, p_base):
        """Rule 2b: Reject proposed roles if they price a generator flagged exempt."""
        import pandapower.networks as pn
        from validate_llm_decision import validate_llm_decision
        net = pn.case30()
        # Exempt Gen 0 from pricing roles
        validated, fallback, reason = validate_llm_decision(
            proposed_scope=[4],
            ptdf_matrix=simple_ptdf_matrix,
            gen_states=simple_gen_states,
            net_ref=net,
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=(
                np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
                np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
                np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
                0.02, 2.0, 50.0
            ),
            congested_line_ids=[16],
            exempt_gen_ids=[0],
            proposed_roles={"0": "Primary reducer", "4": "Support reducer"}
        )
        assert fallback is True, "Priced role assigned to exempt gen must be rejected"
        assert "prices protected/exempt generator" in reason.lower()

    @patch("validate_llm_decision.run_pso_validation", return_value=True)
    def test_coverage_check_and_auto_expansion(self, mock_pso, simple_ptdf_matrix, simple_gen_states, pmin, pmax, p_base):
        """Rule 4b: If the proposed scope cannot physically clear the overload, auto-expand the scope."""
        import pandas as pd
        import pandapower.networks as pn
        from validate_llm_decision import validate_llm_decision
        net = pn.case30()
        
        # Set line flow to exceed limit significantly (say by 10 MW)
        # Line limit is 30.0. Real DataFrame with 40 MW on Line 16 (index 15)
        net.res_line = pd.DataFrame(index=range(41), columns=["p_from_mw"])
        net.res_line.at[15, "p_from_mw"] = 40.0
        
        # Gen 4 (sens = 1.0) can change from P=12 to Pmin=12 (avail reduction = 0 MW).
        # We need 10 MW reduction. Gen 1 has sens = 0.2 and Gen 2 has sens = 0.15.
        # It should expand scope by adding Gen 1 first, then Gen 2, etc. until overload is met.
        validated, fallback, reason = validate_llm_decision(
            proposed_scope=[4],
            ptdf_matrix=simple_ptdf_matrix,
            gen_states=simple_gen_states,
            net_ref=net,
            base_dispatch=p_base,
            pmin=pmin,
            pmax=pmax,
            cost_args=(
                np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
                np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
                np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
                0.02, 2.0, 50.0
            ),
            congested_line_ids=[16],
            exempt_gen_ids=[]
        )
        assert fallback is False
        # Gen 4 (0 MW reduction avail) + Gen 1 (sens 0.2 * (25 - 15) = 2.0 MW) + Gen 2 (sens 0.15 * (20 - 10) = 1.5 MW)
        # + Gen 0 (sens 0.1 * (30 - 20) = 1.0 MW) + Gen 3 (sens 0.05 * (10 - 10) = 0 MW)
        # The sum is 4.5 MW, which is still less than 10.0 MW, so it should add all available generators.
        # Therefore, validated should include 4, 1, 2, 0 (or all gens).
        assert 1 in validated
        assert 2 in validated
        assert 0 in validated

    def test_compliance_agent_tariff_cap_validation(self):
        """ComplianceAgent must reject multipliers that exceed the regulatory cap."""
        from llm_manager_agent import ComplianceAgent
        agent = ComplianceAgent()
        
        # Test India mode with multiplier > 1.2
        res = agent.validate(
            proposed_scope=[0],
            gen_states={"0": {"P": 30.0, "Pmin": 20.0, "Pmax": 80.0}},
            pmin=np.array([20.0]),
            pmax=np.array([80.0]),
            congested_line_ids=[16],
            multipliers={"0": 1.5},
            regulatory_mode="india_constrained"
        )
        assert res["verdict"] == "reject"
        assert any("exceeds regulatory cap" in v for v in res["violated_constraints"])
        
        # Test India mode with multiplier <= 1.2
        res2 = agent.validate(
            proposed_scope=[0],
            gen_states={"0": {"P": 30.0, "Pmin": 20.0, "Pmax": 80.0}},
            pmin=np.array([20.0]),
            pmax=np.array([80.0]),
            congested_line_ids=[16],
            multipliers={"0": 1.15},
            regulatory_mode="india_constrained"
        )
        assert res2["verdict"] == "accept"
