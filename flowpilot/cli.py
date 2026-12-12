"""Command-line interface for FlowPilot Hybrid Engine."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmarks.run_benchmarks import run_all_benchmarks


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="flowpilot",
        description="FlowPilot Hybrid Engine (DOM-First + Vision-Fallback + Safety Guardrail)",
    )
    sub = parser.add_subparsers(dest="command")
    bench = sub.add_parser("benchmark", help="Run built-in reproducible benchmark cases")
    bench.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports"),
        help="Directory to write JSON and HTML replay reports",
    )

    args = parser.parse_args()
    if args.command == "benchmark" or args.command is None:
        out_dir = getattr(args, "output_dir", Path("reports"))
        summary, json_path, html_path = run_all_benchmarks(output_dir=out_dir)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        print(f"\nJSON report: {json_path}")
        print(f"HTML report: {html_path}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
