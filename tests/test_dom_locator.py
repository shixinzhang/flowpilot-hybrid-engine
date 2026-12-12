import unittest

from flowpilot.dom_locator import DOMLocator
from flowpilot.models import ActionStep, ActionType, BoundingBox, DOMNode, RouteChannel


class TestDOMLocator(unittest.TestCase):
    def setUp(self) -> None:
        self.locator = DOMLocator(min_confidence=0.65)
        self.nodes = [
            DOMNode(
                node_id="btn_cart",
                tag="button",
                role="button",
                text="加入购物车",
                css_selector="#add-cart",
                bbox=BoundingBox(100, 200, 120, 40),
            ),
            DOMNode(
                node_id="canvas_main",
                tag="canvas",
                role="img",
                css_selector="#canvas",
                is_canvas=True,
                bbox=BoundingBox(0, 0, 800, 600),
            ),
            DOMNode(
                node_id="hidden_btn",
                tag="button",
                text="隐藏按钮",
                css_selector="#hidden",
                visible=False,
            ),
        ]

    def test_exact_dom_match_zero_vision_tokens(self) -> None:
        step = ActionStep("s1", ActionType.CLICK, "加入购物车", role_hint="button")
        res = self.locator.locate(step, self.nodes)
        self.assertTrue(res.found)
        self.assertEqual(res.channel, RouteChannel.DOM)
        self.assertEqual(res.selector, "#add-cart")
        self.assertEqual(res.vision_tokens, 0)
        self.assertGreaterEqual(res.confidence, 0.95)

    def test_canvas_triggers_fallback_reason(self) -> None:
        step = ActionStep("s2", ActionType.CLICK, "画布中心节点")
        res = self.locator.locate(step, self.nodes)
        self.assertFalse(res.found)
        self.assertEqual(res.reason, "canvas_or_dynamic_overlay_detected")

    def test_invisible_node_is_ignored(self) -> None:
        step = ActionStep("s3", ActionType.CLICK, "隐藏按钮")
        res = self.locator.locate(step, self.nodes)
        self.assertFalse(res.found)


if __name__ == "__main__":
    unittest.main()
