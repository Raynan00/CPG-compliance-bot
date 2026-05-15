"""FTC compliance agent.

Reviews the promotion against US Federal Trade Commission advertising
rules: endorsements (16 CFR 255), was/now pricing (16 CFR 233),
health-claim substantiation, deceptive scarcity.
"""
from __future__ import annotations

from ..models import AgentVerdict, Promotion
from ._common import (
    DEFAULT_AGENT_MODEL,
    build_agent_prompt,
    call_claude_for_verdict,
    load_ruleset,
)

FTC_ROLE = (
    "You enforce FTC advertising rules on CPG promotional copy: "
    "endorsements (16 CFR 255), was/now pricing (16 CFR 233), "
    "health-claim substantiation, deceptive scarcity."
)

FTC_INSTRUCTIONS = (
    "Scan creative_copy for: unsubstantiated health claims (blocker), "
    "was/now pricing without bona-fide prior price (warning), "
    "buried influencer disclosures (warning/blocker), "
    "deceptive urgency on recurring promos (warning)."
)


def review_ftc(
    promotion: Promotion,
    *,
    api_key: str | None = None,
    model: str = DEFAULT_AGENT_MODEL,
) -> AgentVerdict:
    """Review the promotion against FTC rules. Returns a structured AgentVerdict."""
    ruleset = load_ruleset("ftc_rules.md")
    prompt = build_agent_prompt(
        agent_name="ftc",
        role_description=FTC_ROLE,
        ruleset=ruleset,
        promotion=promotion,
        additional_instructions=FTC_INSTRUCTIONS,
    )
    return call_claude_for_verdict(
        agent_name="ftc",
        prompt=prompt,
        api_key=api_key,
        model=model,
    )
