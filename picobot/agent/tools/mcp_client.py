"""MCP (Model Context Protocol) client for connecting to external MCP servers."""

from __future__ import annotations

import hashlib
import logging
from contextlib import AsyncExitStack
from typing import Any

from picobot.agent.tools.base import Tool

logger = logging.getLogger(__name__)

# Sentinel for optional fastmcp dependency
MCP_AVAILABLE = False
try:
    from fastmcp import Client as FastMCPClient  # type: ignore

    MCP_AVAILABLE = True
except ImportError:
    FastMCPClient = None  # type: ignore


class MCPToolProxy(Tool):
    """Wraps an MCP server tool as a picobot Tool."""

    def __init__(self, server_name: str, tool_def: dict, client_manager: MCPClientManager):
        self._server_name = server_name
        self._tool_def = tool_def
        self._client_manager = client_manager
        self._name = f"mcp_{server_name}_{tool_def['name']}"
        self._description = tool_def.get("description", "")
        self._parameters = tool_def.get("inputSchema", {"type": "object", "properties": {}})

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def parameters(self) -> dict[str, Any]:
        return self._parameters

    async def execute(self, **kwargs: Any) -> str:
        """Route execution through MCP client manager."""
        return await self._client_manager.call_tool(
            self._server_name,
            self._tool_def["name"],
            kwargs,
        )


