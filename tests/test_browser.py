"""Tests for the browser tool (Playwright)."""

import json
from pathlib import Path

import pytest

# Skip entire module if playwright is not installed
pytest.importorskip("playwright")

from picobot.agent.tools.browser import PLAYWRIGHT_AVAILABLE, BrowserManager, BrowserTool

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "test_page.html"
FIXTURE_URL = f"file://{FIXTURE_PATH.resolve()}"


@pytest.fixture
async def manager():
    """Create a BrowserManager and ensure cleanup."""
    mgr = BrowserManager(headless=True)
    yield mgr
    await mgr.close()


@pytest.fixture
async def tool(manager):
    """Create a BrowserTool with a managed browser."""
    return BrowserTool(manager)


# ---------------------------------------------------------------------------
# BrowserManager tests
# ---------------------------------------------------------------------------


async def test_manager_lazy_launch():
    """Page is not created until first get_page() call."""
    mgr = BrowserManager(headless=True)
    assert not mgr.is_launched
    assert mgr._page is None
    assert mgr._browser is None
    await mgr.close()


async def test_manager_get_page(manager):
    """get_page() launches browser and returns a page."""
    page = await manager.get_page()
    assert page is not None
    assert manager.is_launched


async def test_manager_cleanup():
    """Browser process terminates on close."""
    mgr = BrowserManager(headless=True)
    await mgr.get_page()
    assert mgr.is_launched
    await mgr.close()
    assert not mgr.is_launched
    assert mgr._page is None
    assert mgr._browser is None
    assert mgr._playwright is None


async def test_manager_close_idempotent():
    """Closing an already-closed manager is safe."""
    mgr = BrowserManager(headless=True)
    await mgr.close()  # never launched
    await mgr.close()  # should not raise


# ---------------------------------------------------------------------------
# Navigate
# ---------------------------------------------------------------------------


async def test_navigate(tool):
    """Navigate to local fixture and verify title."""
    result = json.loads(await tool.execute(action="navigate", url=FIXTURE_URL))
    assert result["title"] == "Picobot Test Page"
    assert "test_page.html" in result["url"]


async def test_navigate_missing_url(tool):
    """Navigate without url returns error."""
    result = json.loads(await tool.execute(action="navigate"))
    assert "error" in result


# ---------------------------------------------------------------------------
# Click
# ---------------------------------------------------------------------------


async def test_click_button(tool):
    """Click a button and verify DOM change via get_text."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="click", selector="#click-btn"))
    assert result["clicked"] == "#click-btn"

    # Verify the DOM changed
    text_result = json.loads(await tool.execute(action="get_text", selector="#output"))
    assert "Button was clicked!" in text_result["text"]


async def test_click_missing_selector(tool):
    """Click without selector returns error."""
    result = json.loads(await tool.execute(action="click"))
    assert "error" in result


# ---------------------------------------------------------------------------
# Type
# ---------------------------------------------------------------------------


async def test_type_into_input(tool):
    """Type text into an input field."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="type", selector="#text-input", text="hello world"))
    assert result["typed"] == "hello world"
    assert result["into"] == "#text-input"

    # Verify the value was set
    val_result = json.loads(await tool.execute(action="evaluate", expression="document.getElementById('text-input').value"))
    assert val_result["result"] == "hello world"


async def test_type_missing_text(tool):
    """Type without text returns error."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="type", selector="#text-input"))
    assert "error" in result


# ---------------------------------------------------------------------------
# Screenshot
# ---------------------------------------------------------------------------


async def test_screenshot(tool):
    """Screenshot returns non-empty base64 and saves file."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="screenshot"))

    assert "screenshot" in result
    assert result["screenshot"].startswith("base64:")
    assert result["size"] > 0
    assert Path(result["path"]).exists()


async def test_screenshot_full_page(tool):
    """Full page screenshot works."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="screenshot", fullPage=True))
    assert result["size"] > 0


# ---------------------------------------------------------------------------
# Get Text
# ---------------------------------------------------------------------------


async def test_get_text_full_page(tool):
    """Get text of entire page body."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="get_text"))
    assert "Test Page" in result["text"]
    assert "This is a test page" in result["text"]
    assert result["truncated"] is False


