"""Integration tests for the LangGraph orchestration.

Runs the full graph with mocked agent responses so we can verify the
fan-out / fan-in wiring without burning API spend. The actual LLM
behavior is covered by the per-agent prompt tests (and by manual
runs on the three example promotions).
"""
import json
from pathlib import Path
from unittest.mock import patch

from compliance_bot.graph import run_compliance_check
from compliance_bot.models import AgentVerdict, Finding, Promotion


def _load_promo(filename):
    path = Path(__file__).parent.parent / "examples" / filename
    return Promotion(**json.loads(path.read_text()))


def _mock_verdict(name, verdict, conf, with_blocker=False):
    findings = []
    if with_blocker:
        findings.append(Finding(
            severity="blocker", rule_id="MOCK.1",
            message="mocked blocker",
        ))
    return AgentVerdict(
        agent_name=name, verdict=verdict, confidence=conf,
        summary=f"mock {name}", findings=findings,
    )


def test_graph_all_pass_routes_to_GO():
    promo = _load_promo("promo_1_clean.json")
    with patch("compliance_bot.graph.review_ftc", return_value=_mock_verdict("ftc", "pass", 0.92)), \
         patch("compliance_bot.graph.review_retailer", return_value=_mock_verdict("retailer", "pass", 0.9)), \
         patch("compliance_bot.graph.review_brand", return_value=_mock_verdict("brand", "pass", 0.88)):
        report = run_compliance_check(promo)
    assert report.final_verdict == "GO"
    assert report.promotion_id == promo.promotion_id
    assert len(report.agent_verdicts) == 3


def test_graph_ftc_blocker_routes_to_NO_GO():
    promo = _load_promo("promo_2_conflict.json")
    with patch("compliance_bot.graph.review_ftc", return_value=_mock_verdict("ftc", "fail", 0.95, with_blocker=True)), \
         patch("compliance_bot.graph.review_retailer", return_value=_mock_verdict("retailer", "pass", 0.9)), \
         patch("compliance_bot.graph.review_brand", return_value=_mock_verdict("brand", "uncertain", 0.5)):
        report = run_compliance_check(promo)
    assert report.final_verdict == "NO_GO"


def test_graph_uncertain_routes_to_HUMAN_REVIEW():
    promo = _load_promo("promo_3_borderline.json")
    with patch("compliance_bot.graph.review_ftc", return_value=_mock_verdict("ftc", "uncertain", 0.6)), \
         patch("compliance_bot.graph.review_retailer", return_value=_mock_verdict("retailer", "pass", 0.85)), \
         patch("compliance_bot.graph.review_brand", return_value=_mock_verdict("brand", "uncertain", 0.55)):
        report = run_compliance_check(promo)
    assert report.final_verdict == "HUMAN_REVIEW"
    assert len(report.conflicts) >= 1
