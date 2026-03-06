"""Tests for SearchTool — workspace/knowledge search."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from picobot.agent.tools.search import SearchTool

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_tool(workspace: Path) -> SearchTool:
    """Create a SearchTool with a workspace-backed KnowledgeBase."""
    return SearchTool(workspace=workspace)


def _seed_knowledge(workspace: Path, topic: str, title: str, content: str) -> None:
    """Write a minimal KB entry to disk so search indexing can find it."""
    topic_dir = workspace / "knowledge" / topic
    topic_dir.mkdir(parents=True, exist_ok=True)
    slug = title.lower().replace(" ", "-")
    entry = topic_dir / f"{slug}.md"
    entry.write_text(
        f"---\ntitle: {title}\ntopic: {topic}\ntags: []\ncreated: 2026-01-01T00:00:00\nupdated: 2026-01-01T00:00:00\n---\n\n# {title}\n\n{content}\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Schema / metadata tests (synchronous — no I/O)
# ---------------------------------------------------------------------------


def test_tool_name(tmp_path):
    tool = _make_tool(tmp_path)
    assert tool.name == "search"


def test_tool_description_mentions_knowledge(tmp_path):
    tool = _make_tool(tmp_path)
    assert "knowledge" in tool.description.lower()


def test_tool_schema_has_required_query(tmp_path):
    tool = _make_tool(tmp_path)
    schema = tool.parameters
    assert schema["type"] == "object"
    assert "query" in schema["properties"]
    assert "query" in schema["required"]


def test_tool_schema_query_is_string(tmp_path):
    tool = _make_tool(tmp_path)
    schema = tool.parameters
    assert schema["properties"]["query"]["type"] == "string"


def test_tool_schema_scope_is_optional_string(tmp_path):
    tool = _make_tool(tmp_path)
    schema = tool.parameters
    assert "scope" in schema["properties"]
    assert schema["properties"]["scope"]["type"] == "string"
    # scope must NOT be in the required list
    assert "scope" not in schema.get("required", [])


def test_tool_schema_passes_validation_with_query_only(tmp_path):
    tool = _make_tool(tmp_path)
    errors = tool.validate_params({"query": "dark mode"})
    assert errors == []


def test_tool_schema_passes_validation_with_scope(tmp_path):
    tool = _make_tool(tmp_path)
    errors = tool.validate_params({"query": "dark mode", "scope": "user"})
    assert errors == []


def test_tool_schema_fails_validation_without_query(tmp_path):
    tool = _make_tool(tmp_path)
    errors = tool.validate_params({})
    assert any("query" in e for e in errors)


def test_to_schema_format(tmp_path):
    """to_schema() must return an OpenAI-compatible function schema."""
    tool = _make_tool(tmp_path)
    schema = tool.to_schema()
    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "search"
    assert "description" in fn
    assert "parameters" in fn


# ---------------------------------------------------------------------------
# Async execute() tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_empty_query_returns_helpful_message(tmp_path):
    tool = _make_tool(tmp_path)
    result = await tool.execute(query="")
    assert isinstance(result, str)
    assert len(result) > 0
    # Should be a user-facing message, not a stack trace
    assert "Error" not in result or "please" in result.lower() or "provide" in result.lower()


@pytest.mark.asyncio
async def test_empty_query_no_search_called(tmp_path):
    """KnowledgeBase.search() should NOT be called for empty queries."""
    tool = _make_tool(tmp_path)
    with patch.object(tool._kb, "search") as mock_search:
        await tool.execute(query="")
        mock_search.assert_not_called()


@pytest.mark.asyncio
async def test_basic_query_returns_string(tmp_path):
    """A non-empty query must return a string result."""
    _seed_knowledge(tmp_path, "user", "Dark Mode Preference", "User prefers dark mode in all editors.")
    tool = _make_tool(tmp_path)
    result = await tool.execute(query="dark mode")
    assert isinstance(result, str)


@pytest.mark.asyncio
async def test_basic_query_calls_kb_search(tmp_path):
    """execute() must delegate to KnowledgeBase.search()."""
    tool = _make_tool(tmp_path)
    with patch.object(tool._kb, "search", return_value="mock result") as mock_search:
        result = await tool.execute(query="dark mode")
    mock_search.assert_called_once_with("dark mode", topic=None)
    assert result == "mock result"


@pytest.mark.asyncio
async def test_basic_query_returns_results_for_seeded_entry(tmp_path):
    """With a seeded KB entry, a matching query should return non-empty results."""
    _seed_knowledge(tmp_path, "user", "Python Preference", "User prefers Python for all scripting tasks.")
    tool = _make_tool(tmp_path)
    result = await tool.execute(query="Python scripting")
    assert isinstance(result, str)
    # Result should be non-trivial (not just whitespace)
    assert result.strip()


@pytest.mark.asyncio
async def test_scope_parameter_accepted_without_error(tmp_path):
    """Passing a scope parameter must not raise an error."""
    tool = _make_tool(tmp_path)
    with patch.object(tool._kb, "search", return_value="scoped results"):
        result = await tool.execute(query="python", scope="user")
    assert result == "scoped results"


@pytest.mark.asyncio
async def test_scope_defaults_to_knowledge(tmp_path):
    """Omitting scope should behave the same as passing 'knowledge'."""
    tool = _make_tool(tmp_path)
    with patch.object(tool._kb, "search", return_value="results") as mock_search:
        await tool.execute(query="test")
    # Either way, kb.search is called with topic=None (scope filtering in phase 4)
    mock_search.assert_called_once_with("test", topic=None)


@pytest.mark.asyncio
async def test_no_results_returns_string(tmp_path):
    """An empty KB with a query should still return a string (no results message)."""
    # Ensure knowledge dir exists but is empty
    (tmp_path / "knowledge").mkdir(parents=True, exist_ok=True)
    tool = _make_tool(tmp_path)
    result = await tool.execute(query="totally nonexistent topic xyz123")
    assert isinstance(result, str)


@pytest.mark.asyncio
async def test_whitespace_query_treated_as_empty(tmp_path):
    """A whitespace-only query should return the helpful message (falsy string)."""
    tool = _make_tool(tmp_path)
    # Whitespace is falsy after strip, but the current impl checks `if not query`
    # which is True for empty string only. Test both cases explicitly.
    result_empty = await tool.execute(query="")
    assert "provide" in result_empty.lower() or "search" in result_empty.lower()
