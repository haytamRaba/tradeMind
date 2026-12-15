from app.agents.pre_trade import review_pre_trade
from app.api.schemas.insights import PreTradeRequest


def test_pre_trade_review_retrieves_question_and_risk_evidence():
    research = {
        "report": {"signal": "HOLD", "interpretation": "The technical price trend is positive."},
        "rationale": {
            "risks": ["Volatility may invalidate this setup."],
            "key_factors": ["The trend is above its moving average."],
        },
        "debate": {"bear_case": {"arguments": ["A reversal could cause drawdown."]}},
    }
    result = review_pre_trade(
        "MSFT",
        research,
        PreTradeRequest(
            horizon="long",
            risk_profile="conservative",
            focus="risk",
            question="What volatility risks could cause a drawdown?",
        ),
    )

    assert result.signal == "HOLD"
    assert result.parameters.horizon == "long"
    assert result.evidence
    assert any("Volatility" in item.content or "drawdown" in item.content for item in result.evidence)
    assert "does not make or execute" in result.summary


def test_pre_trade_review_reports_missing_risk_evidence():
    result = review_pre_trade(
        "MSFT",
        {"report": {"signal": "INSUFFICIENT_DATA"}},
        PreTradeRequest(focus="risk"),
    )
    assert result.signal == "INSUFFICIENT_DATA"
    assert "No risk evidence" in result.considerations[-1]
