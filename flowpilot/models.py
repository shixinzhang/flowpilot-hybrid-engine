"""Core data models for FlowPilot Hybrid Engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class ActionType(str, Enum):
    CLICK = "click"
    TYPE = "type"
    SELECT = "select"
    SUBMIT = "submit"
    NAVIGATE = "navigate"
    WAIT = "wait"


class RouteChannel(str, Enum):
    DOM = "dom"
    VISION = "vision"
    DIRECT = "direct"
    BLOCKED = "blocked"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class BoundingBox:
    x: float
    y: float
    width: float
    height: float

    @property
    def center(self) -> Tuple[float, float]:
        return (self.x + self.width / 2.0, self.y + self.height / 2.0)


@dataclass
class DOMNode:
    node_id: str
    tag: str
    role: str = ""
    text: str = ""
    aria_label: str = ""
    placeholder: str = ""
    css_selector: str = ""
    test_id: str = ""
    visible: bool = True
    is_canvas: bool = False
    is_dynamic_overlay: bool = False
    bbox: Optional[BoundingBox] = None
    attributes: Dict[str, str] = field(default_factory=dict)


@dataclass
class ActionStep:
    step_id: str
    action: ActionType
    target_query: str
    value: Optional[str] = None
    selector_hint: Optional[str] = None
    role_hint: Optional[str] = None
    force_vision: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LocateResult:
    found: bool
    channel: RouteChannel
    confidence: float
    node_id: Optional[str] = None
    selector: Optional[str] = None
    point: Optional[Tuple[float, float]] = None
    reason: str = ""
    vision_tokens: int = 0
    latency_ms: float = 0.0
    matched_label: str = ""


@dataclass
class ConfirmationRequest:
    step_id: str
    action: str
    target_query: str
    matched_label: str
    page_url: str
    risk_level: RiskLevel
    matched_rules: List[str]
    reason: str
    value_preview: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["risk_level"] = self.risk_level.value
        return data


@dataclass
class ConfirmationDecision:
    approved: bool
    reviewer: str = "policy"
    note: str = ""


@dataclass
class StepExecutionResult:
    step_id: str
    action: str
    target_query: str
    success: bool
    channel: RouteChannel
    confidence: float
    latency_ms: float
    vision_tokens: int = 0
    fallback_triggered: bool = False
    fallback_reason: str = ""
    guardrail_triggered: bool = False
    guardrail_approved: Optional[bool] = None
    guardrail_request: Optional[Dict[str, Any]] = None
    point: Optional[Tuple[float, float]] = None
    selector: Optional[str] = None
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["channel"] = self.channel.value
        return data


@dataclass
class ExecutionReport:
    case_id: str
    case_name: str
    page_url: str
    total_steps: int
    succeeded_steps: int
    blocked_steps: int
    dom_hits: int
    vision_fallbacks: int
    total_latency_ms: float
    avg_latency_ms: float
    total_vision_tokens: int
    estimated_saved_tokens: int
    dom_hit_rate: float
    step_success_rate: float
    steps: List[StepExecutionResult] = field(default_factory=list)
    timestamp: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "case_name": self.case_name,
            "page_url": self.page_url,
            "total_steps": self.total_steps,
            "succeeded_steps": self.succeeded_steps,
            "blocked_steps": self.blocked_steps,
            "dom_hits": self.dom_hits,
            "vision_fallbacks": self.vision_fallbacks,
            "total_latency_ms": round(self.total_latency_ms, 3),
            "avg_latency_ms": round(self.avg_latency_ms, 3),
            "total_vision_tokens": self.total_vision_tokens,
            "estimated_saved_tokens": self.estimated_saved_tokens,
            "dom_hit_rate": round(self.dom_hit_rate, 4),
            "step_success_rate": round(self.step_success_rate, 4),
            "timestamp": self.timestamp,
            "steps": [s.to_dict() for s in self.steps],
        }