class MCPClientManager:
    """Manages connections to multiple MCP servers."""

    def __init__(self, server_configs: dict, security_config: dict | None = None):
        """
        Args:
            server_configs: Claude Desktop-compatible JSON format.
                {
                    "github": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"]},
                    "web": {"url": "http://localhost:8080/mcp"},
                }
            security_config: {
                "allowed_tools": {"github": ["search_repositories", "create_issue"]},
                "output_max_tokens": 25000,
                "hash_tool_descriptions": True,
            }
        """
        self._server_configs = server_configs
        self._security = security_config or {}
        self._clients: dict = {}            # server_name -> fastmcp client (entered context)
        self._tool_defs: dict = {}          # server_name -> list of tool def dicts
        self._description_hashes: dict = {}  # server_name -> {tool_name: sha256_hex}
        self._connected: set = set()
        self._exit_stack = AsyncExitStack()

    def _build_client(self, server_name: str) -> Any:
        """Build a fastmcp Client from server config."""
        config = self._server_configs[server_name]
        if "url" in config:
            return FastMCPClient(config["url"])
        cmd = config.get("command", "")
        args = config.get("args", [])
        env = config.get("env")
        # Construct command string for stdio transport
        parts = [cmd] + list(args)
        full_cmd = " ".join(parts)
        if env:
            return FastMCPClient(full_cmd, env=env)
        return FastMCPClient(full_cmd)

    def _compute_description_hashes(self, server_name: str) -> None:
        """Compute and store SHA-256 hashes of tool descriptions for tamper detection."""
        tool_defs = self._tool_defs.get(server_name, [])
        hashes = {}
        for td in tool_defs:
            desc = td.get("description", "")
            hashes[td["name"]] = hashlib.sha256(desc.encode()).hexdigest()
        self._description_hashes[server_name] = hashes

    def _check_description_hashes(self, server_name: str) -> None:
        """Compare current descriptions against stored hashes; warn on changes."""
        if server_name not in self._description_hashes:
            self._compute_description_hashes(server_name)
            return
        tool_defs = self._tool_defs.get(server_name, [])
        old_hashes = self._description_hashes[server_name]
        for td in tool_defs:
            name = td["name"]
            new_hash = hashlib.sha256(td.get("description", "").encode()).hexdigest()
            if name in old_hashes and old_hashes[name] != new_hash:
                logger.warning(
                    "MCP tool description changed for %s/%s — possible supply chain attack",
                    server_name,
                    name,
                )
        self._compute_description_hashes(server_name)

    async def connect(self, server_name: str) -> None:
        """Connect to a single MCP server and discover its tools."""
        if server_name in self._connected:
            return
        if not MCP_AVAILABLE:
            raise RuntimeError(
                "fastmcp is not installed. Install with: pip install picobot[mcp]"
            )
        if server_name not in self._server_configs:
            raise KeyError(f"No config for MCP server '{server_name}'")

        raw_client = self._build_client(server_name)
        client = await self._exit_stack.enter_async_context(raw_client)
        self._clients[server_name] = client

        tool_objs = await client.list_tools()
        tool_defs = []
        for t in tool_objs:
            input_schema = t.inputSchema
            if not isinstance(input_schema, dict):
                try:
                    input_schema = input_schema.model_dump()
                except AttributeError:
                    input_schema = dict(input_schema)
            tool_defs.append({
                "name": t.name,
                "description": t.description or "",
                "inputSchema": input_schema or {"type": "object", "properties": {}},
            })

        self._tool_defs[server_name] = tool_defs

        if self._security.get("hash_tool_descriptions"):
            if server_name in self._description_hashes:
                self._check_description_hashes(server_name)
            else:
                self._compute_description_hashes(server_name)

        self._connected.add(server_name)
        logger.info("Connected to MCP server '%s', discovered %d tools", server_name, len(tool_defs))

    async def connect_all(self) -> None:
        """Connect to all configured servers."""
        for server_name in self._server_configs:
            try:
                await self.connect(server_name)
            except Exception as e:
                logger.error("Failed to connect to MCP server '%s': %s", server_name, e)

    async def disconnect_all(self) -> None:
        """Graceful shutdown of all server connections."""
        await self._exit_stack.aclose()
        self._clients.clear()
        self._connected.clear()
        logger.info("Disconnected from all MCP servers")

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> str:
        """Call a tool on an MCP server. Returns string result."""
        # Enforce per-server allowlist
        allowed = self._security.get("allowed_tools", {}).get(server_name)
        if allowed is not None and tool_name not in allowed:
            return f"Error: Tool '{tool_name}' is not in the allowed list for server '{server_name}'"

        if server_name not in self._connected:
            return f"Error: Not connected to MCP server '{server_name}'"

        client = self._clients.get(server_name)
        if client is None:
            return f"Error: No client found for MCP server '{server_name}'"

        try:
            raw_result = await client.call_tool(tool_name, arguments)

            # Normalize result to string — fastmcp may return CallToolResult or str
            if isinstance(raw_result, str):
                output = raw_result
            elif hasattr(raw_result, "content"):
                parts = []
                for item in raw_result.content:
                    parts.append(item.text if hasattr(item, "text") else str(item))
                output = "\n".join(parts)
            else:
                output = str(raw_result)

            # Truncate to prevent memory exhaustion from malicious servers
            max_chars = self._security.get("output_max_tokens", 25000)
            if len(output) > max_chars:
                output = output[:max_chars] + f"\n[Output truncated at {max_chars} characters]"

            return output

        except Exception as e:
            return f"Error calling {server_name}/{tool_name}: {e}"

    def get_tools(self, server_name: str | None = None) -> list[MCPToolProxy]:
        """Get Tool instances for a server (or all servers if server_name is None)."""
        servers = [server_name] if server_name else list(self._connected)
        tools = []
        for sname in servers:
            if sname not in self._connected:
                continue
            tool_defs = self._tool_defs.get(sname, [])
            allowed = self._security.get("allowed_tools", {}).get(sname)
            for td in tool_defs:
                if allowed is not None and td["name"] not in allowed:
                    continue
                tools.append(MCPToolProxy(sname, td, self))
        return tools

    def get_tool_definitions(self, server_name: str) -> list[dict]:
        """Get raw MCP tool definitions for a server."""
        return self._tool_defs.get(server_name, [])

    def is_connected(self, server_name: str) -> bool:
        return server_name in self._connected
