"""Run built-in benchmark suite and emit JSON + HTML replay reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from benchmarks.cases import get_builtin_cases
from flowpilot.adapters import SimulatedPageAdapter
from flowpilot.engine import HybridExecutionEngine
from flowpilot.guardrail import GuardrailPolicy, SafetyGuardrail
from flowpilot.models import ExecutionReport
from flowpilot.reporter import ReportGenerator
from flowpilot.vision_client import MockVisionClient


def run_all_benchmarks(
    output_dir: Path = Path("reports"),
) -> Tuple[Dict[str, Any], Path, Path]:
    reports: List[ExecutionReport] = []

    for case in get_builtin_cases():
        adapter = SimulatedPageAdapter(url=case.page_url, nodes=case.dom_nodes)
        vision = MockVisionClient(grounding_map=case.vision_grounding, simulated_latency_ms=8.0)
        guardrail = SafetyGuardrail(policy=GuardrailPolicy(enabled=True))
        engine = HybridExecutionEngine(
            adapter=adapter,
            vision_client=vision,
            guardrail=guardrail,
        )
        rep = engine.run_workflow(
            case_id=case.case_id,
            case_name=case.case_name,
            steps=case.steps,
        )
        reports.append(rep)

    generator = ReportGenerator()
    summary = generator.summarize(reports)
    json_path = generator.write_json(reports, output_dir / "benchmark_report.json")
    html_path = generator.write_html(reports, output_dir / "benchmark_report.html")
    return summary, json_path, html_path


if __name__ == "__main__":
    summary, json_p, html_p = run_all_benchmarks()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Saved JSON report to: {json_p}")
    print(f"Saved HTML report to: {html_p}")
