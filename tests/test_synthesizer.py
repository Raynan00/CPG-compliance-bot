"""Tests for the routing logic in synthesizer._route.

Pin the state-handoff behavior. No LLM calls — routing is pure.
"""
from compliance_bot.agents.synthesizer import _route
from compliance_bot.models import AgentVerdict, Finding


def _verdict(name, v, conf, severity=None):
    findings = []
    if severity:
        findings.append(Finding(severity=severity, rule_id="TEST.1", message="x"))
    return AgentVerdict(
        agent_name=name, verdict=v, confidence=conf,
        summary=f"{name} says {v}", findings=findings,
    )


def test_all_pass_high_confidence_routes_to_GO():
    verdicts = [
        _verdict("ftc", "pass", 0.9),
        _verdict("retailer", "pass", 0.92),
        _verdict("brand", "pass", 0.88),
    ]
    final, conflicts = _route(verdicts)
    assert final == "GO"
    assert conflicts == []


def test_blocker_finding_routes_to_NO_GO():
    verdicts = [
        _verdict("ftc", "fail", 0.85, severity="blocker"),
        _verdict("retailer", "pass", 0.9),
        _verdict("brand", "pass", 0.9),
    ]
    final, _ = _route(verdicts)
    assert final == "NO_GO"


def test_fail_without_blocker_does_not_force_NO_GO():
    """A fail with only 'warning' findings shouldn't auto-NO_GO."""
    verdicts = [
        _verdict("ftc", "fail", 0.85, severity="warning"),
        _verdict("retailer", "pass", 0.9),
        _verdict("brand", "pass", 0.9),
    ]
    final, _ = _route(verdicts)
    assert final == "HUMAN_REVIEW"


def test_mixed_uncertain_routes_to_HUMAN_REVIEW():
    """The headline case. One uncertain + two pass should NOT auto-pass."""
    verdicts = [
        _verdict("ftc", "uncertain", 0.6),
        _verdict("retailer", "pass", 0.9),
        _verdict("brand", "pass", 0.88),
    ]
    final, conflicts = _route(verdicts)
    assert final == "HUMAN_REVIEW"
    assert len(conflicts) >= 1
    assert any("ftc" in c.between for c in conflicts)


def test_all_low_confidence_routes_to_INSUFFICIENT_DATA():
    verdicts = [
        _verdict("ftc", "pass", 0.3),
        _verdict("retailer", "pass", 0.4),
        _verdict("brand", "uncertain", 0.2),
    ]
    final, _ = _route(verdicts)
    assert final == "INSUFFICIENT_DATA"


def test_low_confidence_pass_flagged_as_conflict():
    """If all agents 'pass' but one is below confidence threshold, surface it."""
    verdicts = [
        _verdict("ftc", "pass", 0.92),
        _verdict("retailer", "pass", 0.7),  # below 0.85 threshold
        _verdict("brand", "pass", 0.9),
    ]
    final, conflicts = _route(verdicts)
    assert final == "HUMAN_REVIEW"
    assert any("retailer" in c.between for c in conflicts)


def test_all_uncertain_surfaces_universal_uncertainty_conflict():
    """All agents uncertain -> HUMAN_REVIEW with a 'universal uncertainty' conflict note."""
    verdicts = [
        _verdict("ftc", "uncertain", 0.65),
        _verdict("retailer", "uncertain", 0.65),
        _verdict("brand", "uncertain", 0.65),
    ]
    final, conflicts = _route(verdicts)
    assert final == "HUMAN_REVIEW"
    assert len(conflicts) == 1
    assert set(conflicts[0].between) == {"ftc", "retailer", "brand"}
    assert "cumulative uncertainty" in conflicts[0].description.lower()


def test_empty_verdicts_routes_to_INSUFFICIENT_DATA():
    final, conflicts = _route([])
    assert final == "INSUFFICIENT_DATA"
    assert conflicts == []


def test_all_errored_routes_to_INSUFFICIENT_DATA():
    v = AgentVerdict(
        agent_name="ftc", verdict="uncertain", confidence=0.0,
        summary="", error="API failure",
    )
    final, _ = _route([v])
    assert final == "INSUFFICIENT_DATA"
