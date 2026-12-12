"""Browser and Desktop execution adapters for FlowPilot Hybrid Engine."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from flowpilot.models import BoundingBox, DOMNode

# Minimal valid 1x1 transparent PNG for zero-dependency offline screenshot capture.
_FALLBACK_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


class PageAdapter(ABC):
    """Unified interface for Browser (Playwright/CDP) and Desktop execution targets."""

    @abstractmethod
    def current_url(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def viewport_size(self) -> Tuple[int, int]:
        raise NotImplementedError

    @abstractmethod
    def snapshot_dom(self) -> List[DOMNode]:
        raise NotImplementedError

    @abstractmethod
    def capture_screenshot(self) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def click_selector(self, selector: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def click_point(self, x: float, y: float) -> None:
        raise NotImplementedError

    @abstractmethod
    def type_selector(self, selector: str, text: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def type_point(self, x: float, y: float, text: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def navigate(self, url: str) -> None:
        raise NotImplementedError


class SimulatedPageAdapter(PageAdapter):
    """Deterministic in-memory browser/desktop simulator for offline benchmarks & unit tests."""

    def __init__(
        self,
        url: str = "https://demo.flowpilot.local",
        nodes: Optional[List[DOMNode]] = None,
        viewport: Tuple[int, int] = (1280, 720),
    ) -> None:
        self._url = url
        self._nodes = list(nodes or [])
        self._viewport = viewport
        self.action_history: List[Dict[str, Any]] = []

    def current_url(self) -> str:
        return self._url

    def viewport_size(self) -> Tuple[int, int]:
        return self._viewport

    def snapshot_dom(self) -> List[DOMNode]:
        return list(self._nodes)

    def capture_screenshot(self) -> bytes:
        return _FALLBACK_PNG

    def click_selector(self, selector: str) -> None:
        self.action_history.append({"op": "click_selector", "selector": selector})

    def click_point(self, x: float, y: float) -> None:
        self.action_history.append({"op": "click_point", "x": x, "y": y})

    def type_selector(self, selector: str, text: str) -> None:
        self.action_history.append({"op": "type_selector", "selector": selector, "text": text})

    def type_point(self, x: float, y: float, text: str) -> None:
        self.action_history.append({"op": "type_point", "x": x, "y": y, "text": text})

    def navigate(self, url: str) -> None:
        self._url = url
        self.action_history.append({"op": "navigate", "url": url})


class PlaywrightPageAdapter(PageAdapter):
    """Thin adapter wrapping a Playwright sync Page (requires optional `playwright` package)."""

    def __init__(self, page: Any) -> None:
        self._page = page

    def current_url(self) -> str:
        return str(self._page.url)

    def viewport_size(self) -> Tuple[int, int]:
        vp = self._page.viewport_size or {"width": 1280, "height": 720}
        return (int(vp["width"]), int(vp["height"]))

    def snapshot_dom(self) -> List[DOMNode]:
        raw = self._page.evaluate(
            """() => {
                const els = Array.from(document.querySelectorAll(
                    'a, button, input, textarea, select, canvas, [role], [data-testid]'
                ));
                return els.map((el, idx) => {
                    const r = el.getBoundingClientRect();
                    const style = window.getComputedStyle(el);
                    const visible = r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
                    return {
                        node_id: el.id || ('n_' + idx),
                        tag: el.tagName.toLowerCase(),
                        role: el.getAttribute('role') || '',
                        text: (el.innerText || el.value || '').trim().slice(0, 120),
                        aria_label: el.getAttribute('aria-label') || '',
                        placeholder: el.getAttribute('placeholder') || '',
                        css_selector: el.id ? ('#' + el.id) : '',
                        test_id: el.getAttribute('data-testid') || '',
                        visible,
                        is_canvas: el.tagName.toLowerCase() === 'canvas',
                        bbox: {x: r.x, y: r.y, width: r.width, height: r.height}
                    };
                });
            }"""
        )
        nodes: List[DOMNode] = []
        for item in raw:
            b = item["bbox"]
            nodes.append(
                DOMNode(
                    node_id=item["node_id"],
                    tag=item["tag"],
                    role=item["role"],
                    text=item["text"],
                    aria_label=item["aria_label"],
                    placeholder=item["placeholder"],
                    css_selector=item["css_selector"],
                    test_id=item["test_id"],
                    visible=bool(item["visible"]),
                    is_canvas=bool(item["is_canvas"]),
                    bbox=BoundingBox(b["x"], b["y"], b["width"], b["height"]),
                )
            )
        return nodes

    def capture_screenshot(self) -> bytes:
        return bytes(self._page.screenshot(type="png"))

    def click_selector(self, selector: str) -> None:
        self._page.locator(selector).first.click()

    def click_point(self, x: float, y: float) -> None:
        self._page.mouse.click(x, y)

    def type_selector(self, selector: str, text: str) -> None:
        self._page.locator(selector).first.fill(text)

    def type_point(self, x: float, y: float, text: str) -> None:
        self._page.mouse.click(x, y)
        self._page.keyboard.type(text)

    def navigate(self, url: str) -> None:
        self._page.goto(url, wait_until="domcontentloaded")


class DesktopBridgeAdapter(SimulatedPageAdapter):
    """Desktop accessibility + screen-coordinate adapter stub for OS Computer Use extension."""

    def __init__(
        self,
        app_name: str = "DesktopApp",
        ax_nodes: Optional[List[DOMNode]] = None,
        viewport: Tuple[int, int] = (1440, 900),
    ) -> None:
        super().__init__(url=f"desktop://{app_name}", nodes=ax_nodes, viewport=viewport)
        self.app_name = app_name
