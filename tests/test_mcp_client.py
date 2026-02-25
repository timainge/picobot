"""Tests for MCP client manager."""
import hashlib
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picobot.agent.tools.mcp_client import (
    MCP_AVAILABLE,
    MCPClientManager,
    MCPToolProxy,
)

# Mock tool definitions as MCP servers would return them
MOCK_TOOLS = [
    {
        "name": "search_repositories",
        "description": "Search GitHub repositories",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_issue",
        "description": "Create a GitHub issue",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string"},
                "title": {"type": "string"},
            },
            "required": ["repo", "title"],
        },
    },
    {
        "name": "dangerous_tool",
        "description": "Should be filtered by allowlist",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


@pytest.fixture
def mock_fastmcp_client():
    """Create a mock fastmcp Client."""
    client = AsyncMock()
    # list_tools returns tool objects with attribute access
    tool_objs = []
    for td in MOCK_TOOLS:
        tool = MagicMock()
        tool.name = td["name"]
        tool.description = td["description"]
        tool.inputSchema = td["inputSchema"]
        tool_objs.append(tool)
    client.list_tools = AsyncMock(return_value=tool_objs)
    client.call_tool = AsyncMock(return_value="mock result")
    # Support async context manager
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=None)
    return client


def test_mcp_tool_proxy_properties():
    """MCPToolProxy should expose correct name, description, parameters."""
    tool_def = MOCK_TOOLS[0]
    proxy = MCPToolProxy(
        server_name="github",
        tool_def=tool_def,
        client_manager=MagicMock(),
    )
    assert proxy.name == "mcp_github_search_repositories"
    assert proxy.description == "Search GitHub repositories"
    assert "query" in proxy.parameters["properties"]


async def test_mcp_tool_proxy_execute():
    """MCPToolProxy.execute should route through client manager."""
    manager = AsyncMock()
    manager.call_tool = AsyncMock(return_value="search results")

    proxy = MCPToolProxy(
        server_name="github",
        tool_def=MOCK_TOOLS[0],
        client_manager=manager,
    )
    result = await proxy.execute(query="picobot")
    assert result == "search results"
    manager.call_tool.assert_called_once_with("github", "search_repositories", {"query": "picobot"})


def test_get_tools_empty_before_connect():
    """get_tools should return empty list before connecting."""
    mgr = MCPClientManager(server_configs={})
    assert mgr.get_tools() == []


def test_allowlist_filtering():
    """Only allowed tools should be exposed when allowlist is set."""
    mgr = MCPClientManager(
        server_configs={"github": {"command": "npx"}},
        security_config={"allowed_tools": {"github": ["search_repositories"]}},
    )
    # Simulate tool discovery without real connection
    mgr._tool_defs["github"] = MOCK_TOOLS
    mgr._connected.add("github")

    tools = mgr.get_tools("github")
    tool_names = [t.name for t in tools]
    assert "mcp_github_search_repositories" in tool_names
    assert "mcp_github_create_issue" not in tool_names
    assert "mcp_github_dangerous_tool" not in tool_names


def test_allowlist_filtering_all_servers():
    """get_tools() with no argument returns filtered tools across all connected servers."""
    mgr = MCPClientManager(
        server_configs={"github": {"command": "npx"}},
        security_config={"allowed_tools": {"github": ["search_repositories"]}},
    )
    mgr._tool_defs["github"] = MOCK_TOOLS
    mgr._connected.add("github")

    tools = mgr.get_tools()
    assert len(tools) == 1
    assert tools[0].name == "mcp_github_search_repositories"


async def test_output_truncation():
    """Tool output should be truncated at output_max_tokens."""
    mgr = MCPClientManager(
        server_configs={"test": {"command": "echo"}},
        security_config={"output_max_tokens": 100},
    )
    mgr._connected.add("test")

    # Mock the actual MCP call to return a long string
    long_output = "x" * 500
    mgr._clients["test"] = AsyncMock()
    mgr._clients["test"].call_tool = AsyncMock(return_value=long_output)

    result = await mgr.call_tool("test", "some_tool", {})
    assert len(result) <= 100 + 50  # Allow some overhead for truncation message
    assert "truncated" in result


def test_description_hash_tracking():
    """Description hashes should be computed on tool discovery."""
    mgr = MCPClientManager(
        server_configs={"github": {"command": "npx"}},
        security_config={"hash_tool_descriptions": True},
    )
    mgr._tool_defs["github"] = MOCK_TOOLS
    mgr._connected.add("github")

    # After discovery, hashes should be stored
    mgr._compute_description_hashes("github")
    assert "github" in mgr._description_hashes
    assert "search_repositories" in mgr._description_hashes["github"]
    # Verify hash is a valid sha256 hex string
    h = mgr._description_hashes["github"]["search_repositories"]
    expected = hashlib.sha256(b"Search GitHub repositories").hexdigest()
    assert h == expected


