"""LangGraph orchestration.

Topology: three compliance agents run in parallel, results fan into the
synthesizer. Uses LangGraph's built-in concurrency via parallel edges
from START to each agent node, then converges at the synthesizer node.
"""
from __future__ import annotations

import time
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .agents.brand_agent import review_brand
from .agents.ftc_agent import review_ftc
from .agents.retailer_agent import review_retailer
from .agents.synthesizer import synthesize
from .models import AgentVerdict, ComplianceReport, Promotion


class _State(TypedDict, total=False):
    """Shared state across the graph. Each agent writes its own slot."""
    promotion: Promotion
    api_key: str | None
    ftc_verdict: AgentVerdict
    retailer_verdict: AgentVerdict
    brand_verdict: AgentVerdict
    report: ComplianceReport
    start_time: float


def _ftc_node(state: _State) -> dict:
    return {"ftc_verdict": review_ftc(state["promotion"], api_key=state.get("api_key"))}


def _retailer_node(state: _State) -> dict:
    return {"retailer_verdict": review_retailer(state["promotion"], api_key=state.get("api_key"))}


def _brand_node(state: _State) -> dict:
    return {"brand_verdict": review_brand(state["promotion"], api_key=state.get("api_key"))}


def _synthesizer_node(state: _State) -> dict:
    verdicts = [
        state["ftc_verdict"],
        state["retailer_verdict"],
        state["brand_verdict"],
    ]
    latency = time.time() - state.get("start_time", time.time())
    report = synthesize(
        state["promotion"].promotion_id,
        verdicts,
        api_key=state.get("api_key"),
        latency_seconds=latency,
    )
    return {"report": report}


def build_graph():
    """Construct the compiled LangGraph."""
    g = StateGraph(_State)
    g.add_node("ftc", _ftc_node)
    g.add_node("retailer", _retailer_node)
    g.add_node("brand", _brand_node)
    g.add_node("synthesizer", _synthesizer_node)

    # Fan-out: three parallel branches from START
    g.add_edge(START, "ftc")
    g.add_edge(START, "retailer")
    g.add_edge(START, "brand")

    # Fan-in: all three feed into synthesizer
    g.add_edge("ftc", "synthesizer")
    g.add_edge("retailer", "synthesizer")
    g.add_edge("brand", "synthesizer")

    g.add_edge("synthesizer", END)
    return g.compile()


def run_compliance_check(
    promotion: Promotion,
    *,
    anthropic_api_key: str | None = None,
) -> ComplianceReport:
    """Run the full compliance pipeline on a single promotion.

    Builds the LangGraph once, invokes it with the promotion + API key,
    and returns the synthesized ComplianceReport. Use this as the public
    entry point; the per-node functions are implementation detail.
    """
    graph = build_graph()
    result = graph.invoke({
        "promotion": promotion,
        "api_key": anthropic_api_key,
        "start_time": time.time(),
    })
    return result["report"]
