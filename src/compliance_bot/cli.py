"""CLI entry point. `compliance-bot <promo.json> [--output-dir DIR]`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from .graph import run_compliance_check
from .models import Promotion
from .render import render_html


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(
        prog="compliance-bot",
        description="Multi-agent compliance review for CPG promotions.",
    )
    parser.add_argument("promotion_file", help="Path to a Promotion JSON file")
    parser.add_argument("--output-dir", default="./docs", help="Where to write outputs")
    parser.add_argument("--anthropic-key", default=None,
                        help="Anthropic API key (or ANTHROPIC_API_KEY env)")
    args = parser.parse_args(argv)

    promo_path = Path(args.promotion_file)
    if not promo_path.exists():
        print(f"error: {promo_path} not found", file=sys.stderr)
        return 2

    promotion = Promotion(**json.loads(promo_path.read_text(encoding="utf-8")))
    report = run_compliance_check(promotion, anthropic_api_key=args.anthropic_key)

    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    (out_dir / "memo.md").write_text(report.memo, encoding="utf-8")
    (out_dir / "report.html").write_text(render_html(report), encoding="utf-8")

    print(f"final verdict: {report.final_verdict} (confidence {report.confidence:.2f})")
    print(f"outputs: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
