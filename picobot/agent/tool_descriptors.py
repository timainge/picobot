"""Tool group descriptor format and parser."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import yaml


@dataclass
class ToolGroupDescriptor:
    """Parsed tool group descriptor."""

    title: str
    tags: list[str] = field(default_factory=list)
    source: str = ""           # "mcp", "entry-point", "builtin"
    server: str | None = None  # MCP server name
    package: str | None = None  # pip package name
    skill: str | None = None   # companion skill name
    tool_names: list[str] = field(default_factory=list)
    path: str = ""             # relative KB path


def parse_tool_group(content: str) -> ToolGroupDescriptor:
    """Parse a tool group descriptor markdown file into a ToolGroupDescriptor."""
    fm_match = re.match(r"^---\n(.*?)\n---\n?(.*)", content, re.DOTALL)
    if not fm_match:
        return ToolGroupDescriptor(title="Unknown")

    try:
        fm = yaml.safe_load(fm_match.group(1)) or {}
    except yaml.YAMLError:
        fm = {}

    body = fm_match.group(2)

    # Extract tool names from ### headings under ## Tools section
    tool_names = []
    in_tools_section = False
    for line in body.splitlines():
        if line.strip().startswith("## Tools"):
            in_tools_section = True
            continue
        if in_tools_section and line.strip().startswith("## ") and not line.strip().startswith("## Tools"):
            break  # Left the Tools section
        if in_tools_section and line.strip().startswith("### "):
            name = line.strip().lstrip("#").strip()
            tool_names.append(name)

    return ToolGroupDescriptor(
        title=fm.get("title", "Unknown"),
        tags=fm.get("tags", []),
        source=fm.get("source", ""),
        server=fm.get("server"),
        package=fm.get("package"),
        skill=fm.get("skill"),
        tool_names=tool_names,
        path="",  # Set by caller
    )
