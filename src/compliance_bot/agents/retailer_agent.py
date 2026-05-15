"""Retailer compliance agent.

Routes the promotion against the named retailer's policy file
(Walmart Connect, Amazon Vendor Central, Target Roundel). Each
retailer's ruleset lives in `data/retailer_<name>.md` so policy
swaps don't require code changes.
"""
from __future__ import annotations

from ..models import AgentVerdict, Promotion
from ._common import (
    DEFAULT_AGENT_MODEL,
    build_agent_prompt,
    call_claude_for_verdict,
    load_ruleset,
)

# Map the Promotion.retailer Literal to its ruleset file. Add a new
# retailer by dropping a markdown file in data/ and registering it here.
_RULESET_BY_RETAILER: dict[str, str] = {
    "walmart": "retailer_walmart.md",
    "amazon": "retailer_amazon.md",
    "target": "retailer_target.md",
}

RETAILER_ROLE = (
    "You enforce retailer-specific promotional policies for CPG vendors. "
    "You check the retailer named in the promotion against that retailer's "
    "ruleset only."
)

RETAILER_INSTRUCTIONS = (
    "Check creative copy compliance with retailer tone/length rules, "
    "health-claim restrictions, budget minimums for channels, "
    "exclusivity-window violations, lead time vs start_date."
)


def review_retailer(
    promotion: Promotion,
    *,
    api_key: str | None = None,
    model: str = DEFAULT_AGENT_MODEL,
) -> AgentVerdict:
    """Review the promotion against the named retailer's policy ruleset."""
    ruleset_file = _RULESET_BY_RETAILER.get(promotion.retailer)
    if ruleset_file is None:
        return AgentVerdict(
            agent_name="retailer",
            verdict="uncertain",
            confidence=0.2,
            summary=f"No policy data on file for retailer={promotion.retailer}",
        )
    ruleset = load_ruleset(ruleset_file)
    if not ruleset:
        return AgentVerdict(
            agent_name="retailer",
            verdict="uncertain",
            confidence=0.2,
            summary=f"Policy file {ruleset_file} not found",
        )
    prompt = build_agent_prompt(
        agent_name="retailer",
        role_description=(
            f"{RETAILER_ROLE} The retailer for this promotion is: {promotion.retailer}."
        ),
        ruleset=ruleset,
        promotion=promotion,
        additional_instructions=RETAILER_INSTRUCTIONS,
    )
    return call_claude_for_verdict(
        agent_name="retailer",
        prompt=prompt,
        api_key=api_key,
        model=model,
    )
