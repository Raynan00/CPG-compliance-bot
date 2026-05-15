"""Pydantic data models. The shape of every input/output in the pipeline.

If you change something here, expect to update at least one agent and one
test. These are the contracts agents talk through.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

# ---------- Inputs ----------

Channel = Literal["display", "social", "video", "search", "in_store", "email", "ctv"]
Retailer = Literal["walmart", "amazon", "target", "kroger", "costco", "other"]
Verdict = Literal["pass", "fail", "uncertain"]
FinalVerdict = Literal["GO", "NO_GO", "HUMAN_REVIEW", "INSUFFICIENT_DATA"]
Severity = Literal["info", "warning", "blocker"]


class Promotion(BaseModel):
    """A proposed CPG promotion to evaluate."""

    promotion_id: str
    brand: str                       # e.g. "Pringles"
    parent_company: str = ""         # e.g. "Kellanova"
    product_skus: list[str] = Field(default_factory=list)
    retailer: Retailer
    discount_pct: float | None = None
    discount_amount_usd: float | None = None
    start_date: date
    end_date: date
    budget_usd: float
    channels: list[Channel]
    creative_copy: str                # the actual ad copy that will run
    landing_url: str | None = None
    notes: str = ""


# ---------- Per-agent output ----------

class Citation(BaseModel):
    """Source attribution for a finding."""

    source: str        # e.g. "FTC.16CFR255.5" or "Walmart Connect Guidelines v3.2"
    excerpt: str       # the relevant snippet
    url: str | None = None


class Finding(BaseModel):
    """One specific issue an agent surfaced."""

    severity: Severity
    rule_id: str
    message: str
    suggested_fix: str | None = None


class AgentVerdict(BaseModel):
    """Structured output every compliance agent returns."""

    agent_name: str    # "ftc" | "retailer" | "brand"
    verdict: Verdict
    confidence: float = Field(ge=0.0, le=1.0)
    findings: list[Finding] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    summary: str       # one sentence for the synthesis memo
    error: str | None = None  # populated if the agent itself failed


# ---------- Synthesis output ----------

class ConflictNote(BaseModel):
    """When agents disagree, this captures the conflict for the memo."""

    between: list[str]   # e.g. ["ftc", "brand"]
    description: str
    routing_decision: str  # e.g. "escalate to legal review"


class ComplianceReport(BaseModel):
    """Final output of the pipeline."""

    promotion_id: str
    final_verdict: FinalVerdict
    confidence: float
    agent_verdicts: list[AgentVerdict]
    conflicts: list[ConflictNote] = Field(default_factory=list)
    memo: str          # human-readable markdown summary
    cost_usd: float = 0.0
    latency_seconds: float = 0.0
