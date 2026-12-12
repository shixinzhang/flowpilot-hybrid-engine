"""Tier-2 Vision Language Model clients (OpenAI-compatible + offline Mock)."""

from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from flowpilot.models import LocateResult, RouteChannel


@dataclass
class VisionProviderPreset:
    name: str
    base_url: str
    model: str
    env_key: str


PROVIDER_PRESETS: Dict[str, VisionProviderPreset] = {
    "zhipu": VisionProviderPreset(
        name="Zhipu GLM-4V-Flash (Free Tier)",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        model="glm-4v-flash",
        env_key="ZHIPU_API_KEY",
    ),
    "modelscope": VisionProviderPreset(
        name="ModelScope API-Inference (Free Tier)",
        base_url="https://api-inference.modelscope.cn/v1",
        model="Qwen/Qwen2.5-VL-7B-Instruct",
        env_key="MODELSCOPE_API_KEY",
    ),
    "qwen": VisionProviderPreset(
        name="DashScope Qwen-VL (OpenAI-Compatible)",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen-vl-plus",
        env_key="DASHSCOPE_API_KEY",
    ),
}


class VisionClient(ABC):
    """Abstract interface for visual element grounding."""

    @abstractmethod
    def locate_element(
        self,
        target_query: str,
        screenshot_bytes: bytes,
        viewport: Tuple[int, int] = (1280, 720),
    ) -> LocateResult:
        raise NotImplementedError


class MockVisionClient(VisionClient):
    """Deterministic zero-cost visual grounding client for offline tests & benchmarks."""

    def __init__(
        self,
        grounding_map: Optional[Dict[str, Tuple[float, float]]] = None,
        simulated_latency_ms: float = 12.0,
        tokens_per_call: int = 1280,
    ) -> None:
        self.grounding_map = grounding_map or {}
        self.simulated_latency_ms = simulated_latency_ms
        self.tokens_per_call = tokens_per_call
        self.calls: int = 0

    def locate_element(
        self,
        target_query: str,
        screenshot_bytes: bytes,
        viewport: Tuple[int, int] = (1280, 720),
    ) -> LocateResult:
        start = time.perf_counter()
        self.calls += 1
        if self.simulated_latency_ms > 0:
            time.sleep(min(self.simulated_latency_ms, 50.0) / 1000.0)

        norm = target_query.strip().lower()
        for key, pt in self.grounding_map.items():
            if key.strip().lower() in norm or norm in key.strip().lower():
                elapsed = (time.perf_counter() - start) * 1000.0
                return LocateResult(
                    found=True,
                    channel=RouteChannel.VISION,
                    confidence=0.91,
                    point=pt,
                    reason="mock_vision_grounding_hit",
                    vision_tokens=self.tokens_per_call,
                    latency_ms=round(elapsed, 3),
                    matched_label=key,
                )

        elapsed = (time.perf_counter() - start) * 1000.0
        return LocateResult(
            found=False,
            channel=RouteChannel.VISION,
            confidence=0.0,
            reason="mock_vision_grounding_miss",
            vision_tokens=self.tokens_per_call,
            latency_ms=round(elapsed, 3),
        )


class OpenAICompatibleVisionClient(VisionClient):
    """Zero-dependency OpenAI-compatible VLM client (GLM-4V-Flash / Qwen-VL / ModelScope)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        provider: str = "modelscope",
        timeout_sec: float = 30.0,
    ) -> None:
        preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["modelscope"])
        self.base_url = (base_url or os.getenv("FLOWPILOT_VL_BASE_URL") or preset.base_url).rstrip("/")
        self.model = model or os.getenv("FLOWPILOT_VL_MODEL") or preset.model
        self.api_key = api_key or os.getenv("FLOWPILOT_VL_API_KEY") or os.getenv(preset.env_key, "")
        self.timeout_sec = timeout_sec

    def locate_element(
        self,
        target_query: str,
        screenshot_bytes: bytes,
        viewport: Tuple[int, int] = (1280, 720),
    ) -> LocateResult:
        start = time.perf_counter()
        if not self.api_key:
            return LocateResult(
                found=False,
                channel=RouteChannel.VISION,
                confidence=0.0,
                reason="missing_vl_api_key",
                latency_ms=round((time.perf_counter() - start) * 1000.0, 3),
            )

        b64_img = base64.b64encode(screenshot_bytes).decode("ascii")
        prompt = (
            f"Viewport size is {viewport[0]}x{viewport[1]}. "
            f"Locate the UI element matching: '{target_query}'. "
            'Return strict JSON only: {"found": true, "x": 640, "y": 360, "confidence": 0.9, "label": "..."}'
        )
        payload = {
            "model": self.model,
            "temperature": 0.0,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_img}"}},
                    ],
                }
            ],
        }
        req = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            return LocateResult(
                found=False,
                channel=RouteChannel.VISION,
                confidence=0.0,
                reason=f"vision_api_error:{exc}",
                latency_ms=round((time.perf_counter() - start) * 1000.0, 3),
            )

        content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage_tokens = int(body.get("usage", {}).get("total_tokens", 1200))
        parsed = self._extract_json(content)
        elapsed = (time.perf_counter() - start) * 1000.0

        if parsed and parsed.get("found") and "x" in parsed and "y" in parsed:
            return LocateResult(
                found=True,
                channel=RouteChannel.VISION,
                confidence=float(parsed.get("confidence", 0.85)),
                point=(float(parsed["x"]), float(parsed["y"])),
                reason=f"vlm_grounding_hit:{self.model}",
                vision_tokens=usage_tokens,
                latency_ms=round(elapsed, 3),
                matched_label=str(parsed.get("label", target_query)),
            )

        return LocateResult(
            found=False,
            channel=RouteChannel.VISION,
            confidence=0.0,
            reason=f"vlm_grounding_miss:{self.model}",
            vision_tokens=usage_tokens,
            latency_ms=round(elapsed, 3),
        )

    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
