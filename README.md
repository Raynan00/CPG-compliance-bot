# cpg-compliance-bot

Multi-agent compliance review for CPG promotional proposals. Three
specialist agents (FTC, retailer, brand) reason in parallel against
their own rulesets, then a deterministic synthesizer routes their
verdicts into one of four outcomes — **GO**, **NO_GO**, **HUMAN_REVIEW**,
or **INSUFFICIENT_DATA** — with named conflicts surfaced for human
review when the agents disagree.

Built on LangGraph + Pydantic. Designed around the state-handoff
failure modes that surface in production multi-agent systems: lost
state, weak escalation paths, opaque uncertainty signals.

```mermaid
flowchart LR
    P[Promotion JSON] --> FTC[FTC agent]
    P --> RET[Retailer agent]
    P --> BRAND[Brand agent]
    FTC --> SYN[Synthesizer<br/>deterministic routing]
    RET --> SYN
    BRAND --> SYN
    SYN --> R[ComplianceReport<br/>GO / NO_GO / HUMAN_REVIEW / INSUFFICIENT_DATA]
```

## Why this exists

A CPG brand manager submits a promo today. Three independent gates
have to clear before it ships — FTC advertising rules, the retailer's
own ad policies (Walmart Connect / Amazon / Target), and the brand's
internal guidelines. The back-and-forth is hours of email and Slack
across legal, comms, and the retail team. This compresses it to
seconds with a structured audit trail every reviewer can read.

The interesting design choice isn't running three agents in parallel —
that's the easy part. It's the synthesizer: **routing is deterministic,
the LLM is only used to draft the memo**. That split lets the system
give crisp, auditable verdicts while still producing prose that reads
well.

## Quick start

```bash
pip install -e .
export ANTHROPIC_API_KEY=sk-ant-...
compliance-bot examples/promo_1_clean.json --output-dir docs/promo_1/
```

Outputs land in `docs/<name>/` (served via GitHub Pages):

- `report.json` — full structured audit trail
- `memo.md` — short maintainer-readable summary
- `report.html` — single-file shareable view

## Example outcomes

Three example promos in `examples/` exercise the routing paths:

| Promo | Verdict | Demonstrates |
|---|---|---|
| `promo_1_clean.json` | `GO` | All three agents pass with high confidence |
| `promo_2_conflict.json` | `NO_GO` | FTC blocker on was/now pricing without bona-fide prior price |
| `promo_3_borderline.json` | `HUMAN_REVIEW` | Mixed signals: one agent uncertain, two pass — the state-handoff case |

`promo_3` is the demo centerpiece: it shows how the synthesizer surfaces
*which* agents disagreed and *why*, instead of either auto-passing on a
majority vote or burying the conflict in prose.

## Architecture

See [`SPEC.md`](./SPEC.md) for the full design and citations to the
production-multi-agent literature. The short version:

- **Per-agent output** is structured (`AgentVerdict`): a three-state
  `verdict` (`pass` / `fail` / `uncertain`), a `confidence` float,
  findings with severity (`info` / `warning` / `blocker`), and
  citations to the rule the agent matched against.
- **Synthesizer routing** is a pure function (no LLM): all-pass-high-conf
  → `GO`, blocker-with-confidence → `NO_GO`, all-low-confidence →
  `INSUFFICIENT_DATA`, anything else → `HUMAN_REVIEW` with named
  `ConflictNote`s naming the specific disagreement.
- **Memo writing** is the only LLM step in the synthesizer — Sonnet
  drafts the human-readable markdown from the structured findings. A
  deterministic fallback runs if no API key is set, so tests pass
  offline.

The rulesets live in `data/*.md` (FTC excerpts, retailer policies, an
example brand book). They're loaded at runtime so policy changes don't
require code changes.

## Project layout

```
src/compliance_bot/
  models.py           # Pydantic contracts (Promotion, AgentVerdict, etc.)
  graph.py            # LangGraph fan-out / fan-in topology
  cli.py              # `compliance-bot` entry point
  render.py           # Single-file HTML report
  agents/
    _common.py        # Shared prompt + call_claude_for_verdict
    ftc_agent.py      # 16 CFR 233 / 255, health-claim substantiation
    retailer_agent.py # Walmart / Amazon / Target policy routing
    brand_agent.py    # Brand voice, banned claims, exclusivity windows
    synthesizer.py    # Deterministic routing + memo drafting
tests/                # 17 tests; routing tests have zero LLM dependency
data/                 # Rulesets the agents retrieve at runtime
examples/             # Three promos, one per routing path
```

## Tests

```bash
pytest -q
```

17 tests. The routing logic is covered by pure-function tests on
`synthesizer._route`. The graph tests mock the three review functions
so the fan-out / fan-in wiring is exercised without burning API spend.

## License

MIT.