async def test_get_text_with_selector(tool):
    """Get text of a specific element."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="get_text", selector="#description"))
    assert result["text"] == "This is a test page for browser tool testing."


# ---------------------------------------------------------------------------
# Evaluate
# ---------------------------------------------------------------------------


async def test_evaluate(tool):
    """Evaluate JavaScript and return result."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="evaluate", expression="2 + 3"))
    assert result["result"] == 5


async def test_evaluate_dom(tool):
    """Evaluate JavaScript that reads the DOM."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="evaluate", expression="document.title"))
    assert result["result"] == "Picobot Test Page"


async def test_evaluate_missing_expression(tool):
    """Evaluate without expression returns error."""
    result = json.loads(await tool.execute(action="evaluate"))
    assert "error" in result


# ---------------------------------------------------------------------------
# Select
# ---------------------------------------------------------------------------


async def test_select(tool):
    """Select a dropdown option."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="select", selector="#color-select", value="green"))
    assert result["selected"] == "green"

    # Verify selected value
    val_result = json.loads(await tool.execute(action="evaluate", expression="document.getElementById('color-select').value"))
    assert val_result["result"] == "green"


# ---------------------------------------------------------------------------
# Wait For
# ---------------------------------------------------------------------------


async def test_wait_for_visible(tool):
    """Wait for a visible element."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="wait_for", selector="#heading", state="visible"))
    assert result["found"] is True


async def test_wait_for_hidden(tool):
    """Wait for a hidden element."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="wait_for", selector="#hidden-element", state="hidden"))
    assert result["found"] is True


async def test_wait_for_timeout(tool):
    """Wait for non-existent element returns timeout error."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="wait_for", selector="#does-not-exist", timeout=500))
    assert "error" in result


async def test_wait_for_missing_selector(tool):
    """Wait for without selector returns error."""
    result = json.loads(await tool.execute(action="wait_for"))
    assert "error" in result


# ---------------------------------------------------------------------------
# Get Elements
# ---------------------------------------------------------------------------


async def test_get_elements(tool):
    """Get elements returns correct structure."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="get_elements", selector=".item"))
    assert len(result) == 3
    assert result[0]["tag"] == "li"
    assert result[0]["text"] == "Item One"
    assert result[0]["attrs"]["data-id"] == "1"


async def test_get_elements_with_limit(tool):
    """Get elements respects limit parameter."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="get_elements", selector=".item", limit=2))
    assert len(result) == 2


async def test_get_elements_no_match(tool):
    """Get elements with no matches returns empty list."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="get_elements", selector=".nonexistent"))
    assert result == []


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


async def test_unknown_action(tool):
    """Unknown action returns error JSON."""
    result = json.loads(await tool.execute(action="fly"))
    assert "error" in result
    assert "Unknown action" in result["error"]


async def test_selector_not_found_click(tool):
    """Click on non-existent selector returns error (not exception)."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="click", selector="#nonexistent", timeout=500))
    assert "error" in result


async def test_selector_not_found_type(tool):
    """Type into non-existent selector returns error (not exception)."""
    await tool.execute(action="navigate", url=FIXTURE_URL)
    result = json.loads(await tool.execute(action="type", selector="#nonexistent", text="test", timeout=500))
    assert "error" in result


# ---------------------------------------------------------------------------
# Tool schema and registration
# ---------------------------------------------------------------------------


def test_tool_schema():
    """Tool JSON schema has required fields."""
    mgr = BrowserManager()
    tool = BrowserTool(mgr)
    schema = tool.to_schema()
    assert schema["type"] == "function"
    assert schema["function"]["name"] == "browser"
    assert "action" in schema["function"]["parameters"]["properties"]
    assert "action" in schema["function"]["parameters"]["required"]


def test_playwright_available():
    """PLAYWRIGHT_AVAILABLE is True when playwright is importable."""
    assert PLAYWRIGHT_AVAILABLE is True


# ---------------------------------------------------------------------------
# Config defaults
# ---------------------------------------------------------------------------


def test_browser_config_defaults():
    """BrowserConfig has correct defaults."""
    from picobot.config.schema import BrowserConfig
    cfg = BrowserConfig()
    assert cfg.headless is True
    assert cfg.timeout == 30000
    assert cfg.viewportWidth == 1280
    assert cfg.viewportHeight == 720


def test_tools_config_has_browser():
    """ToolsConfig includes browser config."""
    from picobot.config.schema import ToolsConfig
    tc = ToolsConfig()
    assert hasattr(tc, "browser")
    assert tc.browser.headless is True
