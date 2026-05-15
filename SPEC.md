# cpg-compliance-bot

Multi-agent system that reviews CPG (consumer packaged goods) promotional
proposals against FTC rules, retailer submission policies, and brand
guidelines. Produces a go / no-go / human-review memo with citations.

Built as a weekend project after looking at what Corvera does. Reuses the
multi-agent state-handoff patterns from Markit's creator-scoring stack.

## Problem

A CPG brand manager proposes a promotion: "20% off Pringles at Walmart for
Memorial Day, $1.5M spend, social + display." Before submission, it has to
clear three independent gates:

1. FTC advertising rules (claims, endorsements, pricing transparency)
2. Retailer-specific submission policies (Walmart Connect, Amazon Vendor
   Central, Target Roundel each have their own rules)
3. The brand's own internal guidelines (voice, banned claims, retailer
   exclusivity rules)

Today this is a 4-12 hour back-and-forth between brand, legal, sales, and
retailer ops. Multi-agent compliance review compresses that to seconds
with a structured audit trail.

## Architecture (and how it maps to known patterns)

```
                     Promotion (Pydantic input)
                            │
            ┌───────────────┼───────────────┐
            ▼               ▼               ▼
       FTCAgent       RetailerAgent     BrandAgent     [Parallelization]
            │               │               │
            └───────────────┼───────────────┘
                            ▼
                       Synthesizer                     [Evaluator/Optimizer]
                            │
                            ▼
                  ComplianceReport
              (verdict + findings + memo)
```

The shape maps cleanly to two of Anthropic's five canonical workflow
patterns from "Building Effective AI Agents" (Dec 2024): **Parallelization**
(the three compliance agents fan out independently) feeding into an
**Evaluator/Optimizer** (the Synthesizer evaluates their combined output
and routes to a final verdict).

We deliberately did NOT use:

- **Single-agent with a long prompt holding all three rulesets.** Anthropic
  and others (Towards Data Science's "The Multi-Agent Trap", May 2026) are
  clear: start single-agent, escalate only when complexity demands it.
  This problem clears that bar because the three rulesets are genuinely
  independent (different sources, different retrieval, different
  citation formats) and parallel evaluation cuts latency 3x.
- **Supervisor-worker hierarchy** (one boss agent dispatches to workers).
  AWS's 2026 financial services agentic guidance and most production
  practitioner posts pick supervisor for compliance use cases. We're using
  parallel-with-evaluator instead because the three checks have no causal
  ordering — none of them needs another's output. A supervisor would add
  routing overhead with no quality gain.

This is also why we're NOT using CrewAI (role-based abstractions hide
the audit trail we need for regulated work) or Pydantic AI (its strength
is type-safe single-agent flows; the graph topology fits LangGraph
better). LangGraph is the default for stateful production workflows in
regulated industries — see practitioner consensus across the 2026
framework comparisons.

## State handoff: the differentiating piece

The hardest part of any production multi-agent system is state handoff
when sub-agents return partial, uncertain, or conflicting outputs. The
2026 practitioner literature converges on three failure modes:

1. **Lost state** between agent boundaries
2. **Weak escalation design** (low-confidence outputs routed wrong)
3. **Unclear uncertainty signals** — reviewers can't calibrate scrutiny

This system addresses each:

1. **Typed state schemas, not free-form dicts.** Every value passed
   between agents is a Pydantic model. `AgentVerdict`, `Finding`,
   `Citation`, `ConflictNote` — all locked. This follows the explicit
   recommendation from Skywork's "Best Practices for Multi-Agent
   Orchestration and Reliable Handoffs."
2. **Deterministic routing, not LLM-driven verdict.** The Synthesizer's
   final-verdict decision is a pure function over agent outputs. LLM is
   used only to write the memo. This matches Anthropic's evaluation
   guidance: deterministic rule-based evaluators run before LLM judges,
   and the two tiers are hierarchically structured so a fluent but wrong
   verdict can't override a hard constraint.
