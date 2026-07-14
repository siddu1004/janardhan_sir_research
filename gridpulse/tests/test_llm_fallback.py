import pytest
from unittest.mock import MagicMock, patch
import json
import openai
from llm.client import call_agent_llm, ManagerDecision

class MockGeminiResponse:
    def __init__(self, text, prompt_tokens=100, candidates_tokens=50):
        self.text = text
        self.usage_metadata = MagicMock()
        self.usage_metadata.prompt_token_count = prompt_tokens
        self.usage_metadata.candidates_token_count = candidates_tokens
        self.function_calls = None

class MockOpenAICompletion:
    def __init__(self, content, prompt_tokens=200, completion_tokens=100):
        self.choices = [
            MagicMock(message=MagicMock(content=content))
        ]
        self.usage = MagicMock()
        self.usage.prompt_tokens = prompt_tokens
        self.usage.completion_tokens = completion_tokens

@pytest.fixture
def mock_clients():
    with patch("llm.client._client") as mock_gemini, \
         patch("llm.client._openai_client") as mock_openai, \
         patch("llm.client.GEMINI_API_KEY", "real-key"), \
         patch("llm.client.LLM_MODE", "live"):
        yield mock_gemini, mock_openai

def test_gemini_success(mock_clients):
    mock_gemini, mock_openai = mock_clients
    
    valid_decision = {
        "algorithm": "PSO",
        "scoped_agents": ["0", "2"],
        "penalty_weight_override": 15.0,
        "reasoning": "PTDF check passes",
        "confidence": 0.95
    }
    
    mock_gemini.models.generate_content.return_value = MockGeminiResponse(json.dumps(valid_decision))
    
    res = call_agent_llm("System prompt", {"generator_states": {}}, "Manager Agent", response_schema=ManagerDecision)
    
    assert res["algorithm"] == "PSO"
    assert res["scoped_agents"] == ["0", "2"]
    assert res["confidence"] == 0.95
    mock_gemini.models.generate_content.assert_called_once()
    mock_openai.chat.completions.create.assert_not_called()

def test_gemini_timeout_nemotron_success(mock_clients):
    mock_gemini, mock_openai = mock_clients
    
    # Gemini raises TimeoutError
    mock_gemini.models.generate_content.side_effect = TimeoutError("Gemini timed out")
    
    valid_decision = {
        "algorithm": "PSO",
        "scoped_agents": ["4"],
        "penalty_weight_override": 25.0,
        "reasoning": "Nemotron handles fallback",
        "confidence": 0.8
    }
    mock_openai.chat.completions.create.return_value = MockOpenAICompletion(json.dumps(valid_decision))
    
    res = call_agent_llm("System prompt", {"generator_states": {}}, "Manager Agent", response_schema=ManagerDecision)
    
    assert res["algorithm"] == "PSO"
    assert res["scoped_agents"] == ["4"]
    mock_gemini.models.generate_content.assert_called_once()
    mock_openai.chat.completions.create.assert_called_once()

def test_both_fail_deterministic_fallback(mock_clients):
    mock_gemini, mock_openai = mock_clients
    
    mock_gemini.models.generate_content.side_effect = TimeoutError("Gemini timed out")
    mock_openai.chat.completions.create.side_effect = openai.APITimeoutError(
        request=MagicMock()
    )
    
    payload = {"generator_states": {"0": {}, "1": {}, "2": {}, "3": {}, "4": {}}} # case30 layout
    
    res = call_agent_llm("System prompt", payload, "Manager Agent", response_schema=ManagerDecision)
    
    assert res["algorithm"] == "fallback_deterministic"
    assert res["scoped_agents"] == ["4"] # case30 default fallback scope
    mock_gemini.models.generate_content.assert_called_once()
    mock_openai.chat.completions.create.assert_called_once()

def test_gemini_schema_invalid_one_retry(mock_clients):
    mock_gemini, mock_openai = mock_clients
    
    invalid_response = MockGeminiResponse("invalid json text")
    
    valid_decision = {
        "algorithm": "PSO_penalty_adjusted",
        "scoped_agents": ["1", "3"],
        "penalty_weight_override": 10.0,
        "reasoning": "Resolved schema error",
        "confidence": 0.9
    }
    valid_response = MockGeminiResponse(json.dumps(valid_decision))
    
    # First call returns invalid, second returns valid
    mock_gemini.models.generate_content.side_effect = [invalid_response, valid_response]
    
    res = call_agent_llm("System prompt", {"generator_states": {}}, "Manager Agent", response_schema=ManagerDecision)
    
    assert res["algorithm"] == "PSO_penalty_adjusted"
    assert res["scoped_agents"] == ["1", "3"]
    assert mock_gemini.models.generate_content.call_count == 2
    mock_openai.chat.completions.create.assert_not_called()
