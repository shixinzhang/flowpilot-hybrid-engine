"""High-risk action safety guardrail with structured human-in-the-loop confirmation hook."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from flowpilot.models import (
    ActionStep,
    ActionType,
    ConfirmationDecision,
    ConfirmationRequest,
    RiskLevel,
)

ConfirmationHook = Callable[[ConfirmationRequest], ConfirmationDecision]


@dataclass
class GuardrailRule:
    rule_id: str
    risk_level: RiskLevel
    pattern: str
    description: str


DEFAULT_RULES: List[GuardrailRule] = [
    GuardrailRule(
        rule_id="PAYMENT_CHECKOUT",
        risk_level=RiskLevel.CRITICAL,
        pattern=r"(支付|付款|结算|下单|购买|转账|充值|pay|checkout|purchase|transfer|place\s*order)",
        description="Financial transaction or payment confirmation detected",
    ),
    GuardrailRule(
        rule_id="DESTRUCTIVE_DELETE",
        risk_level=RiskLevel.CRITICAL,
        pattern=r"(删除|注销|清空|销毁|移除账号|解绑|delete|remove\s*account|destroy|drop\s*table|purge)",
        description="Irreversible deletion or destructive mutation detected",
    ),
    GuardrailRule(
        rule_id="AUTH_LOGIN_CREDENTIAL",
        risk_level=RiskLevel.HIGH,
        pattern=r"(登录|登陆|密码|验证码|授权|sign\s*in|log\s*in|password|otp|authorize|oauth)",
        description="Authentication or sensitive credential action detected",
    ),
    GuardrailRule(
        rule_id="FORM_SUBMIT_PUBLISH",
        risk_level=RiskLevel.HIGH,
        pattern=r"(提交|确认发送|发布|群发|submit|publish|send\s*email|confirm\s*send)",
        description="External state mutation or form submission detected",
    ),
]


@dataclass
class GuardrailPolicy:
    enabled: bool = True
    block_threshold: RiskLevel = RiskLevel.HIGH
    rules: List[GuardrailRule] = field(default_factory=lambda: list(DEFAULT_RULES))
    # Default safe behavior: deny when no human reviewer approves.
    auto_approve_for_testing: bool = False


_RISK_ORDER = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


class SafetyGuardrail:
    """Evaluates actions against safety rules and invokes a structured confirmation hook."""

    def __init__(
        self,
        policy: Optional[GuardrailPolicy] = None,
        confirmation_hook: Optional[ConfirmationHook] = None,
    ) -> None:
        self.policy = policy or GuardrailPolicy()
        self.confirmation_hook = confirmation_hook
        self.audit_log: List[dict] = []

    def evaluate(
        self,
        step: ActionStep,
        matched_label: str,
        page_url: str,
    ) -> Tuple[bool, Optional[ConfirmationRequest], Optional[ConfirmationDecision]]:
        if not self.policy.enabled:
            return (True, None, None)

        combined_text = " ".join(
            part for part in [step.target_query, matched_label, step.action.value] if part
        )

        matched_rules: List[GuardrailRule] = []
        highest_risk = RiskLevel.LOW

        if step.action == ActionType.SUBMIT:
            matched_rules.append(
                GuardrailRule(
                    rule_id="EXPLICIT_SUBMIT_ACTION",
                    risk_level=RiskLevel.HIGH,
                    pattern="submit",
                    description="Action type is explicit SUBMIT",
                )
            )
            highest_risk = RiskLevel.HIGH

        for rule in self.policy.rules:
            if re.search(rule.pattern, combined_text, re.IGNORECASE):
                matched_rules.append(rule)
                if _RISK_ORDER[rule.risk_level] > _RISK_ORDER[highest_risk]:
                    highest_risk = rule.risk_level

        if _RISK_ORDER[highest_risk] < _RISK_ORDER[self.policy.block_threshold]:
            return (True, None, None)

        value_preview = "***REDACTED***" if (
            step.value and re.search(r"(密码|password|token|secret)", combined_text, re.IGNORECASE)
        ) else step.value

        request = ConfirmationRequest(
            step_id=step.step_id,
            action=step.action.value,
            target_query=step.target_query,
            matched_label=matched_label or step.target_query,
            page_url=page_url,
            risk_level=highest_risk,
            matched_rules=[r.rule_id for r in matched_rules],
            reason="; ".join(r.description for r in matched_rules),
            value_preview=value_preview,
        )

        if self.confirmation_hook is not None:
            decision = self.confirmation_hook(request)
        elif self.policy.auto_approve_for_testing:
            decision = ConfirmationDecision(approved=True, reviewer="auto_test", note="auto_approved")
        else:
            decision = ConfirmationDecision(
                approved=False,
                reviewer="safety_guardrail",
                note="Blocked by default policy awaiting human confirmation",
            )

        self.audit_log.append(
            {
                "request": request.to_dict(),
                "approved": decision.approved,
                "reviewer": decision.reviewer,
                "note": decision.note,
            }
        )
        return (decision.approved, request, decision)
