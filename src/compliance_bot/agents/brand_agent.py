"""Brand-internal compliance agent.

Reviews the promotion against the brand's own guidelines (voice, banned
claims, retailer-exclusivity windows, internal review thresholds). The
agent loads `brand_<slug>.md` if it exists, else falls back to
`brand_example.md` so demo runs work without a real brand book.
"""
from __future__ import annotations

from ..models import AgentVerdict, Promotion
from ._common import (
    DEFAULT_AGENT_MODEL,
    build_agent_prompt,
    call_claude_for_verdict,
    load_ruleset,
)

BRAND_ROLE = (
    "You enforce internal brand guidelines for a CPG company. You check "
    "voice, banned claims, retailer exclusivity, and review thresholds."
)

BRAND_INSTRUCTIONS = (
    "Check: tone vs brand voice rules, banned claims, retailer-exclusivity "
    "windows, budget vs review thresholds, influencer rules if any."
)


def review_brand(
    promotion: Promotion,
    *,
    api_key: str | None = None,
    model: str = DEFAULT_AGENT_MODEL,
) -> AgentVerdict:
    """Review the promotion against the brand's internal guidelines.

    Looks up `brand_<slug>.md` first; falls back to `brand_example.md`.
    """
    brand_slug = promotion.brand.lower().replace(" ", "_")
    ruleset = load_ruleset(f"brand_{brand_slug}.md") or load_ruleset("brand_example.md")
    if not ruleset:
        return AgentVerdict(
            agent_name="brand",
            verdict="uncertain",
            confidence=0.2,
            summary="No brand guideline data on file",
        )
    prompt = build_agent_prompt(
        agent_name="brand",
        role_description=BRAND_ROLE,
        ruleset=ruleset,
        promotion=promotion,
        additional_instructions=BRAND_INSTRUCTIONS,
    )
    return call_claude_for_verdict(
        agent_name="brand",
        prompt=prompt,
        api_key=api_key,
        model=model,
    )
