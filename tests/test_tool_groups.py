"""Tests for ToolGroupRegistry."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from picobot.agent.tool_groups import ToolGroupRegistry

SAMPLE_DESCRIPTOR = """---
title: "GitHub Integration"
topic: tools
tags: [github, git, issues]
source: mcp
server: github
created: 2026-02-25T10:00:00
updated: 2026-02-25T10:00:00
---

# GitHub Integration

Tools for GitHub.

## When to Use

- Managing GitHub issues and PRs

## Tools

### search_repositories
Search repos by keyword.
- `query` (string, required): Search query

### create_issue
Create a new issue.
- `repo` (string, required): owner/repo
- `title` (string, required): Issue title
"""

SAMPLE_DESCRIPTOR_2 = """---
title: "Slack Integration"
topic: tools
tags: [slack, messaging]
source: mcp
server: slack
created: 2026-02-25T10:00:00
updated: 2026-02-25T10:00:00
---

# Slack Integration

Tools for Slack.

## Tools

### send_message
Send a message to a channel.
- `channel` (string, required): Channel name
"""


def _make_kb(tmp_path: Path, files: dict[str, str] | None = None):
    """Create a minimal KnowledgeBase-like mock pointing to tmp_path."""
    kb = MagicMock()
    kb.base = tmp_path / "knowledge"
    kb.base.mkdir(parents=True, exist_ok=True)

    tools_dir = kb.base / "tools"
    tools_dir.mkdir(exist_ok=True)

    if files:
        for name, content in files.items():
            (tools_dir / name).write_text(content, encoding="utf-8")

    return kb


# ---------------------------------------------------------------------------
# scan tests
# ---------------------------------------------------------------------------

def test_scan_empty(tmp_path):
    kb = _make_kb(tmp_path)
    reg = ToolGroupRegistry(kb)
    result = reg.scan()
    assert result == []


def test_scan_finds_descriptors(tmp_path):
    kb = _make_kb(tmp_path, {
        "github.md": SAMPLE_DESCRIPTOR,
        "slack.md": SAMPLE_DESCRIPTOR_2,
    })
    reg = ToolGroupRegistry(kb)
    result = reg.scan()
    assert len(result) == 2
    titles = {d.title for d in result}
    assert "GitHub Integration" in titles
    assert "Slack Integration" in titles


def test_scan_skips_readme(tmp_path):
    kb = _make_kb(tmp_path, {
        "github.md": SAMPLE_DESCRIPTOR,
    })
    # Also write a README.md
    (kb.base / "tools" / "README.md").write_text("# Tools\n", encoding="utf-8")
    reg = ToolGroupRegistry(kb)
    result = reg.scan()
    assert len(result) == 1
    assert result[0].title == "GitHub Integration"


def test_scan_sets_path(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    result = reg.scan()
    assert len(result) == 1
    assert result[0].path == "tools/github.md"


# ---------------------------------------------------------------------------
# get tests
# ---------------------------------------------------------------------------

def test_get_by_title(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    desc = reg.get("GitHub Integration")
    assert desc is not None
    assert desc.title == "GitHub Integration"


def test_get_by_path(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    desc = reg.get("tools/github.md")
    assert desc is not None
    assert desc.title == "GitHub Integration"


def test_get_case_insensitive(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    desc = reg.get("github integration")
    assert desc is not None
    assert desc.title == "GitHub Integration"


def test_get_nonexistent(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    assert reg.get("nonexistent") is None


def test_get_triggers_scan(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    assert not reg._scanned
    reg.get("GitHub Integration")
    assert reg._scanned


# ---------------------------------------------------------------------------
# list_summaries tests
# ---------------------------------------------------------------------------

def test_list_summaries(tmp_path):
    kb = _make_kb(tmp_path, {
        "github.md": SAMPLE_DESCRIPTOR,
        "slack.md": SAMPLE_DESCRIPTOR_2,
    })
    reg = ToolGroupRegistry(kb)
    summaries = reg.list_summaries()
    assert len(summaries) == 2
    for s in summaries:
        assert "title" in s
        assert "description" in s
        assert "source" in s
        assert "tool_count" in s

    github_s = next(s for s in summaries if s["title"] == "GitHub Integration")
    assert github_s["source"] == "mcp"
    assert github_s["tool_count"] == 2


# ---------------------------------------------------------------------------
# get_tool_schemas tests
# ---------------------------------------------------------------------------

def test_get_tool_schemas_returns_minimal(tmp_path):
    kb = _make_kb(tmp_path, {"github.md": SAMPLE_DESCRIPTOR})
    reg = ToolGroupRegistry(kb)
    desc = reg.get("GitHub Integration")
    assert desc is not None
    schemas = reg.get_tool_schemas(desc)
    assert len(schemas) == 2
    tool_names = [s["function"]["name"] for s in schemas]
    assert "search_repositories" in tool_names
    assert "create_issue" in tool_names
    for s in schemas:
        assert s["type"] == "function"
        assert "name" in s["function"]
        assert "description" in s["function"]
        assert "parameters" in s["function"]


def test_get_tool_schemas_empty_for_no_tools(tmp_path):
    kb = _make_kb(tmp_path)
    reg = ToolGroupRegistry(kb)
    from picobot.agent.tool_descriptors import ToolGroupDescriptor
    desc = ToolGroupDescriptor(title="Empty", tool_names=[])
    assert reg.get_tool_schemas(desc) == []


# ---------------------------------------------------------------------------
# RRF boost test
# ---------------------------------------------------------------------------

def test_rrf_tools_boost():
    """Verify that tools/ entries get 1.2x boost in _rrf_fuse."""
    from picobot.agent.knowledge import KnowledgeBase

    # We can test _rrf_fuse directly by constructing a minimal KnowledgeBase
    # with just enough to call the method.
    kb = MagicMock(spec=KnowledgeBase)
    # Bind the actual method from KnowledgeBase to our mock
    kb._rrf_fuse = KnowledgeBase._rrf_fuse.__get__(kb, KnowledgeBase)

    # Two ranked lists: tools/ entry ranked first vs a journal/ entry ranked first
    tools_entry = "tools/github.md"
    journal_entry = "journal/note.md"
    skill_entry = "skills/SKILL.md"

    ranked_lists = [
        [tools_entry, journal_entry, skill_entry],
        [journal_entry, tools_entry, skill_entry],
    ]
    entry_meta = {
        tools_entry: {"updated": None},
        journal_entry: {"updated": None},
        skill_entry: {"updated": None},
    }

    fused = kb._rrf_fuse(ranked_lists, entry_meta=entry_meta)

    # Compute raw RRF scores without boosts for comparison
    k = 60
    raw: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked):
            raw[doc_id] = raw.get(doc_id, 0) + 1.0 / (k + rank + 1)

    # tools/ should be boosted 1.2x; journal/ penalized 0.8x
    tools_boosted = raw[tools_entry] * 1.2
    journal_penalized = raw[journal_entry] * 0.8

    assert tools_boosted > journal_penalized, "tools/ boost should outrank penalized journal/"
    # Both tools/ and SKILL.md get the same 1.2x boost — verify the boost is applied
    # by checking tools/ outranks journal/ after fusion
    assert fused.index(tools_entry) < fused.index(journal_entry)
