"""Single-file HTML report. No CDN. Dark theme default, light fallback."""
from __future__ import annotations

import re
from html import escape

from .models import ComplianceReport


_CSS = """
:root {
  --bg: #0a0a0b; --bg-elev: #131316; --bg-elev-2: #1a1a1f;
  --border: #26262c; --border-strong: #34343c;
  --text: #ededee; --text-dim: #a1a1a8; --text-mute: #6b6b75;
  --accent: #a78bfa;
  --green: #34d399; --green-bg: rgba(52,211,153,.08); --green-border: rgba(52,211,153,.25);
  --blue: #60a5fa; --blue-bg: rgba(96,165,250,.08); --blue-border: rgba(96,165,250,.25);
  --yellow: #fbbf24; --yellow-bg: rgba(251,191,36,.08); --yellow-border: rgba(251,191,36,.25);
  --orange: #fb923c; --orange-bg: rgba(251,146,60,.08); --orange-border: rgba(251,146,60,.25);
  --red: #f87171; --red-bg: rgba(248,113,113,.08); --red-border: rgba(248,113,113,.25);
  --gray: #94949c; --gray-bg: rgba(148,148,156,.08); --gray-border: rgba(148,148,156,.25);
}
@media (prefers-color-scheme: light) {
  :root { --bg:#fafafa; --bg-elev:#fff; --bg-elev-2:#f4f4f5;
    --border:#e4e4e7; --border-strong:#d4d4d8;
    --text:#18181b; --text-dim:#52525b; --text-mute:#71717a; --accent:#7c3aed; }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, system-ui, sans-serif;
  font-size: 15px; line-height: 1.6; color: var(--text); background: var(--bg);
  font-feature-settings: 'cv02', 'cv03', 'cv04', 'cv11';
  -webkit-font-smoothing: antialiased;
}
.mono { font-family: ui-monospace, 'SF Mono', 'JetBrains Mono', Consolas, monospace;
  font-feature-settings: 'liga' 0; }
.container { max-width: 1080px; margin: 0 auto; padding: 56px 24px 96px; }

.hero { margin-bottom: 48px; }
.hero-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .08em;
  text-transform: uppercase; color: var(--accent); margin-bottom: 12px; }
.hero h1 { font-size: 38px; line-height: 1.15; letter-spacing: -.025em;
  font-weight: 700; margin: 0 0 4px; color: var(--text); }
.hero h1 .subtitle { font-weight: 500; color: var(--text-dim); font-size: 28px; }
.hero-meta { display: flex; flex-wrap: wrap; gap: 16px; color: var(--text-mute);
  font-size: 14px; margin-top: 14px; align-items: center; }
.hero-meta span { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 4px; height: 4px; border-radius: 50%; background: var(--text-mute);
  display: inline-block; }

.verdict-hero { display: flex; align-items: center; gap: 20px; margin-top: 28px;
  padding: 24px 28px; background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: 12px; }
.verdict-hero.GO { border-color: var(--green-border); background:
  linear-gradient(180deg, var(--green-bg), var(--bg-elev) 80%); }
.verdict-hero.NO_GO { border-color: var(--red-border); background:
  linear-gradient(180deg, var(--red-bg), var(--bg-elev) 80%); }
.verdict-hero.HUMAN_REVIEW { border-color: var(--yellow-border); background:
  linear-gradient(180deg, var(--yellow-bg), var(--bg-elev) 80%); }
.verdict-hero.INSUFFICIENT_DATA { border-color: var(--gray-border); background:
  linear-gradient(180deg, var(--gray-bg), var(--bg-elev) 80%); }
.verdict-icon { font-family: ui-monospace, Consolas, monospace; font-size: 32px;
  font-weight: 700; }
.verdict-hero.GO .verdict-icon { color: var(--green); }
.verdict-hero.NO_GO .verdict-icon { color: var(--red); }
.verdict-hero.HUMAN_REVIEW .verdict-icon { color: var(--yellow); }
.verdict-hero.INSUFFICIENT_DATA .verdict-icon { color: var(--gray); }
.verdict-text { flex: 1; }
.verdict-name { font-size: 22px; font-weight: 600; letter-spacing: -.01em;
  margin-bottom: 4px; }
.verdict-conf { font-size: 13px; color: var(--text-mute); }

.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
  margin: 32px 0 0; }
.stat { background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: 10px; padding: 18px 20px; }
.stat-label { font-size: 11px; font-weight: 500; color: var(--text-mute);
  letter-spacing: .06em; text-transform: uppercase; margin-bottom: 8px; }
.stat-value { font-size: 24px; font-weight: 600; letter-spacing: -.02em;
  font-family: ui-monospace, Consolas, monospace; line-height: 1; }
.stat-value.pass { color: var(--green); }
.stat-value.fail { color: var(--red); }
.stat-value.uncertain { color: var(--yellow); }
.stat-meta { font-size: 12px; color: var(--text-mute); margin-top: 6px; }

section { margin-top: 56px; }
section h2 { font-size: 22px; letter-spacing: -.015em; font-weight: 600;
  margin: 0 0 4px; display: flex; align-items: baseline; gap: 12px; }
section h2 .count { font-size: 14px; color: var(--text-mute); font-weight: 500;
  font-family: ui-monospace, Consolas, monospace; }
.section-sub { font-size: 14px; color: var(--text-mute); margin: 0 0 20px; }

.cards { display: flex; flex-direction: column; gap: 14px; }
.card { background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: 10px; padding: 22px 24px; transition: border-color .15s; }
.card:hover { border-color: var(--border-strong); }
.card-header { display: flex; justify-content: space-between; align-items: baseline;
  gap: 16px; margin-bottom: 10px; }
.card-title { font-size: 16px; font-weight: 600; letter-spacing: -.005em; flex: 1;
  text-transform: uppercase; letter-spacing: .04em; color: var(--text); }
.card-meta { font-size: 13px; color: var(--text-mute); display: flex; gap: 10px;
  align-items: center; flex-wrap: wrap; }
.card-summary { color: var(--text-dim); font-size: 14px; line-height: 1.6;
  margin: 4px 0 14px; }

.tag { display: inline-block; font-size: 11px; font-weight: 600; padding: 3px 10px;
  border-radius: 16px; letter-spacing: .04em; text-transform: uppercase;
  font-family: 'Inter', -apple-system, sans-serif; }
.tag.pass { background: var(--green-bg); color: var(--green);
  border: 1px solid var(--green-border); }
.tag.fail { background: var(--red-bg); color: var(--red);
  border: 1px solid var(--red-border); }
.tag.uncertain { background: var(--yellow-bg); color: var(--yellow);
  border: 1px solid var(--yellow-border); }

.section-label { font-size: 11px; font-weight: 500; color: var(--text-mute);
  text-transform: uppercase; letter-spacing: .06em; margin: 14px 0 6px; }
.findings { display: flex; flex-direction: column; gap: 6px; }
.finding { font-size: 13px; color: var(--text-dim); line-height: 1.55;
  padding: 10px 14px; border-left: 2px solid var(--border-strong);
  border-radius: 0 6px 6px 0; background: var(--bg-elev-2); }
.finding.blocker { border-left-color: var(--red); background: var(--red-bg); }
.finding.warning { border-left-color: var(--yellow); background: var(--yellow-bg); }
.finding.info { border-left-color: var(--accent); }
.finding-meta { display: inline-block; font-size: 10px; font-weight: 600;
  text-transform: uppercase; letter-spacing: .05em; padding: 2px 7px;
  border-radius: 3px; margin-right: 8px; vertical-align: middle;
  background: rgba(255,255,255,.04); }
.finding-rule { font-family: ui-monospace, Consolas, monospace; font-size: 11px;
  color: var(--text-mute); margin-right: 8px; }
.finding-fix { display: block; margin-top: 6px; font-size: 12px;
  color: var(--text-mute); padding-left: 8px; border-left: 1px solid var(--border); }

.conflict { background: var(--bg-elev); border: 1px solid var(--yellow-border);
  border-left-width: 3px; border-radius: 8px; padding: 16px 20px; margin-bottom: 10px; }
.conflict-between { color: var(--yellow); font-size: 12px; font-weight: 600;
  letter-spacing: .04em; text-transform: uppercase; margin-bottom: 8px; }
.conflict-desc { color: var(--text-dim); font-size: 14px; line-height: 1.6; }
.conflict-routing { color: var(--text-mute); font-size: 12px; margin-top: 8px;
  padding-top: 8px; border-top: 1px solid var(--border); }

.memo { background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: 12px; padding: 32px; font-size: 14.5px; line-height: 1.75;
  color: var(--text-dim); }
.memo h1, .memo h2, .memo h3 { color: var(--text); letter-spacing: -.01em; }
.memo h1 { font-size: 22px; margin: 0 0 8px; }
.memo h2 { font-size: 17px; margin: 24px 0 8px; }
.memo h3 { font-size: 15px; margin: 18px 0 6px; }
.memo p { margin: 0 0 14px; }
.memo strong { color: var(--text); font-weight: 600; }
.memo ul, .memo ol { padding-left: 24px; margin: 0 0 14px; }
.memo li { margin-bottom: 6px; }
.memo hr { border: 0; border-top: 1px solid var(--border); margin: 24px 0; }
.memo code { background: var(--bg-elev-2); padding: 2px 6px; border-radius: 4px;
  font-size: 13px; font-family: ui-monospace, Consolas, monospace; color: var(--text); }

.footer { margin-top: 80px; padding-top: 24px; border-top: 1px solid var(--border);
  font-size: 13px; color: var(--text-mute); display: flex; flex-wrap: wrap;
  gap: 12px 18px; }

@media (max-width: 640px) {
  .container { padding: 32px 16px 64px; }
  .hero h1 { font-size: 28px; }
  .hero h1 .subtitle { font-size: 20px; }
  .stats { grid-template-columns: 1fr; }
}
"""


