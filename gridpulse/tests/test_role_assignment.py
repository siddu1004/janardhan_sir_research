import pytest
from unittest.mock import patch, MagicMock
import numpy as np
from llm_manager_agent import LLMManagerAgent
from validate_llm_decision import validate_llm_decision


@pytest.fixture
def manager():
    return LLMManagerAgent()


# ─── compute_primary_ceiling unit tests ───

class TestPrimaryCeiling:
    def test_single_agent_scope_always_one(self):
        assert LLMManagerAgent.compute_primary_ceiling(1, 1) == 1
        assert LLMManagerAgent.compute_primary_ceiling(1, 5) == 1
        assert LLMManagerAgent.compute_primary_ceiling(1, 16) == 1

    def test_two_agent_scope(self):
        assert LLMManagerAgent.compute_primary_ceiling(2, 1) == 1
        assert LLMManagerAgent.compute_primary_ceiling(2, 10) == 1

    def test_four_agent_scope(self):
        assert LLMManagerAgent.compute_primary_ceiling(4, 1) == 1
        assert LLMManagerAgent.compute_primary_ceiling(4, 2) == 2
        assert LLMManagerAgent.compute_primary_ceiling(4, 10) == 2

    def test_five_agent_scope(self):
        assert LLMManagerAgent.compute_primary_ceiling(5, 1) == 1
        assert LLMManagerAgent.compute_primary_ceiling(5, 2) == 2
        assert LLMManagerAgent.compute_primary_ceiling(5, 16) == 2

    def test_six_agent_scope(self):
        assert LLMManagerAgent.compute_primary_ceiling(6, 1) == 1
        assert LLMManagerAgent.compute_primary_ceiling(6, 3) == 3
        assert LLMManagerAgent.compute_primary_ceiling(6, 16) == 3

    def test_minimum_always_one(self):
        assert LLMManagerAgent.compute_primary_ceiling(0, 5) == 0
        assert LLMManagerAgent.compute_primary_ceiling(1, 0) == 1


# ─── _compute_roles tests ───

class TestComputeRoles:
    def test_single_congested_line_one_primary(self, manager):
        ptdf_matrix = {
            "0": {"1": 0.0},
            "1": {"1": -0.8},
            "2": {"1": 0.3},
            "3": {"1": 0.05}
        }
        gen_states = {
            "0": {"P": 25.0}, "1": {"P": 40.0},
            "2": {"P": 30.0}, "3": {"P": 20.0}
        }
        roles = manager._compute_roles(
            active_scope=[1, 2, 3], ptdf_matrix=ptdf_matrix, gen_states=gen_states,
            congested_ids=[1], threshold=5.0, max_ptdf_val=0.8, exempt_gen_ids=[0]
        )
        assert roles["0"] == "Exempt"
        assert roles["1"] == "Primary"
        assert roles["2"] == "Support"
        assert roles["3"] == "Support"

    def test_multiple_congested_lines_scale_primary(self, manager):
        ptdf_matrix = {
            "0": {"1": -0.8, "2": -0.6, "3": -0.4},
            "1": {"1": 0.6,  "2": 0.7,  "3": 0.3},
            "2": {"1": 0.3,  "2": 0.2,  "3": 0.5},
            "3": {"1": 0.1,  "2": 0.1,  "3": 0.1},
        }
        gen_states = {
            "0": {"P": 50.0}, "1": {"P": 40.0},
            "2": {"P": 35.0}, "3": {"P": 20.0}
        }
        roles = manager._compute_roles(
            active_scope=[0, 1, 2, 3], ptdf_matrix=ptdf_matrix, gen_states=gen_states,
            congested_ids=[1, 2, 3], threshold=5.0, max_ptdf_val=0.8
        )
        primary_count = sum(1 for r in roles.values() if r == "Primary")
        assert primary_count == 2
        assert roles["0"] == "Primary"
        assert roles["1"] == "Primary"
        assert roles["2"] == "Support"
        assert roles["3"] == "Support"

    def test_threshold_respects_exempt(self, manager):
        ptdf_matrix = {
            "0": {"1": 0.0},
            "1": {"1": -0.8},
            "2": {"1": 0.3},
            "3": {"1": 0.05}
        }
        roles = manager._compute_roles(
            active_scope=[1], ptdf_matrix=ptdf_matrix, gen_states={},
            congested_ids=[1], threshold=5.0, max_ptdf_val=0.8, exempt_gen_ids=[0]
        )
        assert roles["0"] == "Exempt"
        assert roles["1"] == "Primary"

    def test_outside_scope_support_threshold(self, manager):
        ptdf_matrix = {
            "1": {"1": -0.8}, "2": {"1": 0.3}, "3": {"1": 0.05}
        }
        roles = manager._compute_roles(
            active_scope=[1], ptdf_matrix=ptdf_matrix, gen_states={},
            congested_ids=[1], threshold=20.0, max_ptdf_val=0.8
        )
        assert roles["1"] == "Primary"
        assert roles["2"] == "Support"
        assert roles["3"] == "Monitor-only"


