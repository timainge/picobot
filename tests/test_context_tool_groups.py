"""Tests for tool group summaries in the system prompt."""

import pytest


@pytest.fixture
def workspace_with_tools(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    (tmp_path / "skills").mkdir()
    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    tools_dir = tmp_path / "knowledge" / "tools"
    (tools_dir / "github.md").write_text("""---
title: "GitHub Integration"
topic: tools
tags: [github, git]
source: mcp
server: github
---

# GitHub Integration

Tools for GitHub.

## Tools

### search_repositories
Search repos.

### create_issue
Create issues.
""")
    return tmp_path


@pytest.fixture
def workspace_no_tools(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    (tmp_path / "skills").mkdir()
    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()
    return tmp_path


def test_system_prompt_includes_tool_groups(workspace_with_tools):
    """System prompt includes Available Tool Groups section when tools/ descriptors exist."""
    from picobot.agent.context import ContextBuilder

    builder = ContextBuilder(workspace_with_tools)
    prompt = builder.build_system_prompt()
    assert "Available Tool Groups" in prompt
    assert "GitHub Integration" in prompt


def test_system_prompt_no_tool_groups(workspace_no_tools):
    """No Available Tool Groups section when tools/ has no descriptors."""
    from picobot.agent.context import ContextBuilder

    builder = ContextBuilder(workspace_no_tools)
    prompt = builder.build_system_prompt()
    assert "Available Tool Groups" not in prompt


def test_system_prompt_tool_group_metadata(workspace_with_tools):
    """Source and tool count appear in the summary line."""
    from picobot.agent.context import ContextBuilder

    builder = ContextBuilder(workspace_with_tools)
    prompt = builder.build_system_prompt()
    # source: mcp and 2 tools (search_repositories, create_issue)
    assert "source: mcp" in prompt
    assert "2 tools" in prompt


def test_system_prompt_tool_search_guidance(workspace_with_tools):
    """Usage hint for tool_search is present when tool groups are listed."""
    from picobot.agent.context import ContextBuilder

    builder = ContextBuilder(workspace_with_tools)
    prompt = builder.build_system_prompt()
    assert "tool_search" in prompt


def test_tool_groups_after_kb_section(workspace_with_tools):
    """Available Tool Groups section appears after the Knowledge Base section."""
    from picobot.agent.context import ContextBuilder

    builder = ContextBuilder(workspace_with_tools)
    prompt = builder.build_system_prompt()
    kb_pos = prompt.find("# Knowledge Base")
    tg_pos = prompt.find("# Available Tool Groups")
    assert kb_pos != -1, "Knowledge Base section missing"
    assert tg_pos != -1, "Available Tool Groups section missing"
    assert tg_pos > kb_pos, "Tool groups should appear after Knowledge Base section"
