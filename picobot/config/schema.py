"""Configuration schema using Pydantic."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings


class AgentDefaults(BaseModel):
    """Default agent configuration."""
    workspace: str = "~/.picobot/workspace"
    model: str = "openai/gpt-5.2-mini"
    max_tokens: int = 8192
    temperature: float = 0.7
    max_tool_iterations: int = 200
    max_subagent_depth: int = 2
    token_budget: int = 128000
    max_history_messages: int = 50


class AgentsConfig(BaseModel):
    """Agent configuration."""
    defaults: AgentDefaults = Field(default_factory=AgentDefaults)


class ProviderConfig(BaseModel):
    """LLM provider configuration."""
    api_key: str = ""
    api_base: str | None = None


class ProvidersConfig(BaseModel):
    """Configuration for LLM providers."""
    openai: ProviderConfig = Field(default_factory=ProviderConfig)
    local: ProviderConfig = Field(default_factory=ProviderConfig)


class WebSearchConfig(BaseModel):
    """Web search tool configuration."""
    api_key: str = ""  # Brave Search API key
    max_results: int = 5


class FirecrawlConfig(BaseModel):
    """Firecrawl tool configuration."""
    api_key: str = ""  # Firecrawl API key


class WebToolsConfig(BaseModel):
    """Web tools configuration."""
    search: WebSearchConfig = Field(default_factory=WebSearchConfig)
    firecrawl: FirecrawlConfig = Field(default_factory=FirecrawlConfig)


class ExecToolConfig(BaseModel):
    """Shell exec tool configuration."""
    timeout: int = 60


class BrowserConfig(BaseModel):
    """Browser tool configuration."""
    headless: bool = True
    timeout: int = 30000      # ms, default page timeout
    viewportWidth: int = 1280
    viewportHeight: int = 720


class EmbeddingsConfig(BaseModel):
    """Embeddings configuration for knowledge base."""
    inference_mode: str = "local"  # "local" or "remote"
    hype: bool = True              # generate HyPE questions


class KnowledgeConfig(BaseModel):
    """Knowledge base configuration."""
    remote: str | None = None
    embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)


class MCPServerConfig(BaseModel):
    """MCP server configuration."""
    command: str | None = None     # for stdio transport
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    url: str | None = None         # for HTTP transport
    headers: dict[str, str] = Field(default_factory=dict)


class MCPSecurityConfig(BaseModel):
    """MCP security configuration."""
    allowed_tools: dict[str, list[str]] = Field(default_factory=dict)
    output_max_tokens: int = 25000
    hash_tool_descriptions: bool = True


class PluginsConfig(BaseModel):
    """Plugins configuration."""
    disabled: list[str] = Field(default_factory=list)


class ToolsConfig(BaseModel):
    """Tools configuration."""
    web: WebToolsConfig = Field(default_factory=WebToolsConfig)
    exec: ExecToolConfig = Field(default_factory=ExecToolConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    restrict_to_workspace: bool = False
    allow_paths: list[str] = Field(default_factory=list)
    block_paths: list[str] = Field(default_factory=list)
    mcp_servers: dict[str, MCPServerConfig] = Field(default_factory=dict)
    mcp_security: MCPSecurityConfig = Field(default_factory=MCPSecurityConfig)


class ExecSandboxConfig(BaseModel):
    """Execution sandbox configuration."""
    enabled: bool = True
    persistent_shell: bool = True
    timeout_seconds: int = 60
    deny_patterns: list[str] = Field(default_factory=list)


class FilesystemSandboxConfig(BaseModel):
    """Filesystem sandbox configuration."""
    restrict_to_workspace: bool = False
    allow_paths: list[str] = Field(default_factory=list)
    block_paths: list[str] = Field(default_factory=list)
    tmp: str = "session"  # "session" | "persistent" | "disabled"


class NetworkSandboxConfig(BaseModel):
    """Network sandbox configuration."""
    enabled: bool = True
    egress_allowlist: list[str] = Field(default_factory=list)
    block_domains: list[str] = Field(default_factory=list)


class BudgetSandboxConfig(BaseModel):
    """Budget sandbox configuration."""
    max_tokens_per_session: int | None = None
    max_cost_usd_per_session: float | None = None
    max_tool_iterations: int = 200
    soft_limit: int = 20


class WritePolicyConfig(BaseModel):
    """Write policy configuration."""
    protected_files: list[str] = Field(default_factory=lambda: [
        "AGENTS.md", "SOUL.md", "IDENTITY.md"
    ])
    require_confirmation: list[str] = Field(default_factory=lambda: [
        "USER.md", "skills/*/SKILL.md"
    ])


class SandboxConfig(BaseModel):
    """Unified sandbox configuration."""
    mode: str = "local"  # "local" | "container"
    exec: ExecSandboxConfig = Field(default_factory=ExecSandboxConfig)
    filesystem: FilesystemSandboxConfig = Field(default_factory=FilesystemSandboxConfig)
    network: NetworkSandboxConfig = Field(default_factory=NetworkSandboxConfig)
    budget: BudgetSandboxConfig = Field(default_factory=BudgetSandboxConfig)
    write_policy: WritePolicyConfig = Field(default_factory=WritePolicyConfig)


class Config(BaseSettings):
    """Root configuration for picobot."""
    agents: AgentsConfig = Field(default_factory=AgentsConfig)
    providers: ProvidersConfig = Field(default_factory=ProvidersConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)
    knowledge: KnowledgeConfig = Field(default_factory=KnowledgeConfig)
    plugins: PluginsConfig = Field(default_factory=PluginsConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)

    @property
    def workspace_path(self) -> Path:
        """Get expanded workspace path."""
        return Path(self.agents.defaults.workspace).expanduser()

    def get_api_key(self) -> str | None:
        """Get API key. Tries config first, then OPENAI_API_KEY env var."""
        import os

        if self.providers.openai.api_key:
            return self.providers.openai.api_key
        if self.providers.local.api_key:
            return self.providers.local.api_key
        return os.environ.get("OPENAI_API_KEY") or None

    def get_api_base(self) -> str | None:
        """Get API base URL. Uses local provider's base if set."""
        model = self.agents.defaults.model
        # If model doesn't look like an openai model, check local
        if self.providers.local.api_base and not model.startswith("openai/"):
            return self.providers.local.api_base
        return None

    model_config = ConfigDict(
        env_prefix="PICOBOT_",
        env_nested_delimiter="__"
    )
