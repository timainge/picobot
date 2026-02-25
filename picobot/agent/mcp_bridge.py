"""Bridge between MCP servers and KB tool group descriptors."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)


def generate_mcp_descriptor(
    server_name: str,
    tool_defs: list[dict],
    server_config: dict | None = None,
) -> str:
    """Generate a tool group descriptor markdown string from MCP tool definitions.

    Args:
        server_name: Name of the MCP server (e.g. "github")
        tool_defs: List of MCP tool definition dicts, each with:
            - name (str)
            - description (str)
            - inputSchema (dict with "properties", "required")
        server_config: Optional server config dict for metadata

    Returns:
        Complete markdown string with YAML frontmatter and tool documentation.
    """
    tags = _extract_tags(server_name, tool_defs)
    now = datetime.now().isoformat(timespec="seconds")

    frontmatter = {
        "title": f"{_humanize_name(server_name)} (MCP)",
        "topic": "tools",
        "tags": tags,
        "source": "mcp",
        "server": server_name,
        "created": now,
        "updated": now,
    }

    fm_str = yaml.dump(frontmatter, default_flow_style=False, sort_keys=False).strip()

    lines = [
        "---",
        fm_str,
        "---",
        "",
        f"# {_humanize_name(server_name)} (MCP)",
        "",
        f"Tools provided by the `{server_name}` MCP server.",
        "",
        "## When to Use",
        "",
    ]

    for td in tool_defs[:5]:
        desc = td.get("description", "").split(".")[0]
        if desc:
            lines.append(f"- {desc}")

    lines.extend(["", "## Tools", ""])

    for td in tool_defs:
        tool_name = td["name"]
        desc = td.get("description", "No description")
        lines.append(f"### {tool_name}")
        lines.append(desc)

        schema = td.get("inputSchema", {})
        props = schema.get("properties", {})
        required = set(schema.get("required", []))

        for param_name, param_info in props.items():
            param_type = param_info.get("type", "any")
            param_desc = param_info.get("description", "")
            req_label = ", required" if param_name in required else ""
            lines.append(f"- `{param_name}` ({param_type}{req_label}): {param_desc}")

        lines.append("")

    return "\n".join(lines)


def write_mcp_descriptor(
    server_name: str,
    tool_defs: list[dict],
    kb_base: Path,
    server_config: dict | None = None,
) -> Path:
    """Generate and write an MCP tool group descriptor to the KB tools/ topic.

    Args:
        server_name: MCP server name
        tool_defs: MCP tool definitions
        kb_base: Path to knowledge base root (e.g. ~/.picobot/workspace/knowledge)
        server_config: Optional server config

    Returns:
        Path to the written descriptor file.
    """
    content = generate_mcp_descriptor(server_name, tool_defs, server_config)

    tools_dir = kb_base / "tools"
    tools_dir.mkdir(parents=True, exist_ok=True)

    file_path = tools_dir / f"mcp-{server_name}.md"
    file_path.write_text(content, encoding="utf-8")

    logger.info("Wrote MCP descriptor for '%s' to %s", server_name, file_path)
    return file_path


def remove_mcp_descriptor(server_name: str, kb_base: Path) -> bool:
    """Remove an MCP server's tool group descriptor.

    Returns True if a file was removed, False if it didn't exist.
    """
    file_path = kb_base / "tools" / f"mcp-{server_name}.md"
    if file_path.exists():
        file_path.unlink()
        logger.info("Removed MCP descriptor for '%s'", server_name)
        return True
    return False


def sync_mcp_descriptors(
    connected_servers: dict[str, list[dict]],
    kb_base: Path,
) -> dict[str, str]:
    """Sync all MCP descriptors: write for connected servers, remove stale ones.

    Args:
        connected_servers: {server_name: tool_defs} for each connected server
        kb_base: Knowledge base root path

    Returns:
        Dict of {server_name: "created"|"updated"|"removed"} actions taken.
    """
    tools_dir = kb_base / "tools"
    actions: dict[str, str] = {}

    for server_name, tool_defs in connected_servers.items():
        file_path = tools_dir / f"mcp-{server_name}.md"
        existed = file_path.exists()
        write_mcp_descriptor(server_name, tool_defs, kb_base)
        actions[server_name] = "updated" if existed else "created"

    if tools_dir.exists():
        for f in tools_dir.glob("mcp-*.md"):
            server = f.stem.removeprefix("mcp-")
            if server not in connected_servers:
                f.unlink()
                actions[server] = "removed"
                logger.info("Removed stale descriptor for '%s'", server)

    return actions


def _humanize_name(server_name: str) -> str:
    """Convert server_name like 'github-tools' to 'Github Tools'."""
    return server_name.replace("-", " ").replace("_", " ").title()


def _extract_tags(server_name: str, tool_defs: list[dict]) -> list[str]:
    """Extract meaningful tags from server name and tool names/descriptions."""
    tags = [server_name]

    name_words: set[str] = set()
    for td in tool_defs:
        parts = td["name"].replace("_", " ").replace("-", " ").lower().split()
        name_words.update(parts)

    skip = {"get", "set", "list", "create", "update", "delete", "the", "a", "an", "is", "to", "of"}
    tags.extend(sorted(w for w in name_words if len(w) > 2 and w not in skip and w != server_name))

    return tags[:10]