3. **Three-state verdicts, not binary.** Every agent can return `pass`,
   `fail`, or `uncertain`. Anthropic's own eval guidance explicitly says
   "give the LLM a way out" — let it return `Unknown` rather than
   forcing a hallucinated answer. Our `uncertain` + `confidence` pair is
   that escape hatch.

Each `AgentVerdict`:

```python
class AgentVerdict(BaseModel):
    agent_name: str
    verdict: Literal["pass", "fail", "uncertain"]
    confidence: float  # 0.0 - 1.0
    findings: list[Finding]
    citations: list[Citation]
    summary: str
```

Each `Finding`:

```python
class Finding(BaseModel):
    severity: Literal["info", "warning", "blocker"]
    rule_id: str             # e.g. "FTC.16CFR255.5"
    message: str
    suggested_fix: str | None
```

### Synthesizer routing rules

Pure-function routing. Tested as a unit, no LLM in the loop:

- All three return `pass` with confidence > 0.85 → **GO**
- Any returns `fail` with confidence > 0.7 AND has a `blocker` finding →
  **NO_GO**
- Mixed signals (any `uncertain`, or pass-but-low-confidence) →
  **HUMAN_REVIEW**, with explicit `ConflictNote`s naming which agents
  disagree and why
- All confidences < 0.5 → **INSUFFICIENT_DATA**, memo requests specific
  additional info

