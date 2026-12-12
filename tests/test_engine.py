import unittest

from flowpilot.adapters import DesktopBridgeAdapter, SimulatedPageAdapter
from flowpilot.engine import HybridExecutionEngine
from flowpilot.guardrail import GuardrailPolicy, SafetyGuardrail
from flowpilot.models import (
    ActionStep,
    ActionType,
    BoundingBox,
    ConfirmationDecision,
    DOMNode,
    RouteChannel,
)
from flowpilot.vision_client import MockVisionClient


class TestHybridExecutionEngine(unittest.TestCase):
    def test_dom_first_and_vision_fallback_routing(self) -> None:
        adapter = SimulatedPageAdapter(
            url="https://app.local/board",
            nodes=[
                DOMNode(
                    node_id="export",
                    tag="button",
                    role="button",
                    text="导出图片",
                    css_selector="#export-btn",
                    bbox=BoundingBox(900, 20, 100, 36),
                ),
                DOMNode(
                    node_id="canvas",
                    tag="canvas",
                    css_selector="#main-canvas",
                    is_canvas=True,
                ),
            ],
        )
        vision = MockVisionClient(
            grounding_map={"画布红色节点": (420.0, 310.0)},
            simulated_latency_ms=0.0,
        )
        engine = HybridExecutionEngine(adapter=adapter, vision_client=vision)

        report = engine.run_workflow(
            case_id="T-01",
            case_name="Hybrid Route Test",
            steps=[
                ActionStep("s1", ActionType.CLICK, "导出图片"),
                ActionStep("s2", ActionType.CLICK, "画布红色节点"),
            ],
        )
        self.assertEqual(report.dom_hits, 1)
        self.assertEqual(report.vision_fallbacks, 1)
        self.assertEqual(vision.calls, 1)
        self.assertEqual(report.steps[0].channel, RouteChannel.DOM)
        self.assertEqual(report.steps[0].vision_tokens, 0)
        self.assertEqual(report.steps[1].channel, RouteChannel.VISION)
        self.assertEqual(report.steps[1].point, (420.0, 310.0))
        self.assertGreater(report.estimated_saved_tokens, 0)

    def test_guardrail_blocks_delete_without_human_approval(self) -> None:
        adapter = DesktopBridgeAdapter(
            app_name="FileManager",
            ax_nodes=[
                DOMNode(
                    node_id="del_btn",
                    tag="button",
                    role="button",
                    text="删除全部文件",
                    css_selector="#del-all",
                )
            ],
        )
        engine = HybridExecutionEngine(
            adapter=adapter,
            guardrail=SafetyGuardrail(policy=GuardrailPolicy(enabled=True)),
        )
        res = engine.execute_step(ActionStep("s1", ActionType.CLICK, "删除全部文件"))
        self.assertFalse(res.success)
        self.assertEqual(res.channel, RouteChannel.BLOCKED)
        self.assertTrue(res.guardrail_triggered)
        self.assertEqual(len(adapter.action_history), 0)

    def test_guardrail_executes_when_hook_approves(self) -> None:
        adapter = SimulatedPageAdapter(
            nodes=[
                DOMNode(
                    node_id="submit_btn",
                    tag="button",
                    text="提交审批",
                    css_selector="#submit-btn",
                )
            ]
        )
        guard = SafetyGuardrail(
            confirmation_hook=lambda req: ConfirmationDecision(approved=True, reviewer="lead")
        )
        engine = HybridExecutionEngine(adapter=adapter, guardrail=guard)
        res = engine.execute_step(ActionStep("s1", ActionType.SUBMIT, "提交审批"))
        self.assertTrue(res.success)
        self.assertTrue(res.guardrail_triggered)
        self.assertTrue(res.guardrail_approved)
        self.assertEqual(len(adapter.action_history), 1)


if __name__ == "__main__":
    unittest.main()
