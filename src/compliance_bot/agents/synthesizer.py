"""Synthesizer: combines the three agent verdicts into one ComplianceReport.

Routing is a pure function (no LLM). The LLM is only used to write the
human-readable memo from the structured findings. This is the
deliberate split that lets the system give crisp, auditable verdicts
while still producing a memo that reads well.

Routing rules (deterministic):

1. All three return verdict="pass" with confidence > 0.85
   -> final_verdict = "GO"

2. Any agent returns verdict="fail" with confidence > 0.7 AND has at
   least one finding with severity="blocker"
   -> final_verdict = "NO_GO"

3. All agents returned with confidence < 0.5
   -> final_verdict = "INSUFFICIENT_DATA"

4. Anything else (mixed signals: some uncertain, some pass-but-low,
   conflicting severities)
   -> final_verdict = "HUMAN_REVIEW", with ConflictNotes naming the
       specific disagreements

The Synthesizer DOES NOT try to break ties on its own. Conflicts are
surfaced with context to a human reviewer.
"""
from __future__ import annotations

import os

from ..models import (
    AgentVerdict,
    ComplianceReport,
    ConflictNote,
    FinalVerdict,
)

# Routing thresholds. Tunable; tested in tests/test_synthesizer.py.
PASS_CONFIDENCE_THRESHOLD = 0.85
FAIL_CONFIDENCE_THRESHOLD = 0.70
LOW_CONFIDENCE_THRESHOLD = 0.50

# The memo writer runs on Sonnet — the synthesizer step is the one place
# where prose quality is the deliverable, so the cost premium is worth it.
DEFAULT_SYNTHESIZER_MODEL = "claude-sonnet-4-6"
MAX_MEMO_TOKENS = 900


def _has_blocker(verdict: AgentVerdict) -> bool:
    """True if the verdict carries a severity='blocker' finding."""
    return any(f.severity == "blocker" for f in verdict.findings)


def _route(verdicts: list[AgentVerdict]) -> tuple[FinalVerdict, list[ConflictNote]]:
    """Deterministic routing. Pure function.

    Returns (final_verdict, list_of_conflicts).
    """
    if not verdicts:
        return "INSUFFICIENT_DATA", []

    # Exclude errored agents from quorum; treat them like "uncertain" with 0 conf.
    good = [v for v in verdicts if v.error is None]
    if not good:
        return "INSUFFICIENT_DATA", []

    # Path 1: all pass with high confidence -> GO
    if all(v.verdict == "pass" and v.confidence > PASS_CONFIDENCE_THRESHOLD for v in good):
        return "GO", []

    # Path 2: any fail with blocker + high confidence -> NO_GO
    for v in good:
        if v.verdict == "fail" and v.confidence > FAIL_CONFIDENCE_THRESHOLD and _has_blocker(v):
            return "NO_GO", []

    # Path 3: every agent is low-confidence -> INSUFFICIENT_DATA
    if all(v.confidence < LOW_CONFIDENCE_THRESHOLD for v in good):
        return "INSUFFICIENT_DATA", []

    # Path 4 (default): mixed signals -> HUMAN_REVIEW with conflict notes
    conflicts = _build_conflicts(good)
    return "HUMAN_REVIEW", conflicts


def _build_conflicts(verdicts: list[AgentVerdict]) -> list[ConflictNote]:
    """Identify pairwise disagreements between agents and describe them.

    The point: a reviewer should be able to look at conflict notes and
    know exactly which agents disagreed and on what dimension.
    """
    conflicts: list[ConflictNote] = []

    # Conflict type 1: verdict disagreement (one pass, one uncertain/fail)
    verdict_groups: dict[str, list[str]] = {}
    for v in verdicts:
        verdict_groups.setdefault(v.verdict, []).append(v.agent_name)

    if len(verdict_groups) > 1:
        pass_agents = verdict_groups.get("pass", [])
        uncertain_agents = verdict_groups.get("uncertain", [])
        fail_agents = verdict_groups.get("fail", [])

        if pass_agents and uncertain_agents:
            conflicts.append(ConflictNote(
                between=pass_agents + uncertain_agents,
                description=(
                    f"{', '.join(pass_agents)} returned pass; "
                    f"{', '.join(uncertain_agents)} returned uncertain. "
                    f"Reviewer should resolve the uncertainty before approval."
                ),
                routing_decision="human review of the uncertain finding(s)",
            ))
        if pass_agents and fail_agents:
            conflicts.append(ConflictNote(
                between=pass_agents + fail_agents,
                description=(
                    f"{', '.join(pass_agents)} returned pass; "
                    f"{', '.join(fail_agents)} returned fail. "
                    f"Verdict conflict requires escalation."
                ),
                routing_decision="escalate to legal / compliance lead",
            ))

    # Conflict type 2: low confidence on a "pass"
    low_conf_passes = [
        v.agent_name for v in verdicts
        if v.verdict == "pass" and v.confidence < PASS_CONFIDENCE_THRESHOLD
    ]
    if low_conf_passes:
        conflicts.append(ConflictNote(
            between=low_conf_passes,
            description=(
                f"{', '.join(low_conf_passes)} returned pass but with confidence "
                f"below {PASS_CONFIDENCE_THRESHOLD}. The pass is qualified."
            ),
            routing_decision="confirm with the agent's underlying findings",
        ))

    # Conflict type 3: universal uncertainty (all agents uncertain).
    # Not a disagreement, but a signal that no rule domain could clear the
    # promotion. Surface it so the reviewer sees that cumulative uncertainty
    # drove the HUMAN_REVIEW verdict, not a specific agent disagreement.
    if len(verdict_groups) == 1 and "uncertain" in verdict_groups:
        all_uncertain = verdict_groups["uncertain"]
        if len(all_uncertain) >= 2:
            conflicts.append(ConflictNote(
                between=all_uncertain,
                description=(
                    f"All agents ({', '.join(all_uncertain)}) returned uncertain. "
                    f"No rule domain could clear this with confidence; the HUMAN_REVIEW "
                    f"verdict reflects cumulative uncertainty across every check, not a "
                    f"between-agent disagreement."
                ),
                routing_decision="reviewer must resolve every uncertain finding before approval",
            ))

    return conflicts


