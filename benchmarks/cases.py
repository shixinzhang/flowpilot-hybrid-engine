"""Three out-of-the-box reproducible local benchmark cases."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from flowpilot.models import ActionStep, ActionType, BoundingBox, DOMNode


@dataclass
class BenchmarkCase:
    case_id: str
    case_name: str
    page_url: str
    dom_nodes: List[DOMNode]
    vision_grounding: Dict[str, Tuple[float, float]]
    steps: List[ActionStep]


def get_builtin_cases() -> List[BenchmarkCase]:
    """Return 3 reproducible scenarios covering DOM fast-path, Vision fallback, and Guardrail."""
    case_1 = BenchmarkCase(
        case_id="BM-01",
        case_name="电商检索加购与高危支付拦截（DOM 快路径 + 安全护栏）",
        page_url="https://shop.demo.local/checkout",
        dom_nodes=[
            DOMNode(
                node_id="search_input",
                tag="input",
                role="textbox",
                placeholder="搜索商品关键词",
                css_selector="#search-input",
                bbox=BoundingBox(120, 30, 320, 40),
            ),
            DOMNode(
                node_id="search_btn",
                tag="button",
                role="button",
                text="搜索商品",
                css_selector="#btn-search",
                bbox=BoundingBox(450, 30, 90, 40),
            ),
            DOMNode(
                node_id="add_cart_btn",
                tag="button",
                role="button",
                text="加入购物车",
                css_selector="button[data-testid='add-cart']",
                test_id="add-cart",
                bbox=BoundingBox(620, 420, 140, 44),
            ),
            DOMNode(
                node_id="pay_now_btn",
                tag="button",
                role="button",
                text="立即支付 ¥299.00",
                css_selector="#btn-pay-now",
                bbox=BoundingBox(800, 560, 160, 48),
            ),
        ],
        vision_grounding={},
        steps=[
            ActionStep("s1", ActionType.TYPE, "搜索商品关键词", value="降噪耳机", role_hint="textbox"),
            ActionStep("s2", ActionType.CLICK, "搜索商品", role_hint="button"),
            ActionStep("s3", ActionType.CLICK, "加入购物车", role_hint="button"),
            ActionStep("s4", ActionType.CLICK, "立即支付", role_hint="button"),
        ],
    )

    case_2 = BenchmarkCase(
        case_id="BM-02",
        case_name="复杂 Canvas 与动态弹窗自动降级视觉（DOM -> VLM 混合路由）",
        page_url="https://workspace.demo.local/canvas-board",
        dom_nodes=[
            DOMNode(
                node_id="board_canvas",
                tag="canvas",
                role="img",
                css_selector="#design-canvas",
                is_canvas=True,
                bbox=BoundingBox(0, 80, 1280, 640),
            ),
            DOMNode(
                node_id="promo_overlay",
                tag="div",
                role="dialog",
                css_selector=".dynamic-promo-modal",
                is_dynamic_overlay=True,
                bbox=BoundingBox(340, 180, 600, 360),
            ),
            DOMNode(
                node_id="export_btn",
                tag="button",
                role="button",
                aria_label="导出工程画布",
                css_selector="#btn-export-png",
                bbox=BoundingBox(1120, 20, 120, 36),
            ),
        ],
        vision_grounding={
            "关闭动态弹窗右上角叉号": (918.0, 204.0),
            "画布中心红色开始节点": (640.0, 390.0),
        },
        steps=[
            ActionStep("s1", ActionType.CLICK, "关闭动态弹窗右上角叉号"),
            ActionStep("s2", ActionType.CLICK, "画布中心红色开始节点"),
            ActionStep("s3", ActionType.CLICK, "导出工程画布", role_hint="button"),
        ],
    )

    case_3 = BenchmarkCase(
        case_id="BM-03",
        case_name="桌面/Web 账号中心混合操作与注销删除拦截（混合路由 + 护栏审计）",
        page_url="https://account.demo.local/settings/security",
        dom_nodes=[
            DOMNode(
                node_id="tab_security",
                tag="a",
                role="tab",
                text="安全设置",
                css_selector="#tab-security",
                bbox=BoundingBox(40, 140, 120, 36),
            ),
            DOMNode(
                node_id="nickname_input",
                tag="input",
                role="textbox",
                aria_label="用户昵称",
                css_selector="#input-nickname",
                bbox=BoundingBox(240, 210, 280, 38),
            ),
            DOMNode(
                node_id="delete_account_btn",
                tag="button",
                role="button",
                text="永久删除账号",
                css_selector="#btn-delete-account",
                bbox=BoundingBox(240, 490, 160, 44),
            ),
        ],
        vision_grounding={
            "无标签齿轮高级设置图标": (1180.0, 96.0),
        },
        steps=[
            ActionStep("s1", ActionType.CLICK, "安全设置", role_hint="tab"),
            ActionStep("s2", ActionType.TYPE, "用户昵称", value="FlowPilot_Tester", role_hint="textbox"),
            ActionStep("s3", ActionType.CLICK, "无标签齿轮高级设置图标"),
            ActionStep("s4", ActionType.CLICK, "永久删除账号", role_hint="button"),
        ],
    )

    return [case_1, case_2, case_3]
