"""Tests for entry point plugin discovery."""
from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

from picobot.agent.plugins import discover_tool_plugins, list_plugin_info
from picobot.agent.tools.base import Tool

# --- Mock Tool classes for testing ---

class MockValidTool(Tool):
    """A valid tool for testing."""

    @property
    def name(self) -> str:
        return "mock_tool"

    @property
    def description(self) -> str:
        return "A mock tool"

    @property
    def parameters(self) -> dict[str, Any]:
        return {"type": "object", "properties": {}}

    async def execute(self, **kwargs) -> str:
        return "mock result"


class MockAnotherTool(Tool):
    """Another valid tool."""

    @property
    def name(self) -> str:
        return "another_tool"

    @property
    def description(self) -> str:
        return "Another mock tool"

    @property
    def parameters(self) -> dict[str, Any]:
        return {"type": "object", "properties": {}}

    async def execute(self, **kwargs) -> str:
        return "another result"


class NotATool:
    """Not a Tool subclass — should be skipped."""
    pass


def _make_entry_point(name: str, load_result):
    """Create a mock entry point."""
    ep = MagicMock()
    ep.name = name
    ep.value = f"mock_package.{name}:Class"
    if isinstance(load_result, Exception):
        ep.load = MagicMock(side_effect=load_result)
    else:
        ep.load = MagicMock(return_value=load_result)
    return ep


def test_discover_valid_plugins():
    """Valid Tool subclasses should be discovered."""
    eps = [
        _make_entry_point("tool_a", MockValidTool),
        _make_entry_point("tool_b", MockAnotherTool),
    ]
    with patch("picobot.agent.plugins.entry_points", return_value=eps):
        tools = discover_tool_plugins()

    assert len(tools) == 2
    assert MockValidTool in tools
    assert MockAnotherTool in tools


def test_discover_skips_disabled():
    """Disabled plugins should be skipped."""
    eps = [
        _make_entry_point("tool_a", MockValidTool),
        _make_entry_point("tool_b", MockAnotherTool),
    ]
    with patch("picobot.agent.plugins.entry_points", return_value=eps):
        tools = discover_tool_plugins(disabled=["tool_b"])

    assert len(tools) == 1
    assert MockValidTool in tools


def test_discover_skips_non_tool():
    """Entry points that don't point to Tool subclasses should be skipped."""
    eps = [
        _make_entry_point("valid", MockValidTool),
        _make_entry_point("invalid", NotATool),
    ]
    with patch("picobot.agent.plugins.entry_points", return_value=eps):
        tools = discover_tool_plugins()

    assert len(tools) == 1
    assert MockValidTool in tools


def test_discover_handles_import_error():
    """Failed imports should produce warning, not crash."""
    eps = [
        _make_entry_point("good", MockValidTool),
        _make_entry_point("bad", ImportError("module not found")),
    ]
    with patch("picobot.agent.plugins.entry_points", return_value=eps):
        tools = discover_tool_plugins()

    assert len(tools) == 1
    assert MockValidTool in tools


def test_discover_no_plugins():
    """No entry points should return empty list."""
    with patch("picobot.agent.plugins.entry_points", return_value=[]):
        tools = discover_tool_plugins()

    assert tools == []


def test_discover_entry_points_failure():
    """If entry_points() itself fails, return empty list."""
    with patch("picobot.agent.plugins.entry_points", side_effect=Exception("broken")):
        tools = discover_tool_plugins()

    assert tools == []


def test_list_plugin_info_valid():
    """list_plugin_info should return metadata for each plugin."""
    eps = [
        _make_entry_point("tool_a", MockValidTool),
        _make_entry_point("bad", ImportError("missing")),
    ]
    with patch("picobot.agent.plugins.entry_points", return_value=eps):
        info = list_plugin_info()

    assert len(info) == 2
    assert info[0]["name"] == "tool_a"
    assert info[0]["loaded"] is True
    assert info[0]["error"] is None
    assert info[1]["name"] == "bad"
    assert info[1]["loaded"] is False
    assert "missing" in info[1]["error"]


def test_list_plugin_info_empty():
    """No plugins should return empty list."""
    with patch("picobot.agent.plugins.entry_points", return_value=[]):
        info = list_plugin_info()

    assert info == []
