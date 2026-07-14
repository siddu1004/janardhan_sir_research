# -*- coding: utf-8 -*-
"""
test_llm_validator.py
=====================
Unit tests verifying that the validate_llm_decision guardrail path
correctly rejects non-compliant LLM decisions (empty, missing highest-sensitivity gen,
invalid gen_ids).
"""

import pytest
import numpy as np
import pandapower as pp
import pandapower.networks as pn
from validate_llm_decision import validate_llm_decision

@pytest.fixture
def base_case30_data():
    net = pn.case30()
    # Mock parameters
    pmin = np.array([20.0, 15.0, 10.0, 10.0, 12.0])
    pmax = np.array([80.0, 50.0, 55.0, 30.0, 40.0])
    p_base = net.gen["p_mw"].values.copy()
    cost_args = (
        np.array([0.0175, 0.015, 0.025, 0.03, 0.02]),
        np.array([1.75, 1.5, 3.0, 3.5, 3.0]),
        np.array([60.0, 70.0, 40.0, 30.0, 20.0]),
        0.02, 2.0, 50.0
    )
    # Mock PTDF matrix: only Gen 4 (0-indexed, PV 4) has sensitivity to Line 16
    ptdf_matrix = {
        "0": {"16": 0.0},
        "1": {"16": 0.0},
        "2": {"16": 0.0},
        "3": {"16": 0.0},
        "4": {"16": -1.0}
    }
    gen_states = {
        str(i): {"P": float(p_base[i]), "Pmin": float(pmin[i]), "Pmax": float(pmax[i])}
        for i in range(5)
    }
    return net, p_base, pmin, pmax, cost_args, ptdf_matrix, gen_states

def test_reject_empty_scope(base_case30_data):
    net, p_base, pmin, pmax, cost_args, ptdf, states = base_case30_data
    # Empty scope
    scope, fallback, reason = validate_llm_decision(
        [], ptdf, states, net, p_base, pmin, pmax, cost_args, [16]
    )
    assert fallback is True
    assert "empty" in reason.lower()

def test_reject_invalid_gen_id(base_case30_data):
    net, p_base, pmin, pmax, cost_args, ptdf, states = base_case30_data
    # Scope containing invalid gen id (5)
    scope, fallback, reason = validate_llm_decision(
        [4, 5], ptdf, states, net, p_base, pmin, pmax, cost_args, [16]
    )
    assert fallback is True
    assert "invalid" in reason.lower()

def test_reject_excludes_highest_sensitivity_gen(base_case30_data):
    net, p_base, pmin, pmax, cost_args, ptdf, states = base_case30_data
    # Gen 4 has highest sensitivity (-1.0), so scope excluding 4 must be rejected
    scope, fallback, reason = validate_llm_decision(
        [1, 2], ptdf, states, net, p_base, pmin, pmax, cost_args, [16]
    )
    assert fallback is True
    assert "excludes the highest sensitivity" in reason

def test_accepts_valid_scope(base_case30_data):
    net, p_base, pmin, pmax, cost_args, ptdf, states = base_case30_data
    # Valid scope includes Gen 4
    scope, fallback, reason = validate_llm_decision(
        [4], ptdf, states, net, p_base, pmin, pmax, cost_args, [16]
    )
    assert fallback is False
    assert reason == "Success"
    assert scope == [4]
