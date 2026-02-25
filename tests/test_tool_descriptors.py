"""Tests for tool group descriptor format and parser."""
from picobot.agent.tool_descriptors import ToolGroupDescriptor, parse_tool_group

SAMPLE_DESCRIPTOR = '''---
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

Tools for interacting with GitHub repositories.

## When to Use

- Creating or updating GitHub issues
- Reviewing pull requests

## Tools

### search_repositories
Search for GitHub repositories by keyword.
- `query` (string, required): Search query

### create_issue
Create a new issue in a repository.
- `repo` (string, required): owner/repo format
- `title` (string, required): Issue title

### get_file_contents
Read file contents from a repository.
- `repo` (string, required): owner/repo
- `path` (string, required): File path
'''


def test_parse_tool_group_basic():
    desc = parse_tool_group(SAMPLE_DESCRIPTOR)
    assert desc.title == "GitHub Integration"
    assert desc.source == "mcp"
    assert desc.server == "github"
    assert desc.skill == "github-workflows"
    assert "github" in desc.tags
    assert "pull-requests" in desc.tags


def test_parse_tool_names():
    desc = parse_tool_group(SAMPLE_DESCRIPTOR)
    assert desc.tool_names == ["search_repositories", "create_issue", "get_file_contents"]


def test_parse_missing_optional_fields():
    content = '''---
title: "Simple Tool"
topic: tools
tags: [test]
source: builtin
---

# Simple Tool

## Tools

### do_thing
Does a thing.
'''
    desc = parse_tool_group(content)
    assert desc.title == "Simple Tool"
    assert desc.server is None
    assert desc.package is None
    assert desc.skill is None
    assert desc.tool_names == ["do_thing"]


def test_parse_no_frontmatter():
    desc = parse_tool_group("Just plain text with no frontmatter.")
    assert desc.title == "Unknown"
    assert desc.tool_names == []


def test_tool_group_descriptor_defaults():
    desc = ToolGroupDescriptor(title="Test")
    assert desc.tags == []
    assert desc.source == ""
    assert desc.server is None
    assert desc.tool_names == []
