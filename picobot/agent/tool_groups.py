"""Tool group registry for discoverable tool group descriptors."""

from __future__ import annotations

from loguru import logger

from picobot.agent.knowledge import WorkspaceIndex
from picobot.agent.tool_descriptors import ToolGroupDescriptor, parse_tool_group


class ToolGroupRegistry:
    """Registry for tool group descriptors. Scans tools/ KB topic, resolves schemas."""

    def __init__(self, index: WorkspaceIndex, mcp_manager: object | None = None):
        self._kb = index
        self._mcp_manager = mcp_manager  # MCPClientManager, typed as object to avoid circular import
        self._loaded_groups: dict[str, ToolGroupDescriptor] = {}  # path -> descriptor
        self._scanned = False

    def scan(self) -> list[ToolGroupDescriptor]:
        """Scan the tools/ KB topic and parse all .md files into descriptors.

        Returns list of parsed ToolGroupDescriptor objects.
        Caches results in self._loaded_groups.
        """
        tools_dir = self._kb.base / "tools"
        if not tools_dir.is_dir():
            logger.debug("tools/ topic not found in KB — no descriptors to scan")
            self._scanned = True
            return []

        self._loaded_groups = {}
        for md_file in sorted(tools_dir.glob("*.md")):
            if md_file.name == "README.md":
                continue
            rel_path = str(md_file.relative_to(self._kb.base))
            try:
                content = md_file.read_text(encoding="utf-8")
                descriptor = parse_tool_group(content)
                descriptor.path = rel_path
                self._loaded_groups[rel_path] = descriptor
                logger.debug(f"Loaded tool group descriptor: {rel_path} ({descriptor.title})")
            except Exception as e:
                logger.warning(f"Failed to parse tool group descriptor {rel_path}: {e}")

        self._scanned = True
        logger.info(f"Scanned {len(self._loaded_groups)} tool group descriptor(s)")
        return list(self._loaded_groups.values())

    def get(self, name: str) -> ToolGroupDescriptor | None:
        """Get a descriptor by title (case-insensitive) or by KB path.

        Triggers scan() if not yet scanned.
        """
        if not self._scanned:
            self.scan()

        # Try exact path match first
        if name in self._loaded_groups:
            return self._loaded_groups[name]

        # Case-insensitive title match
        name_lower = name.lower()
        for descriptor in self._loaded_groups.values():
            if descriptor.title.lower() == name_lower:
                return descriptor

        return None

    def get_tool_schemas(self, descriptor: ToolGroupDescriptor) -> list[dict]:
        """Get OpenAI-format tool schemas for a tool group.

        Delegates to the appropriate source:
        - source="mcp" -> resolves from MCPClientManager
        - source="entry-point" -> resolves from pip entry point plugins
        - source="builtin" -> returns descriptor tool_names as minimal schemas
        """
        if descriptor.source == "mcp" and descriptor.server and self._mcp_manager is not None:
            return self._resolve_mcp_schemas(descriptor)
        elif descriptor.source == "entry-point" and descriptor.package:
            return self._resolve_entry_point_schemas(descriptor)
        # Can't resolve real schemas — return empty rather than useless stubs
        return []

    def _resolve_mcp_schemas(self, descriptor: ToolGroupDescriptor) -> list[dict]:
        """Resolve real schemas from a connected MCP server."""
        mgr = self._mcp_manager
        server = descriptor.server
        if not hasattr(mgr, "get_tool_definitions") or not hasattr(mgr, "is_connected"):
            return []
        if not mgr.is_connected(server):
            return []

        tool_defs = mgr.get_tool_definitions(server)
        schemas = []
        for td in tool_defs:
            if descriptor.tool_names and td["name"] not in descriptor.tool_names:
                continue
            schemas.append({
                "type": "function",
                "function": {
                    "name": f"mcp_{server}_{td['name']}",
                    "description": td.get("description", ""),
                    "parameters": td.get("inputSchema", {"type": "object", "properties": {}}),
                },
            })
        return schemas

    def _resolve_entry_point_schemas(self, descriptor: ToolGroupDescriptor) -> list[dict]:
        """Resolve real schemas from installed entry-point plugin tools."""
        from picobot.agent.plugins import discover_tool_plugins
        plugin_tools = discover_tool_plugins()
        schemas = []
        for tool_cls in plugin_tools:
            try:
                tool = tool_cls()
                if descriptor.tool_names and tool.name not in descriptor.tool_names:
                    continue
                schemas.append(tool.to_schema())
            except Exception as e:
                logger.warning(f"Failed to resolve schema for {tool_cls}: {e}")
        return schemas

    def list_summaries(self) -> list[dict]:
        """Return [{title, description, source, tool_count}] for context builder.

        Lightweight — just names and one-line descriptions, not full schemas.
        """
        if not self._scanned:
            self.scan()

        summaries = []
        for descriptor in self._loaded_groups.values():
            summaries.append({
                "title": descriptor.title,
                "description": "",  # descriptor has no top-level description field
                "source": descriptor.source,
                "tool_count": len(descriptor.tool_names),
            })
        return summaries
