from unittest.mock import Mock

from app.api.dependencies import get_research_agent, get_structured_narrator


def test_browser_model_key_is_used_for_structured_narration():
    narrator = get_structured_narrator(model_api_key="sk-browser-test")
    assert narrator.api_key is not None
    assert narrator.api_key.get_secret_value() == "sk-browser-test"


def test_browser_model_key_is_used_for_research_explanations():
    agent = get_research_agent(
        market_data=Mock(),
        model_api_key="sk-browser-test",
    )
    assert agent.narrator.api_key is not None
    assert agent.narrator.api_key.get_secret_value() == "sk-browser-test"
