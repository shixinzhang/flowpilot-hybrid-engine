"""Tier-1 structured DOM / Accessibility Tree semantic locator."""

from __future__ import annotations

import re
import time
from typing import List, Optional, Tuple

from flowpilot.models import ActionStep, DOMNode, LocateResult, RouteChannel


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _tokenize(text: str) -> set[str]:
    norm = _normalize(text)
    if not norm:
        return set()
    # Keep both CJK bigrams/chars and alphanumeric words for bilingual matching.
    words = set(re.findall(r"[a-z0-9_]+", norm))
    cjk = re.findall(r"[\u4e00-\u9fff]", norm)
    words.update(cjk)
    for i in range(len(cjk) - 1):
        words.add(cjk[i] + cjk[i + 1])
    return words


class DOMLocator:
    """Fast, zero-vision-token semantic locator over DOM / Accessibility nodes."""

    def __init__(self, min_confidence: float = 0.65) -> None:
        self.min_confidence = min_confidence

    def locate(self, step: ActionStep, nodes: List[DOMNode]) -> LocateResult:
        start = time.perf_counter()
        if step.force_vision:
            return LocateResult(
                found=False,
                channel=RouteChannel.DOM,
                confidence=0.0,
                reason="force_vision_requested",
                latency_ms=(time.perf_counter() - start) * 1000.0,
            )

        best_node: Optional[DOMNode] = None
        best_score = 0.0
        best_reason = "no_matching_dom_node"

        for node in nodes:
            if not node.visible:
                continue
            if node.is_canvas or node.is_dynamic_overlay:
                # Canvas & dynamic opaque overlays cannot be reliably clicked via DOM semantics.
                continue
            score, reason = self._score_node(step, node)
            if score > best_score:
                best_score = score
                best_node = node
                best_reason = reason

        elapsed = (time.perf_counter() - start) * 1000.0
        if best_node and best_score >= self.min_confidence:
            label = best_node.text or best_node.aria_label or best_node.placeholder or best_node.node_id
            return LocateResult(
                found=True,
                channel=RouteChannel.DOM,
                confidence=round(min(best_score, 1.0), 4),
                node_id=best_node.node_id,
                selector=best_node.css_selector or f"[data-testid='{best_node.test_id}']",
                point=best_node.bbox.center if best_node.bbox else None,
                reason=best_reason,
                vision_tokens=0,
                latency_ms=round(elapsed, 3),
                matched_label=label,
            )

        # Check if an explicit canvas/overlay exists to give a clear fallback reason.
        if any(n.visible and (n.is_canvas or n.is_dynamic_overlay) for n in nodes):
            fallback_reason = "canvas_or_dynamic_overlay_detected"
        else:
            fallback_reason = f"low_dom_confidence({best_score:.2f}<{self.min_confidence:.2f})"

        return LocateResult(
            found=False,
            channel=RouteChannel.DOM,
            confidence=round(best_score, 4),
            reason=fallback_reason,
            vision_tokens=0,
            latency_ms=round(elapsed, 3),
        )

    def _score_node(self, step: ActionStep, node: DOMNode) -> Tuple[float, str]:
        if step.selector_hint and node.css_selector == step.selector_hint:
            return (0.99, "exact_css_selector_match")

        query = _normalize(step.target_query)
        candidates = [
            ("text", _normalize(node.text), 1.0),
            ("aria_label", _normalize(node.aria_label), 0.96),
            ("placeholder", _normalize(node.placeholder), 0.92),
            ("test_id", _normalize(node.test_id), 0.90),
            ("node_id", _normalize(node.node_id), 0.85),
        ]

        best = 0.0
        reason = "token_overlap"
        q_tokens = _tokenize(query)

        for field_name, field_val, weight in candidates:
            if not field_val:
                continue
            if query == field_val:
                score = weight
                if score > best:
                    best, reason = score, f"exact_{field_name}_match"
            elif query in field_val or field_val in query:
                ratio = min(len(query), len(field_val)) / max(len(query), len(field_val))
                score = weight * (0.72 + 0.23 * ratio)
                if score > best:
                    best, reason = score, f"substring_{field_name}_match"
            else:
                f_tokens = _tokenize(field_val)
                if q_tokens and f_tokens:
                    overlap = len(q_tokens & f_tokens) / len(q_tokens | f_tokens)
                    score = weight * overlap
                    if score > best:
                        best, reason = score, f"semantic_{field_name}_overlap"

        if step.role_hint and node.role:
            if _normalize(step.role_hint) == _normalize(node.role):
                best = min(1.0, best + 0.08)
            else:
                best = max(0.0, best - 0.10)

        return (best, reason)
