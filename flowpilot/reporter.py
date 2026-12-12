"""JSON and standalone HTML execution replay & benchmark report generator."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List

from flowpilot.models import ExecutionReport


class ReportGenerator:
    """Builds machine-readable JSON and visual HTML replay reports."""

    @staticmethod
    def summarize(reports: List[ExecutionReport]) -> Dict[str, Any]:
        total_steps = sum(r.total_steps for r in reports)
        succeeded = sum(r.succeeded_steps for r in reports)
        blocked = sum(r.blocked_steps for r in reports)
        dom_hits = sum(r.dom_hits for r in reports)
        vision_fallbacks = sum(r.vision_fallbacks for r in reports)
        total_latency = sum(r.total_latency_ms for r in reports)
        total_tokens = sum(r.total_vision_tokens for r in reports)
        saved_tokens = sum(r.estimated_saved_tokens for r in reports)
        total_baseline = total_tokens + saved_tokens
        routed = dom_hits + vision_fallbacks
        return {
            "total_cases": len(reports),
            "total_steps": total_steps,
            "succeeded_steps": succeeded,
            "blocked_steps": blocked,
            "dom_hits": dom_hits,
            "vision_fallbacks": vision_fallbacks,
            "dom_hit_rate": round(dom_hits / routed, 4) if routed else 0.0,
            "step_success_rate": round(succeeded / total_steps, 4) if total_steps else 0.0,
            "total_latency_ms": round(total_latency, 3),
            "avg_step_latency_ms": round(total_latency / total_steps, 3) if total_steps else 0.0,
            "total_vision_tokens": total_tokens,
            "estimated_saved_tokens": saved_tokens,
            "token_saving_rate": round(saved_tokens / total_baseline, 4) if total_baseline else 0.0,
        }

    def write_json(self, reports: List[ExecutionReport], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "engine": "FlowPilot Hybrid Engine",
            "summary": self.summarize(reports),
            "cases": [r.to_dict() for r in reports],
        }
        output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def render_html(self, reports: List[ExecutionReport]) -> str:
        s = self.summarize(reports)
        case_blocks: List[str] = []
        for rep in reports:
            rows = []
            for st in rep.steps:
                badge_cls = {
                    "dom": "badge-dom",
                    "vision": "badge-vision",
                    "blocked": "badge-blocked",
                    "direct": "badge-direct",
                }.get(st.channel.value, "badge-direct")
                status_txt = "PASS" if st.success else ("BLOCKED" if st.guardrail_triggered else "FAIL")
                status_cls = "ok" if st.success else ("warn" if st.guardrail_triggered else "err")
                detail = st.selector or (f"({st.point[0]:.0f}, {st.point[1]:.0f})" if st.point else "-")
                note = st.fallback_reason or st.error or "-"
                if st.guardrail_request:
                    rules = ", ".join(st.guardrail_request.get("matched_rules", []))
                    note = f"Guardrail [{st.guardrail_request.get('risk_level')}]: {rules}"
                rows.append(
                    f"<tr>"
                    f"<td><code>{html.escape(st.step_id)}</code></td>"
                    f"<td>{html.escape(st.action)}</td>"
                    f"<td>{html.escape(st.target_query)}</td>"
                    f"<td><span class='badge {badge_cls}'>{html.escape(st.channel.value.upper())}</span></td>"
                    f"<td><span class='status {status_cls}'>{status_txt}</span></td>"
                    f"<td>{st.latency_ms:.2f} ms</td>"
                    f"<td>{st.vision_tokens}</td>"
                    f"<td><code>{html.escape(detail)}</code></td>"
                    f"<td class='note'>{html.escape(note)}</td>"
                    f"</tr>"
                )
            case_blocks.append(
                f"<section class='card'>"
                f"<h2>{html.escape(rep.case_id)} · {html.escape(rep.case_name)}</h2>"
                f"<p class='meta'>URL: <code>{html.escape(rep.page_url)}</code> | "
                f"DOM Hits: <b>{rep.dom_hits}</b> | Vision Fallbacks: <b>{rep.vision_fallbacks}</b> | "
                f"Guardrail Blocks: <b>{rep.blocked_steps}</b> | "
                f"Total Latency: <b>{rep.total_latency_ms:.2f} ms</b></p>"
                f"<table><thead><tr>"
                f"<th>Step</th><th>Action</th><th>Target</th><th>Route</th>"
                f"<th>Status</th><th>Latency</th><th>VL Tokens</th><th>Locator</th><th>Notes</th>"
                f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
                f"</section>"
            )

        return (
            "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
            "<title>FlowPilot Hybrid Engine - Execution Replay Report</title>"
            "<style>"
            "body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:24px;}"
            "h1{margin:0 0 8px;font-size:24px;} .sub{color:#94a3b8;margin:0 0 20px;}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:24px;}"
            ".kpi{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:14px;}"
            ".kpi .v{font-size:22px;font-weight:700;color:#38bdf8;} .kpi .k{font-size:12px;color:#94a3b8;margin-top:4px;}"
            ".card{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:18px;margin-bottom:18px;}"
            ".card h2{margin:0 0 6px;font-size:17px;} .meta{color:#94a3b8;font-size:13px;margin:0 0 12px;}"
            "table{width:100%;border-collapse:collapse;font-size:13px;}"
            "th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #334155;}"
            "th{color:#94a3b8;font-weight:600;} code{background:#0f172a;padding:2px 5px;border-radius:4px;font-size:12px;}"
            ".badge{padding:2px 7px;border-radius:999px;font-size:11px;font-weight:700;}"
            ".badge-dom{background:#065f46;color:#6ee7b7;} .badge-vision{background:#1e3a8a;color:#93c5fd;}"
            ".badge-blocked{background:#7f1d1d;color:#fca5a5;} .badge-direct{background:#334155;color:#cbd5e1;}"
            ".status.ok{color:#4ade80;font-weight:700;} .status.warn{color:#fbbf24;font-weight:700;} .status.err{color:#f87171;font-weight:700;}"
            ".note{color:#cbd5e1;max-width:260px;}"
            "</style></head><body>"
            "<h1>FlowPilot Hybrid Engine · 端到端回放与评测报告</h1>"
            "<p class='sub'>DOM-First + Vision-Fallback 混合路由引擎 | 魔搭 AI 公开赛 2027 课题 5.2</p>"
            "<div class='grid'>"
            f"<div class='kpi'><div class='v'>{s['total_cases']}</div><div class='k'>评测用例数</div></div>"
            f"<div class='kpi'><div class='v'>{s['dom_hit_rate']*100:.1f}%</div><div class='k'>DOM 直达命中率</div></div>"
            f"<div class='kpi'><div class='v'>{s['token_saving_rate']*100:.1f}%</div><div class='k'>视觉 Token 节省率</div></div>"
            f"<div class='kpi'><div class='v'>{s['avg_step_latency_ms']:.2f} ms</div><div class='k'>平均单步耗时</div></div>"
            f"<div class='kpi'><div class='v'>{s['blocked_steps']}</div><div class='k'>高危安全拦截次数</div></div>"
            "</div>"
            f"{''.join(case_blocks)}"
            "</body></html>"
        )

    def write_html(self, reports: List[ExecutionReport], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(self.render_html(reports), encoding="utf-8")
        return output_path