The Synthesizer does NOT try to break ties. The point is to surface
conflicts with their full context to a human reviewer, not pick a
winner. This is the synchronous-approval pattern from production
human-in-the-loop guidance (Galileo's 2026 oversight post, Augment
Code's agent handoff guide).

## Implementation

LangGraph for orchestration. Each agent is a node, Synthesizer is a sink,
input is a structured `Promotion`. Caching keyed by `(promotion_id,
ruleset_version)` so re-runs are nearly free.

LLM choice per node:

- Three compliance agents: **Claude Haiku 4.5**. Cheap, fast, good
  enough for structured retrieval + rule matching.
- Synthesizer memo writer: **Claude Sonnet 4.6**. The verdict routing is
  rule-based, but the memo summary needs to read well to a brand
  manager. Sonnet's worth the extra cost for the final narrative.

This split-by-difficulty is the pattern Anthropic recommends in their
"writing effective tools for AI agents" post: spend more model on the
parts that matter, less on parts that don't.

## Data sources

All public:

- **FTC rules**: 16 CFR Part 255 (endorsements), 16 CFR Part 233
  (pricing), Truth in Advertising business guidance, real enforcement
  cases as concrete citations
- **Retailer policies**: Walmart Connect Open Call, Amazon Vendor
  Central public docs, Target Roundel media kit
- **Brand guidelines**: synthetic example brand book shipped with the
  repo, clearly labeled as fictional. Real public brand books exist
  (Pringles, Coca-Cola, Tide) but using a synthetic avoids trademark
  friction.

Each source lives as a markdown file under `data/`. Agents retrieve at
runtime, not finetuned, not crammed into the system prompt by default.
This decouples policy updates from code changes.

## Outputs

Per promo:

1. `ComplianceReport` JSON (machine-readable audit trail, every agent's
   verdict + confidence + citation chain preserved)
2. Short markdown memo: verdict, top 3 findings, recommended next steps
3. HTML report (dark theme, same aesthetic as pr-audit, shareable link)

Three example promos shipped with the repo:

| File | Expected | Demonstrates |
|---|---|---|
| `promo_1_clean.json` | GO | All three agents pass cleanly |
| `promo_2_conflict.json` | NO_GO | FTC pricing violation + bogus health claim |
| `promo_3_borderline.json` | HUMAN_REVIEW | The state-handoff case |

The borderline case is the demo's centerpiece — FTC returns uncertain
(influencer disclosure clarity), retailer returns pass (Amazon allows
it), brand returns uncertain (under internal review threshold). The
Synthesizer surfaces both conflicts with reasoning, doesn't paper over
either.

## CLI

```bash
compliance-bot examples/promo_1_clean.json
compliance-bot examples/promo_3_borderline.json --output-dir docs/
```

Optional flags: `--no-cache`, `--model`, `--top-rules N` (limit retrieval).

## Testing strategy

Two-tier evaluation, following Arize and Anthropic guidance:

**Deterministic evals (pytest, no LLM calls):**
- Pydantic schema validation on all models
- Synthesizer routing logic (pure function — every routing branch tested)
- Citation format checks (every Finding has a valid `rule_id`)
- State-handoff invariants (e.g., if any agent returns `uncertain`,
  final verdict cannot be `GO`)

**LLM-as-judge evals (offline, against fixed example set):**
- Per-agent: given a promotion + known violation, does the agent flag
  it correctly?
- Synthesizer memo: does the generated memo cite the right findings and
  read coherently?
- Calibration: subjective ratings vs human reference judgments on the
  three example promos

Span-level + trace-level + session-level inspection on every run (the
three layers from Arize's eval guide). Trace is preserved in the
`ComplianceReport`.

Target: ~15 unit tests, 3 integration tests (one per example promo),
1 state-handoff invariant test.

## Cost budget

- Per-promo eval: ~$0.02 (Haiku × 3 agents + Sonnet × 1 synthesizer
  memo)
- Caching makes re-runs free
- 3 example promos + dev iteration: ~$3-5 total

## Stretch goals

1. Real Walmart vendor portal scraping (auth-gated, but the public
   side has enough structure for a demo)
2. Per-retailer eval suite — how the bot handles policy differences
   across Walmart vs Amazon vs Target on the same promotion
3. Streaming UI: each agent's reasoning streams in real time as it
   resolves
4. SAP / NetSuite stub integration to show how this slots into real
   CPG ERP data flows
5. Confidence-decay monitoring: track how confidence propagates across
   the parallel agents and flag runs where overall confidence is
   degrading over time (a known production failure mode flagged in
   Maxim's 2026 reliability writeup)

## Why this is the right artifact for Dirk

He led brand-compliance multi-agent at Google and reported 90%
efficiency gains. Same problem class translated to CPG promo compliance.
The choices here aren't arbitrary — they map to the patterns that ship
in production for regulated work (parallelization + evaluator,
deterministic routing, typed state, three-state verdicts).

The state-handoff routing is the work that separates a real multi-agent
system from a chain of LLM calls. Demo runs in 30 seconds; he can
verify in 2 minutes.

Time budget: ~8 hours implementation, ~$5 in API spend.

## Design references

The architectural choices in this SPEC are explicitly grounded in
public practitioner literature. Specifically:

- [Building Effective AI Agents (Anthropic, Dec 2024)](https://www.anthropic.com/research/building-effective-agents) — the five workflow patterns; our system is Parallelization + Evaluator
- [Demystifying evals for AI agents (Anthropic)](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) — two-tier evals, "give the LLM a way out"
- [Agentic AI in Financial Services (AWS, 2026)](https://aws.amazon.com/blogs/industries/agentic-ai-in-financial-services-choosing-the-right-pattern-for-multi-agent-systems/) — supervisor pattern for regulated work
- [The Multi-Agent Trap (Towards Data Science, May 2026)](https://towardsdatascience.com/the-multi-agent-trap/) — start single-agent unless you have a reason
- [Agent Handoff Patterns (Augment Code, 2026)](https://www.augmentcode.com/guides/agent-handoff-patterns-human-agent-interface) — three failure modes in handoff
- [Best Practices for Multi-Agent Orchestration and Reliable Handoffs (Skywork, 2026)](https://skywork.ai/blog/ai-agent-orchestration-best-practices-handoffs/) — typed schemas, versioned-API handoffs
- [The Agent Harness (MongoDB, May 2026)](https://medium.com/@MongoDB/the-agent-harness-why-the-llm-is-the-smallest-part-of-your-agent-system-bce68414ccfd) — the harness is the binding constraint, not the LLM
- [Definitive Guide to Agentic Frameworks 2026 (Softmax)](https://blog.softmaxdata.com/definitive-guide-to-agentic-frameworks-in-2026-langgraph-crewai-ag2-openai-and-more/) — LangGraph the default for stateful production
