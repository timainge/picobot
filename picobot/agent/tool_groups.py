"""Tool group registry for discoverable tool group descriptors."""

from __future__ import annotations

from loguru import logger

from picobot.agent.knowledge import KnowledgeBase
from picobot.agent.tool_descriptors import ToolGroupDescriptor, parse_tool_group


class ToolGroupRegistry:
    """Registry for tool group descriptors. Scans tools/ KB topic, resolves schemas."""

    def __init__(self, kb: KnowledgeBase):
        self._kb = kb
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
        - source="mcp" -> needs MCPClientManager (return empty if not available)
        - source="entry-point" -> load from pip entry point plugins
        - source="builtin" -> look up in ToolRegistry

        For now, return the tool_names from the descriptor as minimal schemas.
        Full resolution will be wired in Wave 3 (T7).
        """
        schemas = []
        for tool_name in descriptor.tool_names:
            schemas.append({
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": f"Tool from {descriptor.title}",
                    "parameters": {"type": "object", "properties": {}},
                },
            })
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
