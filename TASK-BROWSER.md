# TASK: Browser Tool (Playwright)

## Summary

Add a Playwright-based browser tool enabling the agent to navigate web pages, interact with elements, take screenshots, and extract content. Keystone dependency for a11y testing, test automation, and RPA skills.

**Phase:** 6 (Foundation)
**Dependencies:** None
**Complexity:** Medium

---

## Scope

### In Scope

- `BrowserTool` with actions: navigate, click, type, screenshot, get_text, evaluate, select, wait_for, get_elements
- DOM inspection via CSS selectors
- `BrowserManager` — async context manager for browser lifecycle (lazy launch, cleanup on agent exit)
- Headless by default, configurable via `tools.browser.headless`
- Screenshot capture returning base64 or saving to workspace
- Page text extraction (truncated to 4000 chars)
- JavaScript evaluation in page context
- Configuration via `tools.browser` in config.json
- Sub-agent access (each sub-agent gets its own BrowserManager)

### Out of Scope

- Multi-tab management (single page per tool instance)
- Browser profile persistence (cookies, localStorage across sessions)
- Video recording
- Network interception / HAR capture
- File upload/download handling
- CDP direct access

---

## Implementation Plan

### Step 1: Browser Manager

**File:** `picobot/agent/tools/browser.py` (new)

```python
class BrowserManager:
    """Manages browser lifecycle. One browser per agent loop."""

    def __init__(self, headless: bool = True, timeout: int = 30000,
                 viewport_width: int = 1280, viewport_height: int = 720):
        self._browser: Browser | None = None
        self._page: Page | None = None
        self._playwright: Playwright | None = None
        self.headless = headless
        self.timeout = timeout
        self.viewport = {"width": viewport_width, "height": viewport_height}

    async def get_page(self) -> Page:
        """Lazy-launch browser and return active page."""
        if self._page is None:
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
```

### Step 2: Browser Tool Implementation

**File:** `picobot/agent/tools/browser.py`

Single tool with `action` parameter dispatching to methods:

| Action | Parameters | Returns |
|--------|-----------|---------|
| `navigate` | `url: str` | `{"title": str, "url": str}` |
| `click` | `selector: str` | `{"clicked": selector}` |
| `type` | `selector: str, text: str, clear?: bool` | `{"typed": text, "into": selector}` |
| `screenshot` | `selector?: str, fullPage?: bool` | `{"screenshot": "base64:...", "path": str}` |
| `get_text` | `selector?: str` | `{"text": str}` (truncated to 4000 chars) |
| `evaluate` | `expression: str` | `{"result": any}` |
| `select` | `selector: str, value: str` | `{"selected": value}` |
| `wait_for` | `selector: str, state?: str, timeout?: int` | `{"found": bool}` |
| `get_elements` | `selector: str, limit?: int` | `[{"tag": str, "text": str, "attrs": dict}]` (max 20) |

Tool class structure:
```python
class BrowserTool(Tool):
    name = "browser"
    description = "Control a web browser..."

    def __init__(self, manager: BrowserManager):
        self.manager = manager

    async def execute(self, action: str, **kwargs) -> str:
        page = await self.manager.get_page()
        handler = getattr(self, f"_action_{action}", None)
        if not handler:
            return json.dumps({"error": f"Unknown action: {action}"})
        return await handler(page, **kwargs)
```

Error handling per action:
- `TimeoutError` → `{"error": "Timeout waiting for selector", "selector": ...}`
- Element not found → `{"error": "Element not found", "selector": ...}`
- Navigation failure → `{"error": "Navigation failed", "url": ...}`

### Step 3: Tool Registration

**File:** `picobot/agent/loop.py`

- Try-import `playwright` at module level
- If available, create `BrowserManager` in `AgentLoop.__init__()` with config values
- Register `BrowserTool(self.browser_manager)` in default tools
- Add `browser_manager.close()` to cleanup in `process_direct()` finally block

**File:** `picobot/agent/subagent.py`

- Create independent `BrowserManager` per sub-agent
- Register `BrowserTool` for sub-agents
- Close browser in sub-agent cleanup

### Step 4: Configuration

**File:** `picobot/config/schema.py`

```python
class BrowserConfig(BaseModel):
    headless: bool = True
    timeout: int = 30000      # ms, default page timeout
    viewportWidth: int = 1280
    viewportHeight: int = 720
```

Add `browser: BrowserConfig = BrowserConfig()` to `ToolsConfig`.

### Step 5: Screenshot Storage

Screenshots saved to `~/.picobot/data/screenshots/{timestamp}.png`.
Tool returns both the file path and a truncated base64 preview.
Agent can reference screenshots in conversation or KB entries.

---

## Files to Create/Modify

| File | Action | Description |
|------|--------|-------------|
| `picobot/agent/tools/browser.py` | Create | BrowserManager + BrowserTool |
| `picobot/agent/loop.py` | Modify | Register BrowserTool, add cleanup |
| `picobot/agent/subagent.py` | Modify | Register BrowserTool for sub-agents |
| `picobot/config/schema.py` | Modify | Add BrowserConfig |
| `pyproject.toml` | Modify | Add `playwright` as optional dependency |
| `tests/test_browser.py` | Create | Browser tool tests |
| `tests/fixtures/test_page.html` | Create | Static HTML for browser tests |

---

## Testing

Use a local HTML fixture file (`file://` URL) for deterministic tests:

- BrowserManager lazy launch (page not created until first `get_page()`)
- BrowserManager cleanup (browser process terminates)
- Navigate to local file, verify title extraction
- Click button, verify DOM change via get_text
- Type into input field, verify value
- Screenshot returns non-empty base64
- get_text with and without selector
- get_elements returns correct structure
- evaluate runs JavaScript and returns result
- Selector not found returns error (not exception)
- Timeout returns error (not exception)
- Tool JSON schema validation
- Config defaults applied correctly

---

## Acceptance Criteria

- [ ] `BrowserTool` registers when playwright is importable, skipped otherwise
- [ ] Agent can navigate to a URL and report page title
- [ ] Agent can click elements and type text into inputs
- [ ] Screenshots return base64 data and save to disk
- [ ] Text extraction works with and without selectors
- [ ] JavaScript evaluation returns results
- [ ] get_elements returns structured DOM info
- [ ] Browser launches lazily (not on agent start)
- [ ] Browser closes cleanly on agent exit
- [ ] Errors return structured JSON (not Python exceptions)
- [ ] All existing tests still pass
- [ ] Ruff lint clean