# ─── Validator Rule 2b/2c/2d tests ───

class TestValidatorRoles:
    @pytest.fixture
    def mock_net(self):
        net = MagicMock()
        net.line = [MagicMock()] * 10
        net.res_line = None
        return net

    def test_rule2b_exempt_exclusion(self, mock_net):
        gen_states = {"0": {}, "1": {}, "2": {}}
        res, fallback, reason = validate_llm_decision(
            proposed_scope=[1, 2], ptdf_matrix={}, gen_states=gen_states,
            net_ref=mock_net, base_dispatch=[], pmin=[], pmax=[], cost_args={},
            congested_line_ids=[1], exempt_gen_ids=[2],
            proposed_roles={"1": "Primary", "2": "Exempt"}
        )
        assert fallback is True
        assert "Proposed scope contains protected generator ID 2" in reason

    def test_rule2c_silent_downgrade(self, mock_net):
        ptdf_matrix = {"1": {"1": 0.1}, "2": {"1": 0.9}}
        gen_states = {"0": {}, "1": {}, "2": {}}
        res, fallback, reason = validate_llm_decision(
            proposed_scope=[1, 2], ptdf_matrix=ptdf_matrix, gen_states=gen_states,
            net_ref=mock_net, base_dispatch=[], pmin=[], pmax=[], cost_args={},
            congested_line_ids=[1],
            proposed_roles={"1": "Primary", "2": "Support"}
        )
        assert fallback is True
        assert "higher PTDF sensitivity" in reason

    def test_rule2d_zero_primary_rejected(self, mock_net):
        gen_states = {"0": {}, "1": {}}
        res, fallback, reason = validate_llm_decision(
            proposed_scope=[0, 1], ptdf_matrix={"0": {"1": 0.5}, "1": {"1": 0.3}},
            gen_states=gen_states, net_ref=mock_net, base_dispatch=[], pmin=[], pmax=[],
            cost_args={}, congested_line_ids=[1],
            proposed_roles={"0": "Support", "1": "Support"}
        )
        assert fallback is True
        assert "Zero Primary agents" in reason

    def test_rule2d_ceiling_exceeded(self, mock_net):
        gen_states = {"0": {}, "1": {}, "2": {}, "3": {}}
        ptdf_matrix = {
            "0": {"1": 0.8}, "1": {"1": 0.7}, "2": {"1": 0.6}, "3": {"1": 0.1}
        }
        res, fallback, reason = validate_llm_decision(
            proposed_scope=[0, 1, 2, 3], ptdf_matrix=ptdf_matrix,
            gen_states=gen_states, net_ref=mock_net, base_dispatch=[], pmin=[], pmax=[],
            cost_args={}, congested_line_ids=[1],
            proposed_roles={"0": "Primary", "1": "Primary", "2": "Primary", "3": "Support"}
        )
        assert fallback is True
        assert "severity-scaled ceiling" in reason

    @patch("validate_llm_decision.run_pso_validation", return_value=True)
    def test_rule2d_within_ceiling_accepted(self, mock_pso, mock_net):
        gen_states = {
            "0": {"P": 40.0, "Pmin": 10.0, "Pmax": 80.0},
            "1": {"P": 30.0, "Pmin": 10.0, "Pmax": 80.0},
            "2": {"P": 20.0, "Pmin": 10.0, "Pmax": 80.0},
            "3": {"P": 10.0, "Pmin": 10.0, "Pmax": 80.0}
        }
        ptdf_matrix = {
            "0": {"1": 0.8, "2": 0.7, "3": 0.5},
            "1": {"1": 0.7, "2": 0.6, "3": 0.4},
            "2": {"1": 0.3, "2": 0.2, "3": 0.3},
            "3": {"1": 0.1, "2": 0.1, "3": 0.1}
        }
        res, fallback, reason = validate_llm_decision(
            proposed_scope=[0, 1, 2, 3], ptdf_matrix=ptdf_matrix,
            gen_states=gen_states, net_ref=mock_net,
            base_dispatch=np.array([40.0, 30.0, 20.0, 10.0]),
            pmin=np.array([10.0, 10.0, 10.0, 10.0]),
            pmax=np.array([80.0, 80.0, 80.0, 80.0]),
            cost_args=({}, {}, {}), congested_line_ids=[1, 2, 3],
            proposed_roles={"0": "Primary", "1": "Primary", "2": "Support", "3": "Monitor-only"}
        )
        assert fallback is False
        assert reason == "Success"

