"""Shared helpers for the compliance agents.

All three agents (FTC, retailer, brand) follow the same shape:
1. Load a ruleset markdown file
2. Build a structured-output prompt around the rules + the promotion
3. Call Claude with a JSON response constraint
4. Parse the response into an AgentVerdict, validate, return

Factored here so the per-agent files stay short.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ..models import AgentVerdict, Citation, Finding, Promotion

# Repo root: src/compliance_bot/agents/_common.py -> repo root is 4 up
REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIR = REPO_ROOT / "data"

# Default per-agent model. Haiku is cost-efficient enough for narrow
# structured-output review; the synthesizer overrides to Sonnet for the
# memo. Override at the call site if you want to A/B another model.
DEFAULT_AGENT_MODEL = "claude-haiku-4-5-20251001"

# Output limits we apply to LLM responses defensively.
MAX_FINDINGS_PER_AGENT = 6
MAX_CITATIONS_PER_AGENT = 6
MAX_SUMMARY_CHARS = 500
MAX_RESPONSE_TOKENS = 1500


def load_ruleset(filename: str) -> str:
    """Load a rules markdown file. Empty string if missing (agent treats
    that as 'no ruleset available' and returns uncertain)."""
    path = DATA_DIR / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def build_agent_prompt(
    *,
    agent_name: str,
    role_description: str,
    ruleset: str,
    promotion: Promotion,
    additional_instructions: str = "",
) -> str:
    """Construct the structured-output prompt sent to Claude."""
    promo_block = json.dumps(promotion.model_dump(mode="json"), indent=2, default=str)
    return f"""You are the {agent_name} compliance reviewer for a CPG company.

{role_description}

## Ruleset

{ruleset if ruleset else "(no ruleset available; treat this run as uncertain)"}

## Promotion under review

```json
{promo_block}
```

## Your task

Review the promotion against the rules above. Surface specific findings,
not vague concerns. Cite the rule_id you're matching against.

{additional_instructions}

## Output format

Respond with ONLY a JSON object matching this schema. No prose around it.

```json
{{
  "verdict": "pass" | "fail" | "uncertain",
  "confidence": <float 0.0 to 1.0>,
  "summary": "<one sentence for the maintainer memo>",
  "findings": [
    {{
      "severity": "info" | "warning" | "blocker",
      "rule_id": "<the rule id you matched, e.g. FTC.16CFR255.5>",
      "message": "<specific issue>",
      "suggested_fix": "<optional, one sentence>"
    }}
  ],
  "citations": [
    {{
      "source": "<rule id or doc name>",
      "excerpt": "<short excerpt from the ruleset that supports the finding>"
    }}
  ]
}}
```

Rules:
- If you cannot determine compliance with high confidence, return
  verdict="uncertain" with confidence below 0.7. Don't fabricate.
- severity="blocker" is reserved for clear-cut violations of an
  explicit rule. Use "warning" for ambiguous cases.
- Always populate citations when you flag a finding.
- Maximum 6 findings; pick the most important.
"""


def call_claude_for_verdict(
    *,
    agent_name: str,
    prompt: str,
    api_key: str | None = None,
    model: str = DEFAULT_AGENT_MODEL,
) -> AgentVerdict:
    """Call Claude with the prompt, parse output into AgentVerdict.

    Returns an AgentVerdict with `error` populated if the call or parse
    failed; the synthesizer treats errored verdicts as low-confidence
    uncertain (excludes them from the GO quorum).
    """
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return AgentVerdict(
            agent_name=agent_name, verdict="uncertain", confidence=0.0,
            summary="LLM review skipped: no ANTHROPIC_API_KEY",
            error="no_api_key",
        )

    try:
        from anthropic import Anthropic
    except ImportError:
        return AgentVerdict(
            agent_name=agent_name, verdict="uncertain", confidence=0.0,
            summary="anthropic SDK not installed",
            error="anthropic_not_installed",
        )

    try:
        client = Anthropic(api_key=key)
        resp = client.messages.create(
            model=model,
            max_tokens=MAX_RESPONSE_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(b.text for b in resp.content if hasattr(b, "text"))
        data = _parse_verdict_json(text)
        return AgentVerdict(
            agent_name=agent_name,
            verdict=data.get("verdict", "uncertain"),
            confidence=float(data.get("confidence", 0.5)),
            summary=data.get("summary", "")[:MAX_SUMMARY_CHARS],
            findings=[Finding(**f) for f in (data.get("findings") or [])[:MAX_FINDINGS_PER_AGENT]],
            citations=[Citation(**c) for c in (data.get("citations") or [])[:MAX_CITATIONS_PER_AGENT]],
        )
    except Exception as e:
        return AgentVerdict(
            agent_name=agent_name, verdict="uncertain", confidence=0.0,
            summary=f"agent call failed: {type(e).__name__}",
            error=f"{type(e).__name__}: {str(e)[:200]}",
        )


def _parse_verdict_json(text: str) -> dict:
    """Extract the JSON object from Claude's response, stripping fences."""
    text = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("no JSON object found in LLM response")
    return json.loads(text[start : end + 1])
