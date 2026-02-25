"""Tests for MCP, plugins, and embeddings config schema additions."""
from picobot.config.schema import (
    Config,
    EmbeddingsConfig,
    KnowledgeConfig,
    MCPSecurityConfig,
    MCPServerConfig,
    PluginsConfig,
    ToolsConfig,
)


def test_embeddings_config_defaults():
    cfg = EmbeddingsConfig()
    assert cfg.inference_mode == "local"
    assert cfg.hype is True


def test_knowledge_config_has_embeddings():
    cfg = KnowledgeConfig()
    assert isinstance(cfg.embeddings, EmbeddingsConfig)
    assert cfg.embeddings.inference_mode == "local"


def test_mcp_server_config_stdio():
    cfg = MCPServerConfig(command="npx", args=["-y", "@modelcontextprotocol/server-github"])
    assert cfg.command == "npx"
    assert cfg.url is None


def test_mcp_server_config_http():
    cfg = MCPServerConfig(url="http://localhost:8080/mcp")
    assert cfg.url == "http://localhost:8080/mcp"
    assert cfg.command is None


def test_mcp_security_config_defaults():
    cfg = MCPSecurityConfig()
    assert cfg.output_max_tokens == 25000
    assert cfg.hash_tool_descriptions is True
    assert cfg.allowed_tools == {}


def test_plugins_config_defaults():
    cfg = PluginsConfig()
    assert cfg.disabled == []


def test_tools_config_has_mcp():
    cfg = ToolsConfig()
    assert cfg.mcp_servers == {}
    assert isinstance(cfg.mcp_security, MCPSecurityConfig)


def test_root_config_has_plugins():
    cfg = Config()
    assert isinstance(cfg.plugins, PluginsConfig)


def test_root_config_backward_compat():
    """Existing config without new fields still loads."""
    cfg = Config()
    assert cfg.knowledge.remote is None
    assert cfg.tools.mcp_servers == {}
    assert cfg.plugins.disabled == []


def test_mcp_server_config_with_env():
    cfg = MCPServerConfig(
        command="node",
        args=["server.js"],
        env={"GITHUB_TOKEN": "xxx"},
    )
    assert cfg.env["GITHUB_TOKEN"] == "xxx"
