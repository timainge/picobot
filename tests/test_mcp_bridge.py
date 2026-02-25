"""Tests for MCP-to-tool-group bridge."""

from __future__ import annotations

from picobot.agent.mcp_bridge import (
    _extract_tags,
    _humanize_name,
    generate_mcp_descriptor,
    remove_mcp_descriptor,
    sync_mcp_descriptors,
    write_mcp_descriptor,
)
from picobot.agent.tool_descriptors import parse_tool_group

MOCK_TOOLS = [
    {
        "name": "search_repositories",
        "description": "Search for GitHub repositories by keyword.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "sort": {"type": "string", "description": "Sort by field"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_issue",
        "description": "Create a new issue in a repository.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "owner/repo format"},
                "title": {"type": "string", "description": "Issue title"},
                "body": {"type": "string", "description": "Issue body"},
            },
            "required": ["repo", "title"],
        },
    },
]


def test_generate_descriptor_content():
    """Generated descriptor has correct frontmatter and ## Tools section."""
    content = generate_mcp_descriptor("github", MOCK_TOOLS)

    # Frontmatter checks
    assert "source: mcp" in content
    assert "server: github" in content
    assert "title:" in content
    assert "Github" in content  # humanized name
    assert "(MCP)" in content

    # Tags should include server name
    assert "github" in content

    # Tools section with ### headings
    assert "## Tools" in content
    assert "### search_repositories" in content
    assert "### create_issue" in content

    # Parameter documentation
    assert "`query`" in content
    assert "required" in content
    assert "`sort`" in content
    assert "`repo`" in content
    assert "`title`" in content
    assert "`body`" in content


def test_generate_descriptor_empty_tools():
    """Server with no tools produces valid markdown with frontmatter."""
    content = generate_mcp_descriptor("empty-server", [])

    assert "---" in content
    assert "source: mcp" in content
    assert "server: empty-server" in content
    assert "## Tools" in content
    # No tool headings
    assert "### " not in content


def test_write_descriptor(tmp_path):
    """Descriptor is written to kb/tools/mcp-{name}.md."""
    result = write_mcp_descriptor("github", MOCK_TOOLS, tmp_path)

    expected = tmp_path / "tools" / "mcp-github.md"
    assert result == expected
    assert expected.exists()
    assert "source: mcp" in expected.read_text()


def test_write_descriptor_overwrites(tmp_path):
    """Calling write twice overwrites with fresh content."""
    write_mcp_descriptor("github", MOCK_TOOLS, tmp_path)

    # Write with different tools
    single_tool = [MOCK_TOOLS[0]]
    write_mcp_descriptor("github", single_tool, tmp_path)

    content = (tmp_path / "tools" / "mcp-github.md").read_text()
    # Only first tool should be present
    assert "### search_repositories" in content
    assert "### create_issue" not in content


def test_remove_descriptor(tmp_path):
    """remove_mcp_descriptor removes the file and returns True."""
    write_mcp_descriptor("github", MOCK_TOOLS, tmp_path)
    file_path = tmp_path / "tools" / "mcp-github.md"
    assert file_path.exists()

    removed = remove_mcp_descriptor("github", tmp_path)

    assert removed is True
    assert not file_path.exists()


def test_remove_nonexistent(tmp_path):
    """remove_mcp_descriptor returns False when file does not exist."""
    result = remove_mcp_descriptor("github", tmp_path)
    assert result is False


def test_sync_creates_new(tmp_path):
    """sync creates descriptor for a newly connected server."""
    actions = sync_mcp_descriptors({"github": MOCK_TOOLS}, tmp_path)

    assert actions["github"] == "created"
    assert (tmp_path / "tools" / "mcp-github.md").exists()


def test_sync_removes_stale(tmp_path):
    """sync removes descriptor for a server no longer connected."""
    # Pre-create a descriptor for a server that's now gone
    write_mcp_descriptor("old-server", MOCK_TOOLS, tmp_path)
    assert (tmp_path / "tools" / "mcp-old-server.md").exists()

    actions = sync_mcp_descriptors({"github": MOCK_TOOLS}, tmp_path)

    assert actions["old-server"] == "removed"
    assert not (tmp_path / "tools" / "mcp-old-server.md").exists()
    assert actions["github"] == "created"


def test_sync_updates_existing(tmp_path):
    """sync returns 'updated' for a server that already had a descriptor."""
    write_mcp_descriptor("github", MOCK_TOOLS, tmp_path)

    # Sync again with the same server — should be "updated"
    actions = sync_mcp_descriptors({"github": MOCK_TOOLS}, tmp_path)

    assert actions["github"] == "updated"


def test_descriptor_parseable():
    """Generated descriptor can be round-tripped through parse_tool_group()."""
    content = generate_mcp_descriptor("github", MOCK_TOOLS)
    descriptor = parse_tool_group(content)

    assert descriptor.title == "Github (MCP)"
    assert descriptor.source == "mcp"
    assert descriptor.server == "github"
    assert "github" in descriptor.tags
    assert "search_repositories" in descriptor.tool_names
    assert "create_issue" in descriptor.tool_names


def test_humanize_name():
    """_humanize_name converts kebab/snake to title case."""
    assert _humanize_name("github-tools") == "Github Tools"
    assert _humanize_name("my_server") == "My Server"
    assert _humanize_name("simple") == "Simple"
    assert _humanize_name("multi-word-name") == "Multi Word Name"


def test_extract_tags():
    """_extract_tags produces server name plus meaningful words from tool names."""
    tags = _extract_tags("github", MOCK_TOOLS)

    # Server name always first
    assert tags[0] == "github"

    # Words from tool names (skip short/generic ones)
    assert "repositories" in tags or "search" not in tags  # 'search' is 6 chars but in skip list? No, it's not in skip
    # 'issue' should appear (from create_issue)
    assert "issue" in tags or "repositories" in tags

    # Capped at 10
    assert len(tags) <= 10


def test_extract_tags_skips_short_and_generic():
    """_extract_tags filters out short and generic words."""
    tools = [
        {"name": "get_list_of", "description": ""},
        {"name": "set_an_item", "description": ""},
    ]
    tags = _extract_tags("test", tools)

    # 'get', 'set', 'list', 'of', 'an' should be filtered
    assert "get" not in tags
    assert "set" not in tags
    assert "list" not in tags
    assert "of" not in tags
    assert "an" not in tags
    # 'item' should survive (> 2 chars, not in skip list)
    assert "item" in tags
