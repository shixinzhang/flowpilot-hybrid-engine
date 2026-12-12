"""HybridExecutionEngine: DOM-first routing + Vision fallback + Safety Guardrail."""

from __future__ import annotations

import datetime as _dt
import time
from typing import List, Optional

from flowpilot.adapters import PageAdapter
from flowpilot.dom_locator import DOMLocator
from flowpilot.guardrail import SafetyGuardrail
from flowpilot.models import (
    ActionStep,
    ActionType,
    ExecutionReport,
    LocateResult,
    RouteChannel,
    StepExecutionResult,
)
from flowpilot.vision_client import MockVisionClient, VisionClient

# Baseline token cost of a pure-VLM screenshot-per-step agent (for savings telemetry).
BASELINE_PURE_VLM_TOKENS_PER_STEP = 1280


class HybridExecutionEngine:
    """Routes UI actions via DOM/Accessibility first, auto-falling back to VLM on failure."""

    def __init__(
        self,
        adapter: PageAdapter,
        dom_locator: Optional[DOMLocator] = None,
        vision_client: Optional[VisionClient] = None,
        guardrail: Optional[SafetyGuardrail] = None,
    ) -> None:
        self.adapter = adapter
        self.dom_locator = dom_locator or DOMLocator()
        self.vision_client = vision_client or MockVisionClient()
        self.guardrail = guardrail or SafetyGuardrail()

    def execute_step(self, step: ActionStep) -> StepExecutionResult:
        start = time.perf_counter()
        page_url = self.adapter.current_url()

        if step.action == ActionType.NAVIGATE:
            target_url = step.value or step.target_query
            self.adapter.navigate(target_url)
            elapsed = (time.perf_counter() - start) * 1000.0
            return StepExecutionResult(
                step_id=step.step_id,
                action=step.action.value,
                target_query=step.target_query,
                success=True,
                channel=RouteChannel.DIRECT,
                confidence=1.0,
                latency_ms=round(elapsed, 3),
                selector=target_url,
            )

        if step.action == ActionType.WAIT:
            elapsed = (time.perf_counter() - start) * 1000.0
            return StepExecutionResult(
                step_id=step.step_id,
                action=step.action.value,
                target_query=step.target_query,
                success=True,
                channel=RouteChannel.DIRECT,
                confidence=1.0,
                latency_ms=round(elapsed, 3),
            )

        # Tier 1: Fast DOM / Accessibility Tree localization (0 vision tokens).
        dom_nodes = self.adapter.snapshot_dom()
        dom_result = self.dom_locator.locate(step, dom_nodes)

        fallback_triggered = False
        fallback_reason = ""
        final_loc: LocateResult = dom_result

        # Tier 2: Auto-fallback to Vision Language Model when DOM fails or hits Canvas/Overlay.
        if not dom_result.found:
            fallback_triggered = True
            fallback_reason = dom_result.reason
            screenshot = self.adapter.capture_screenshot()
            final_loc = self.vision_client.locate_element(
                target_query=step.target_query,
                screenshot_bytes=screenshot,
                viewport=self.adapter.viewport_size(),
            )

        if not final_loc.found:
            elapsed = (time.perf_counter() - start) * 1000.0
            return StepExecutionResult(
                step_id=step.step_id,
                action=step.action.value,
                target_query=step.target_query,
                success=False,
                channel=final_loc.channel,
                confidence=final_loc.confidence,
                latency_ms=round(elapsed, 3),
                vision_tokens=final_loc.vision_tokens,
                fallback_triggered=fallback_triggered,
                fallback_reason=fallback_reason,
                error=f"target_not_found:{final_loc.reason}",
            )

        # Safety Guardrail check before mutating page/OS state.
        approved, confirm_req, _decision = self.guardrail.evaluate(
            step=step,
            matched_label=final_loc.matched_label,
            page_url=page_url,
        )
        if not approved:
            elapsed = (time.perf_counter() - start) * 1000.0
            return StepExecutionResult(
                step_id=step.step_id,
                action=step.action.value,
                target_query=step.target_query,
                success=False,
                channel=RouteChannel.BLOCKED,
                confidence=final_loc.confidence,
                latency_ms=round(elapsed, 3),
                vision_tokens=final_loc.vision_tokens,
                fallback_triggered=fallback_triggered,
                fallback_reason=fallback_reason,
                guardrail_triggered=True,
                guardrail_approved=False,
                guardrail_request=confirm_req.to_dict() if confirm_req else None,
                point=final_loc.point,
                selector=final_loc.selector,
                error="blocked_by_safety_guardrail",
            )

        # Dispatch concrete interaction through adapter.
        self._dispatch(step, final_loc)
        elapsed = (time.perf_counter() - start) * 1000.0
        return StepExecutionResult(
            step_id=step.step_id,
            action=step.action.value,
            target_query=step.target_query,
            success=True,
            channel=final_loc.channel,
            confidence=final_loc.confidence,
            latency_ms=round(elapsed, 3),
            vision_tokens=final_loc.vision_tokens,
            fallback_triggered=fallback_triggered,
            fallback_reason=fallback_reason,
            guardrail_triggered=confirm_req is not None,
            guardrail_approved=True if confirm_req is not None else None,
            guardrail_request=confirm_req.to_dict() if confirm_req else None,
            point=final_loc.point,
            selector=final_loc.selector,
        )

    def _dispatch(self, step: ActionStep, loc: LocateResult) -> None:
        if step.action in (ActionType.CLICK, ActionType.SUBMIT, ActionType.SELECT):
            if loc.channel == RouteChannel.DOM and loc.selector:
                self.adapter.click_selector(loc.selector)
            elif loc.point:
                self.adapter.click_point(loc.point[0], loc.point[1])
        elif step.action == ActionType.TYPE:
            text = step.value or ""
            if loc.channel == RouteChannel.DOM and loc.selector:
                self.adapter.type_selector(loc.selector, text)
            elif loc.point:
                self.adapter.type_point(loc.point[0], loc.point[1], text)

    def run_workflow(
        self,
        case_id: str,
        case_name: str,
        steps: List[ActionStep],
        stop_on_block: bool = False,
    ) -> ExecutionReport:
        results: List[StepExecutionResult] = []
        for step in steps:
            res = self.execute_step(step)
            results.append(res)
            if stop_on_block and res.guardrail_triggered and not res.guardrail_approved:
                break

        total = len(results)
        succeeded = sum(1 for r in results if r.success)
        blocked = sum(1 for r in results if r.guardrail_triggered and not r.guardrail_approved)
        dom_hits = sum(1 for r in results if r.channel == RouteChannel.DOM)
        vision_fallbacks = sum(1 for r in results if r.fallback_triggered)
        total_latency = sum(r.latency_ms for r in results)
        total_tokens = sum(r.vision_tokens for r in results)
        ui_steps = sum(1 for r in results if r.channel in (RouteChannel.DOM, RouteChannel.VISION, RouteChannel.BLOCKED))
        saved_tokens = max(0, ui_steps * BASELINE_PURE_VLM_TOKENS_PER_STEP - total_tokens)

        return ExecutionReport(
            case_id=case_id,
            case_name=case_name,
            page_url=self.adapter.current_url(),
            total_steps=total,
            succeeded_steps=succeeded,
            blocked_steps=blocked,
            dom_hits=dom_hits,
            vision_fallbacks=vision_fallbacks,
            total_latency_ms=total_latency,
            avg_latency_ms=(total_latency / total) if total else 0.0,
            total_vision_tokens=total_tokens,
            estimated_saved_tokens=saved_tokens,
            dom_hit_rate=(dom_hits / ui_steps) if ui_steps else 0.0,
            step_success_rate=(succeeded / total) if total else 0.0,
            steps=results,
            timestamp=_dt.datetime.now(_dt.timezone.utc).isoformat(),
        )