def _render_memo_html(memo: str) -> str:
    """Lightweight markdown -> HTML for the memo. Headings, bold, lists, hr."""
    lines = memo.split("\n")
    out = []
    in_list = False
    for ln in lines:
        stripped = ln.strip()
        if not stripped:
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append("")
            continue
        if stripped.startswith("# "):
            if in_list:
                out.append("</ul>"); in_list = False
            out.append(f"<h1>{escape(stripped[2:])}</h1>")
        elif stripped.startswith("## "):
            if in_list:
                out.append("</ul>"); in_list = False
            out.append(f"<h2>{escape(stripped[3:])}</h2>")
        elif stripped.startswith("### "):
            if in_list:
                out.append("</ul>"); in_list = False
            out.append(f"<h3>{escape(stripped[4:])}</h3>")
        elif stripped in ("---", "***"):
            if in_list:
                out.append("</ul>"); in_list = False
            out.append("<hr>")
        elif stripped.startswith("- ") or stripped.startswith("* "):
            if not in_list:
                out.append("<ul>"); in_list = True
            content = stripped[2:]
            content = _inline_md(content)
            out.append(f"<li>{content}</li>")
        else:
            if in_list:
                out.append("</ul>"); in_list = False
            out.append(f"<p>{_inline_md(stripped)}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def _inline_md(s: str) -> str:
    """Inline markdown: **bold**, `code`. Escape everything else."""
    parts = re.split(r"(\*\*[^\*]+\*\*|`[^`]+`)", s)
    rendered = []
    for p in parts:
        if p.startswith("**") and p.endswith("**"):
            rendered.append(f"<strong>{escape(p[2:-2])}</strong>")
        elif p.startswith("`") and p.endswith("`"):
            rendered.append(f"<code>{escape(p[1:-1])}</code>")
        else:
            rendered.append(escape(p))
    return "".join(rendered)


def render_html(report: ComplianceReport) -> str:
    """Render the compliance report as a single-file HTML page."""
    verdict_icon = {
        "GO": "GO",
        "NO_GO": "NO_GO",
        "HUMAN_REVIEW": "HOLD",
        "INSUFFICIENT_DATA": "INFO",
    }.get(report.final_verdict, "?")
    verdict_text = report.final_verdict.replace("_", " ")

    # Header / hero
    body = [
        '<div class="hero">',
        '<div class="hero-eyebrow">CPG Compliance Review</div>',
        f'<h1>{escape(report.promotion_id)}</h1>',
        '<div class="hero-meta">',
        f'<span class="mono">{len(report.agent_verdicts)} agents</span>'
        '<span class="dot"></span>'
        f'<span><span class="mono">{report.latency_seconds:.1f}s</span> latency</span>'
        '<span class="dot"></span>'
        f'<span><span class="mono">{report.confidence:.2f}</span> avg confidence</span>',
        '</div>',
        f'<div class="verdict-hero {report.final_verdict}">',
        f'<div class="verdict-icon mono">{verdict_icon}</div>',
        '<div class="verdict-text">',
        f'<div class="verdict-name">{escape(verdict_text)}</div>',
        f'<div class="verdict-conf">Overall confidence: {report.confidence:.2f}</div>',
        '</div>',
        '</div>',
        '</div>',
    ]

    # Stats row (per-agent verdict chips)
    body.append('<div class="stats">')
    for v in report.agent_verdicts:
        body.append(
            f'<div class="stat">'
            f'<div class="stat-label">{escape(v.agent_name)}</div>'
            f'<div class="stat-value {v.verdict}">{escape(v.verdict)}</div>'
            f'<div class="stat-meta">confidence {v.confidence:.2f}'
            f' &middot; {len(v.findings)} finding{"" if len(v.findings)==1 else "s"}</div>'
            f'</div>'
        )
    body.append('</div>')

    # Memo (lifted near the top so it's the second thing the reader sees)
    body.append('<section><h2>Memo</h2>')
    body.append('<p class="section-sub">Generated by Claude Sonnet from the structured findings.</p>')
    body.append(f'<div class="memo">{_render_memo_html(report.memo)}</div>')
    body.append('</section>')

    # Conflicts
    if report.conflicts:
        body.append(
            f'<section><h2>Conflicts <span class="count">{len(report.conflicts)}</span></h2>'
            '<p class="section-sub">State-handoff routing surfaced these for human review.</p>'
        )
        for c in report.conflicts:
            body.append(
                f'<div class="conflict">'
                f'<div class="conflict-between">between {escape(", ".join(c.between))}</div>'
                f'<div class="conflict-desc">{escape(c.description)}</div>'
                f'<div class="conflict-routing">Routing: {escape(c.routing_decision)}</div>'
                f'</div>'
            )
        body.append('</section>')

    # Agent cards (with full findings)
    body.append('<section><h2>Agent verdicts</h2>')
    body.append('<p class="section-sub">Each agent reasoned independently against its own ruleset.</p>')
    body.append('<div class="cards">')
    for v in report.agent_verdicts:
        findings_html = ""
        for f in v.findings:
            fix = (f'<span class="finding-fix">Suggested fix: {escape(f.suggested_fix)}</span>'
                   if f.suggested_fix else "")
            findings_html += (
                f'<div class="finding {f.severity}">'
                f'<span class="finding-meta">{f.severity}</span>'
                f'<span class="finding-rule mono">{escape(f.rule_id)}</span>'
                f'{escape(f.message)}{fix}'
                f'</div>'
            )
        body.append(
            f'<div class="card">'
            f'<div class="card-header">'
            f'<div class="card-title">{escape(v.agent_name)}</div>'
            f'<div class="card-meta">'
            f'<span class="tag {v.verdict}">{escape(v.verdict)}</span>'
            f'<span class="mono">conf {v.confidence:.2f}</span>'
            f'</div>'
            f'</div>'
            f'<p class="card-summary">{escape(v.summary)}</p>'
            + (f'<div class="section-label">Findings ({len(v.findings)})</div>'
               f'<div class="findings">{findings_html}</div>' if v.findings else '')
            + '</div>'
        )
    body.append('</div></section>')

    # Footer
    body.append(
        '<div class="footer">'
        '<span>Generated by <code>cpg-compliance-bot</code></span>'
        '<span class="dot"></span>'
        '<span>Multi-agent compliance review for CPG promotions</span>'
        '<span class="dot"></span>'
        '<span>LangGraph orchestration, Claude Haiku per agent, Claude Sonnet for memo</span>'
        '</div>'
    )

    return (
        '<!DOCTYPE html><html lang="en"><head>'
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="dark light">'
        f'<title>Compliance Review &middot; {escape(report.promotion_id)}</title>'
        f'<style>{_CSS}</style>'
        '</head><body><div class="container">'
        + "".join(body) +
        '</div></body></html>'
    )