def synthesize(
    promotion_id: str,
    verdicts: list[AgentVerdict],
    *,
    api_key: str | None = None,
    model: str = DEFAULT_SYNTHESIZER_MODEL,
    latency_seconds: float = 0.0,
    cost_usd: float = 0.0,
) -> ComplianceReport:
    """Combine agent verdicts into a final ComplianceReport.

    Routing is deterministic (see _route). LLM is called only to draft
    the memo from the structured findings.
    """
    final_verdict, conflicts = _route(verdicts)

    # Aggregate confidence: mean of non-errored agents
    good = [v for v in verdicts if v.error is None]
    overall_confidence = (
        sum(v.confidence for v in good) / len(good) if good else 0.0
    )

    memo = _draft_memo(
        promotion_id, final_verdict, verdicts, conflicts,
        api_key=api_key, model=model,
    )

    return ComplianceReport(
        promotion_id=promotion_id,
        final_verdict=final_verdict,
        confidence=overall_confidence,
        agent_verdicts=verdicts,
        conflicts=conflicts,
        memo=memo,
        latency_seconds=latency_seconds,
        cost_usd=cost_usd,
    )


def _draft_memo(
    promotion_id: str,
    final_verdict: FinalVerdict,
    verdicts: list[AgentVerdict],
    conflicts: list[ConflictNote],
    *,
    api_key: str | None,
    model: str,
) -> str:
    """Use Sonnet to write a human-readable markdown memo.

    Falls back to a deterministic template if no API key is set.
    """
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return _deterministic_memo(promotion_id, final_verdict, verdicts, conflicts)

    try:
        from anthropic import Anthropic
    except ImportError:
        return _deterministic_memo(promotion_id, final_verdict, verdicts, conflicts)

    prompt = _build_memo_prompt(promotion_id, final_verdict, verdicts, conflicts)
    try:
        client = Anthropic(api_key=key)
        resp = client.messages.create(
            model=model,
            max_tokens=MAX_MEMO_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in resp.content if hasattr(block, "text"))
    except Exception:
        return _deterministic_memo(promotion_id, final_verdict, verdicts, conflicts)


def _build_memo_prompt(
    promotion_id: str,
    final_verdict: FinalVerdict,
    verdicts: list[AgentVerdict],
    conflicts: list[ConflictNote],
) -> str:
    """The prompt for the memo writer. Memo is 200-400 words, structured."""
    verdict_section = "\n".join(
        f"- **{v.agent_name}**: {v.verdict} (confidence {v.confidence:.2f}). "
        f"{v.summary} "
        f"Findings: {len(v.findings)} ({sum(1 for f in v.findings if f.severity == 'blocker')} blocker, "
        f"{sum(1 for f in v.findings if f.severity == 'warning')} warning, "
        f"{sum(1 for f in v.findings if f.severity == 'info')} info)"
        for v in verdicts
    )
    findings_detail = "\n".join(
        f"  - [{f.severity}] {f.rule_id}: {f.message}"
        for v in verdicts for f in v.findings
    ) or "  (no findings)"
    conflicts_section = "\n".join(
        f"- between {', '.join(c.between)}: {c.description}"
        for c in conflicts
    ) or "_No conflicts._"

    return f"""Write a 200-400 word compliance review memo for a CPG brand manager.

Promotion ID: {promotion_id}
Final verdict: {final_verdict}

Per-agent verdicts:
{verdict_section}

Top findings:
{findings_detail}

Conflicts to surface:
{conflicts_section}

Write the memo as markdown. Structure:
- One-sentence headline
- Verdict + reason
- Top 3 findings (cite the rule_id)
- For HUMAN_REVIEW: explicitly call out each conflict
- Recommended next step (one sentence)

Tone: direct, professional, no fluff. The reader is a brand manager,
not a lawyer."""


def _deterministic_memo(
    promotion_id: str,
    final_verdict: FinalVerdict,
    verdicts: list[AgentVerdict],
    conflicts: list[ConflictNote],
) -> str:
    """Fallback memo with no LLM. Used when the API is unavailable."""
    lines = [
        f"# Compliance Review: {promotion_id}",
        "",
        f"**Verdict:** `{final_verdict}`",
        "",
        "## Per-agent results",
        "",
    ]
    for v in verdicts:
        lines.append(
            f"- **{v.agent_name}**: {v.verdict} "
            f"(confidence {v.confidence:.2f}) — {v.summary}"
        )
    lines.append("")
    lines.append("## Top findings")
    lines.append("")
    findings_added = 0
    for v in verdicts:
        for f in v.findings:
            if findings_added >= 5:
                break
            lines.append(f"- [{f.severity}] **{f.rule_id}**: {f.message}")
            if f.suggested_fix:
                lines.append(f"  - Suggested fix: {f.suggested_fix}")
            findings_added += 1
        if findings_added >= 5:
            break
    if conflicts:
        lines.append("")
        lines.append("## Conflicts requiring resolution")
        lines.append("")
        for c in conflicts:
            lines.append(f"- between {', '.join(c.between)}: {c.description}")
            lines.append(f"  - Routing: {c.routing_decision}")
    return "\n".join(lines) + "\n"
