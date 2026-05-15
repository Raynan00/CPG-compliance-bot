"""Tests for the Pydantic model contracts."""
import json
from datetime import date
from pathlib import Path

from compliance_bot.models import (
    AgentVerdict,
    ComplianceReport,
    Finding,
    Promotion,
)


def test_promotion_loads_from_clean_example():
    path = Path(__file__).parent.parent / "examples" / "promo_1_clean.json"
    promo = Promotion(**json.loads(path.read_text()))
    assert promo.brand == "Pringles"
    assert promo.retailer == "walmart"
    assert promo.discount_pct == 20.0
    assert promo.start_date == date(2026, 7, 15)


def test_promotion_rejects_invalid_retailer():
    """Promotion.retailer is a Literal; unknown values must raise."""
    import pydantic
    with __import__('pytest').raises(pydantic.ValidationError):
        Promotion(
            promotion_id="X", brand="Y", retailer="bestbuy",  # not in Literal
            start_date=date(2026, 1, 1), end_date=date(2026, 1, 2),
            budget_usd=1000, channels=["display"], creative_copy="x",
        )


def test_agent_verdict_confidence_range():
    """confidence must be in [0, 1]; reject 1.5."""
    import pydantic
    with __import__('pytest').raises(pydantic.ValidationError):
        AgentVerdict(
            agent_name="ftc", verdict="pass", confidence=1.5,
            summary="x",
        )


def test_finding_roundtrip():
    f = Finding(
        severity="blocker", rule_id="FTC.16CFR233.1",
        message="Was/now price not bona fide", suggested_fix="Use 'sale price' framing",
    )
    assert f.model_dump()["rule_id"] == "FTC.16CFR233.1"


def test_compliance_report_minimal():
    report = ComplianceReport(
        promotion_id="X", final_verdict="GO", confidence=0.9,
        agent_verdicts=[], memo="LGTM",
    )
    assert report.final_verdict == "GO"
