"""Browser tool using Playwright for web automation."""

import base64
import json
import time
from pathlib import Path
from typing import Any


class BrowserManager:
    """Manages browser lifecycle. One browser per agent loop."""

    def __init__(
        self,
        headless: bool = True,
        timeout: int = 30000,
        viewport_width: int = 1280,
        viewport_height: int = 720,
    ):
        self._browser = None
        self._page = None
        self._playwright = None
        self.headless = headless
        self.timeout = timeout
        self.viewport = {"width": viewport_width, "height": viewport_height}

    async def get_page(self):
        """Lazy-launch browser and return active page."""
        if self._page is None:
            from playwright.async_api import async_playwright

            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=self.headless
            )
            self._page = await self._browser.new_page(viewport=self.viewport)
            self._page.set_default_timeout(self.timeout)
        return self._page

    async def close(self):
        """Clean shutdown."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        self._page = None

    @property
    def is_launched(self) -> bool:
        """Check if browser has been launched."""
        return self._page is not None


try:
    from picobot.agent.tools.base import Tool

    class BrowserTool(Tool):
        """Control a web browser to navigate pages, interact with elements, take screenshots, and extract content."""

        def __init__(self, manager: BrowserManager):
            self.manager = manager

        @property
        def name(self) -> str:
            return "browser"

        @property
        def description(self) -> str:
            return (
                "Control a web browser. Actions: navigate (go to URL), click (click element), "
                "type (type into input), screenshot (capture page/element), get_text (extract text), "
                "evaluate (run JavaScript), select (select dropdown option), wait_for (wait for element), "
                "get_elements (list elements matching selector)."
            )

        @property
        def parameters(self) -> dict[str, Any]:
            return {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "navigate",
                            "click",
                            "type",
                            "screenshot",
                            "get_text",
                            "evaluate",
                            "select",
                            "wait_for",
                            "get_elements",
                        ],
                        "description": "Action to perform",
                    },
                    "url": {
                        "type": "string",
                        "description": "URL to navigate to (for navigate)",
                    },
                    "selector": {
                        "type": "string",
                        "description": "CSS selector for target element",
                    },
                    "text": {
                        "type": "string",
                        "description": "Text to type (for type action)",
                    },
                    "clear": {
                        "type": "boolean",
                        "description": "Clear field before typing (for type action, default true)",
                    },
                    "fullPage": {
                        "type": "boolean",
                        "description": "Capture full page screenshot (for screenshot action)",
                    },
                    "expression": {
                        "type": "string",
                        "description": "JavaScript expression to evaluate (for evaluate)",
                    },
                    "value": {
                        "type": "string",
                        "description": "Value to select (for select action)",
                    },
                    "state": {
                        "type": "string",
                        "enum": ["attached", "detached", "visible", "hidden"],
                        "description": "Element state to wait for (for wait_for, default visible)",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in milliseconds (for wait_for)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max elements to return (for get_elements, default 20)",
                    },
                },
                "required": ["action"],
            }

        async def execute(self, action: str, **kwargs: Any) -> str:
            handler = getattr(self, f"_action_{action}", None)
            if not handler:
                return json.dumps({"error": f"Unknown action: {action}"})
            try:
                page = await self.manager.get_page()
                return await handler(page, **kwargs)
            except Exception as e:
                return self._error_response(e, **kwargs)

        def _error_response(self, exc: Exception, **kwargs: Any) -> str:
            """Build a structured error response from an exception."""
            from playwright.async_api import TimeoutError as PlaywrightTimeout

            error_info: dict[str, Any] = {}

            if isinstance(exc, PlaywrightTimeout):
                error_info["error"] = "Timeout waiting for selector"
                if "selector" in kwargs:
                    error_info["selector"] = kwargs["selector"]
            else:
                error_info["error"] = str(exc)
                if "selector" in kwargs:
                    error_info["selector"] = kwargs["selector"]
                if "url" in kwargs:
                    error_info["url"] = kwargs["url"]

            return json.dumps(error_info)

        async def _action_navigate(self, page, url: str = "", **kwargs: Any) -> str:
            if not url:
                return json.dumps({"error": "url is required for navigate"})
            try:
                await page.goto(url, wait_until="domcontentloaded")
                return json.dumps({"title": await page.title(), "url": page.url})
            except Exception as e:
                return json.dumps({"error": f"Navigation failed: {e}", "url": url})

        async def _action_click(self, page, selector: str = "", **kwargs: Any) -> str:
            if not selector:
                return json.dumps({"error": "selector is required for click"})
            await page.click(selector)
            return json.dumps({"clicked": selector})

        async def _action_type(
            self,
            page,
            selector: str = "",
            text: str = "",
            clear: bool = True,
            **kwargs: Any,
        ) -> str:
            if not selector:
                return json.dumps({"error": "selector is required for type"})
            if not text:
                return json.dumps({"error": "text is required for type"})
            if clear:
                await page.fill(selector, text)
            else:
                await page.type(selector, text)
            return json.dumps({"typed": text, "into": selector})

        async def _action_screenshot(
            self, page, selector: str = "", fullPage: bool = False, **kwargs: Any
        ) -> str:
            # Ensure screenshots directory exists
            screenshots_dir = Path.home() / ".picobot" / "data" / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)

            timestamp = str(int(time.time() * 1000))
            file_path = screenshots_dir / f"{timestamp}.png"

            if selector:
                element = page.locator(selector)
                screenshot_bytes = await element.screenshot()
            else:
                screenshot_bytes = await page.screenshot(full_page=fullPage)

            file_path.write_bytes(screenshot_bytes)
            b64 = base64.b64encode(screenshot_bytes).decode("ascii")

            # Truncate base64 for response (first 200 chars as preview indicator)
            preview = b64[:200] + "..." if len(b64) > 200 else b64
            return json.dumps({
                "screenshot": f"base64:{preview}",
                "path": str(file_path),
                "size": len(screenshot_bytes),
            })

        async def _action_get_text(
            self, page, selector: str = "", **kwargs: Any
        ) -> str:
            if selector:
                element = page.locator(selector)
                text = await element.inner_text()
            else:
                text = await page.inner_text("body")

            # Truncate to 4000 chars
            truncated = len(text) > 4000
            if truncated:
                text = text[:4000]
            return json.dumps({"text": text, "truncated": truncated})

        async def _action_evaluate(
            self, page, expression: str = "", **kwargs: Any
        ) -> str:
            if not expression:
                return json.dumps({"error": "expression is required for evaluate"})
            result = await page.evaluate(expression)
            return json.dumps({"result": result})

        async def _action_select(
            self, page, selector: str = "", value: str = "", **kwargs: Any
        ) -> str:
            if not selector:
                return json.dumps({"error": "selector is required for select"})
            if not value:
                return json.dumps({"error": "value is required for select"})
            await page.select_option(selector, value)
            return json.dumps({"selected": value})

        async def _action_wait_for(
            self,
            page,
            selector: str = "",
            state: str = "visible",
            timeout: int | None = None,
            **kwargs: Any,
        ) -> str:
            if not selector:
                return json.dumps({"error": "selector is required for wait_for"})
            wait_kwargs: dict[str, Any] = {"state": state}
            if timeout is not None:
                wait_kwargs["timeout"] = timeout
            await page.locator(selector).wait_for(**wait_kwargs)
            return json.dumps({"found": True, "selector": selector, "state": state})

        async def _action_get_elements(
            self, page, selector: str = "", limit: int = 20, **kwargs: Any
        ) -> str:
            if not selector:
                return json.dumps({"error": "selector is required for get_elements"})
            elements = []
            locators = page.locator(selector)
            count = await locators.count()
            for i in range(min(count, limit)):
                el = locators.nth(i)
                tag = await el.evaluate("el => el.tagName.toLowerCase()")
                text = (await el.inner_text()).strip()
                # Truncate long text
                if len(text) > 200:
                    text = text[:200] + "..."
                attrs = await el.evaluate(
                    "el => Object.fromEntries([...el.attributes].map(a => [a.name, a.value]))"
                )
                elements.append({"tag": tag, "text": text, "attrs": attrs})
            return json.dumps(elements)

except ImportError:
    # Tool base class not available (shouldn't happen in normal usage)
    pass


# Sentinel for conditional registration
PLAYWRIGHT_AVAILABLE = False
try:
    import playwright  # noqa: F401

    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    pass
