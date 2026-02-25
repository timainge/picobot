"""Tests for ToolSearchTool — dynamic tool discovery via KB search."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from picobot.agent.tool_groups import ToolGroupRegistry
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.tool_search import ToolSearchTool

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_tool(tg_registry: ToolGroupRegistry | None = None, tool_registry: ToolRegistry | None = None) -> ToolSearchTool:
    tg_reg = tg_registry or MagicMock(spec=ToolGroupRegistry)
    tr = tool_registry or ToolRegistry()
    return ToolSearchTool(tool_group_registry=tg_reg, tool_registry=tr)


GITHUB_DESCRIPTOR = """---
title: "GitHub Integration"
topic: tools
tags: [github, git, issues, pull-requests]
source: mcp
server: github
skill: github-workflows
created: 2026-02-25T10:00:00
updated: 2026-02-25T10:00:00
---

# GitHub Integration

Tools for interacting with GitHub.

## When to Use

- Managing GitHub issues and PRs

## Tools

### search_repositories
Search for GitHub repositories.
- `query` (string, required): Search query

### create_issue
Create a new issue.
- `repo` (string, required): owner/repo
- `title` (string, required): Issue title
"""

FIRECRAWL_DESCRIPTOR = """---
title: "Firecrawl Web Scraping"
topic: tools
tags: [web, scraping, crawling]
source: entry-point
package: picobot-firecrawl
created: 2026-02-25T10:00:00
updated: 2026-02-25T10:00:00
---

# Firecrawl Web Scraping

Web scraping and crawling tools.

## When to Use

- Scraping web pages for content

## Tools

### scrape_url
Scrape a URL.
- `url` (string, required): URL to scrape

### search_web
Search the web.
- `query` (string, required): Search query
"""


@pytest.fixture
def kb_with_tools(tmp_path):
    """Set up a KnowledgeBase with tool group descriptors."""
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    tools_dir = tmp_path / "knowledge" / "tools"
    (tools_dir / "github.md").write_text(GITHUB_DESCRIPTOR, encoding="utf-8")
    (tools_dir / "firecrawl.md").write_text(FIRECRAWL_DESCRIPTOR, encoding="utf-8")

    kb._invalidate_fts()
    return kb


@pytest.fixture
def tool_search_with_real_kb(kb_with_tools):
    """ToolSearchTool backed by a real KB and ToolGroupRegistry."""
    tg_registry = ToolGroupRegistry(kb_with_tools)
    tool_registry = ToolRegistry()
    return ToolSearchTool(tool_group_registry=tg_registry, tool_registry=tool_registry)


# ---------------------------------------------------------------------------
# 1. Schema tests
# ---------------------------------------------------------------------------


def test_tool_search_schema():
    """name, description, and parameters are correct."""
    tool = _make_tool()
    assert tool.name == "tool_search"
    assert "additional tools" in tool.description.lower() or "search" in tool.description.lower()
    params = tool.parameters
    assert params["type"] == "object"
    assert "query" in params["properties"]
    assert "query" in params["required"]


# ---------------------------------------------------------------------------
# 2. Empty query
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_empty_query():
    """Empty query returns an error."""
    tool = _make_tool()
    result = await tool.execute(query="")
    assert result.startswith("Error")


# ---------------------------------------------------------------------------
# 3. No results
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_no_results(tmp_path):
    """Search with no matching entries returns the expected message."""
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()
    # tools/ dir exists but is empty (only README)
    kb._invalidate_fts()

    tg_registry = ToolGroupRegistry(kb)
    tool = ToolSearchTool(tool_group_registry=tg_registry, tool_registry=ToolRegistry())

    result = await tool.execute(query="some obscure query xyz")
    assert "No matching tool groups found" in result


# ---------------------------------------------------------------------------
# 4. Finds groups
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_finds_groups(tool_search_with_real_kb):
    """Search finds tool group descriptors in the tools/ topic."""
    result = await tool_search_with_real_kb.execute(query="github issues pull requests")
    assert "GitHub Integration" in result


# ---------------------------------------------------------------------------
# 5. Reports tool names
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_reports_tool_names(tool_search_with_real_kb):
    """Result includes tool names from the descriptor."""
    result = await tool_search_with_real_kb.execute(query="github repositories issues")
    assert "search_repositories" in result or "create_issue" in result


# ---------------------------------------------------------------------------
# 6. Reports source
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_reports_source(tool_search_with_real_kb):
    """Result includes the source (mcp, entry-point, etc.)."""
    result = await tool_search_with_real_kb.execute(query="github issues")
    assert "mcp" in result or "entry-point" in result


# ---------------------------------------------------------------------------
# 7. Deduplicates — second search same group doesn't re-load
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_deduplicates(tool_search_with_real_kb):
    """Calling search twice for the same group only loads it once."""
    await tool_search_with_real_kb.execute(query="github issues")
    loaded_after_first = set(tool_search_with_real_kb._loaded_groups)
    assert len(loaded_after_first) > 0

    # Second call with same query
    result2 = await tool_search_with_real_kb.execute(query="github issues")
    # No additional groups should have been loaded
    assert tool_search_with_real_kb._loaded_groups == loaded_after_first
    # Result should not say "loaded N new group(s)" since already loaded
    assert "loaded" not in result2 or "0 new group" in result2 or "loaded" not in result2


# ---------------------------------------------------------------------------
# 8. Companion skill mentioned
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_companion_skill(tool_search_with_real_kb):
    """Result mentions companion skill when the descriptor has one."""
    result = await tool_search_with_real_kb.execute(query="github issues pull requests")
    assert "github-workflows" in result
    assert "Companion skill" in result


# ---------------------------------------------------------------------------
# 9. Respects top_k
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_tool_search_respects_top_k(tool_search_with_real_kb):
    """top_k=1 returns at most 1 result group."""
    # Search broadly enough to potentially match both descriptors
    result = await tool_search_with_real_kb.execute(query="tools scraping github web", top_k=1)
    # Count "- **" lines (one per group)
    group_lines = [line for line in result.splitlines() if line.startswith("- **")]
    assert len(group_lines) <= 1


# ---------------------------------------------------------------------------
# 10. Registered in AgentLoop
# ---------------------------------------------------------------------------


def test_tool_search_registered_in_loop(tmp_path):
    """AgentLoop has tool_search in its tool registry."""
    from picobot.agent.loop import AgentLoop
    from picobot.session.manager import SessionManager

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "skills").mkdir(exist_ok=True)

    session_mgr = SessionManager(workspace)
    session_mgr.sessions_dir = tmp_path / "sessions"
    session_mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

    provider = MagicMock()
    provider.get_default_model.return_value = "test-model"

    loop = AgentLoop(
        provider=provider,
        workspace=workspace,
        session_manager=session_mgr,
    )
    assert "tool_search" in loop.tools
    assert isinstance(loop.tool_group_registry, ToolGroupRegistry)