def test_description_hash_warning_on_change(caplog):
    """A changed tool description should emit a warning."""
    import logging

    mgr = MCPClientManager(
        server_configs={"github": {"command": "npx"}},
        security_config={"hash_tool_descriptions": True},
    )
    # Store initial hashes with a different description
    mgr._description_hashes["github"] = {
        "search_repositories": hashlib.sha256(b"old description").hexdigest()
    }
    # Now tool_defs has a different description
    mgr._tool_defs["github"] = MOCK_TOOLS

    with caplog.at_level(logging.WARNING, logger="picobot.agent.tools.mcp_client"):
        mgr._check_description_hashes("github")

    assert any("supply chain" in r.message for r in caplog.records)


def test_mcp_unavailable_guard():
    """When fastmcp is not installed, MCP operations should handle gracefully."""
    with patch("picobot.agent.tools.mcp_client.MCP_AVAILABLE", False):
        mgr = MCPClientManager(server_configs={"test": {"command": "echo"}})
        assert mgr.get_tools() == []


async def test_connect_raises_when_mcp_unavailable():
    """connect() raises RuntimeError when fastmcp is not installed."""
    with patch("picobot.agent.tools.mcp_client.MCP_AVAILABLE", False):
        mgr = MCPClientManager(server_configs={"test": {"command": "echo"}})
        with pytest.raises(RuntimeError, match="fastmcp"):
            await mgr.connect("test")


def test_is_connected():
    mgr = MCPClientManager(server_configs={"github": {"command": "npx"}})
    assert not mgr.is_connected("github")
    mgr._connected.add("github")
    assert mgr.is_connected("github")


def test_get_tool_definitions():
    """get_tool_definitions returns raw dicts for a server."""
    mgr = MCPClientManager(server_configs={"github": {"command": "npx"}})
    mgr._tool_defs["github"] = MOCK_TOOLS
    defs = mgr.get_tool_definitions("github")
    assert len(defs) == 3
    assert defs[0]["name"] == "search_repositories"


def test_get_tool_definitions_unknown_server():
    """get_tool_definitions returns empty list for unknown server."""
    mgr = MCPClientManager(server_configs={})
    assert mgr.get_tool_definitions("nonexistent") == []


async def test_call_tool_not_connected():
    """call_tool returns error string when server is not connected."""
    mgr = MCPClientManager(server_configs={"github": {"command": "npx"}})
    result = await mgr.call_tool("github", "search_repositories", {"query": "test"})
    assert "Not connected" in result


async def test_call_tool_allowlist_enforced():
    """call_tool blocks tools not in the allowlist."""
    mgr = MCPClientManager(
        server_configs={"github": {"command": "npx"}},
        security_config={"allowed_tools": {"github": ["search_repositories"]}},
    )
    mgr._connected.add("github")
    mgr._clients["github"] = AsyncMock()

    result = await mgr.call_tool("github", "dangerous_tool", {})
    assert "allowed list" in result


async def test_call_tool_callresult_object():
    """call_tool handles fastmcp CallToolResult objects with .content attribute."""
    mgr = MCPClientManager(server_configs={"test": {"command": "echo"}})
    mgr._connected.add("test")

    # Simulate a CallToolResult-like object
    content_item = MagicMock()
    content_item.text = "line one"
    call_result = MagicMock()
    call_result.content = [content_item]
    # Remove 'str' dunder so it doesn't match isinstance(raw_result, str)
    del call_result.__str__

    mock_client = AsyncMock()
    mock_client.call_tool = AsyncMock(return_value=call_result)
    mgr._clients["test"] = mock_client

    result = await mgr.call_tool("test", "some_tool", {})
    assert result == "line one"


async def test_disconnect_all():
    """disconnect_all clears connected state."""
    mgr = MCPClientManager(server_configs={})
    mgr._connected.add("github")
    mgr._clients["github"] = AsyncMock()

    await mgr.disconnect_all()
    assert not mgr.is_connected("github")
    assert mgr._clients == {}


def test_mcp_tool_proxy_schema():
    """MCPToolProxy.to_schema() returns correct OpenAI function schema format."""
    proxy = MCPToolProxy(
        server_name="github",
        tool_def=MOCK_TOOLS[0],
        client_manager=MagicMock(),
    )
    schema = proxy.to_schema()
    assert schema["type"] == "function"
    assert schema["function"]["name"] == "mcp_github_search_repositories"
    assert "query" in schema["function"]["parameters"]["properties"]


def test_mcp_available_sentinel():
    """MCP_AVAILABLE reflects whether fastmcp is importable."""
    # Just verify it's a bool — actual value depends on environment
    assert isinstance(MCP_AVAILABLE, bool)
