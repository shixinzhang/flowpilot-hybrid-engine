"""FlowPilot Hybrid Engine: DOM-first + Vision-fallback execution engine."""

from flowpilot.models import (
    ActionStep,
    ActionType,
    BoundingBox,
    ConfirmationDecision,
    ConfirmationRequest,
    DOMNode,
    ExecutionReport,
    RiskLevel,
    RouteChannel,
    StepExecutionResult,
)
from flowpilot.dom_locator import DOMLocator
from flowpilot.vision_client import MockVisionClient, OpenAICompatibleVisionClient, VisionClient
from flowpilot.guardrail import GuardrailPolicy, SafetyGuardrail
from flowpilot.adapters import DesktopBridgeAdapter, PageAdapter, PlaywrightPageAdapter, SimulatedPageAdapter
from flowpilot.engine import HybridExecutionEngine
from flowpilot.reporter import ReportGenerator

__all__ = [
    "ActionStep",
    "ActionType",
    "BoundingBox",
    "ConfirmationDecision",
    "ConfirmationRequest",
    "DOMLocator",
    "DOMNode",
    "DesktopBridgeAdapter",
    "ExecutionReport",
    "GuardrailPolicy",
    "HybridExecutionEngine",
    "MockVisionClient",
    "OpenAICompatibleVisionClient",
    "PageAdapter",
    "PlaywrightPageAdapter",
    "ReportGenerator",
    "RiskLevel",
    "RouteChannel",
    "SafetyGuardrail",
    "SimulatedPageAdapter",
    "StepExecutionResult",
    "VisionClient",
]
