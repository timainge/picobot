# picobot

**[timainge.github.io/picobot](https://timainge.github.io/picobot/)**

A lightweight AI agent research platform, forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot).

Focused on agent loop reliability, progressive knowledge management, and self-improvement capabilities. Small enough to understand (~6k lines), modify, and experiment with.

## Install

```bash
git clone https://github.com/timainge/picobot.git
cd picobot
uv venv && uv pip install -e ".[dev]"
```

Optional browser automation:

```bash
uv pip install -e ".[browser]"
playwright install chromium
```

## Quick Start

**1. Initialize**

```bash
picobot init
```

**2. Configure** (`~/.picobot/config.json`)

```json
{
  "providers": {
    "openai": {
      "apiKey": "sk-..."
    }
  },
  "agents": {
    "defaults": {
      "model": "gpt-4o"
    }
  }
}
```

Any OpenAI-compatible API works — set `apiBase` under `providers.local` for vLLM, ollama, lmstudio, etc.

**3. Chat**

```bash
picobot agent -m "What tools do you have?"
picobot agent                    # interactive REPL
picobot agent --stream           # stream tokens live
picobot agent --stream --show-tools  # stream + see tool calls
```

## CLI Reference

| Command | Description |
|---------|-------------|
| `picobot init` | Initialize config, workspace, and knowledge base |
| `picobot wipe` | Delete workspace and re-initialize fresh (preserves config) |
| `picobot clean` | Remove runtime artifacts (logs, sessions, history, non-heartbeat cron) |
| `picobot agent` | Interactive chat mode |
| `picobot agent -m "..."` | Single message mode |
| `picobot agent --stream` | Stream LLM output tokens |
| `picobot agent --show-tools` | Show tool calls inline |
| `picobot agent --session latest` | Resume most recent session |
| `picobot agent --json` | JSON-over-stdio mode (for programmatic use) |
| `picobot status` | Show config and workspace status |
| `picobot dashboard` | TUI dashboard (live-updating terminal UI) |
| `picobot cron list` | List scheduled jobs |
| `picobot cron add "message" --every 3600` | Add a recurring job (seconds) |
| `picobot cron add "message" --cron "0 9 * * *"` | Add a cron-scheduled job |
| `picobot cron remove <id>` | Remove a job |
| `picobot serve` | Start the universal API server (REST + WebSocket on port 7700) |
| `picobot serve --port 8080` | Custom port |
| `picobot serve --no-auth` | Disable auth (development only) |
| `picobot daemon run` | Run daemon in foreground (for service managers) |
| `picobot daemon run --serve` | Run daemon with API server |
| `picobot daemon install` | Generate and install OS service (launchd/systemd) |
| `picobot daemon status` | Check daemon status |
| `picobot kb sync` | Sync knowledge base with git remote |
| `picobot kb reindex` | Rebuild search indexes (FTS5 + embeddings + HyPE) |
| `picobot kb reindex --force` | Full rebuild — clear cache, regenerate all HyPE questions |
| `picobot eval list` | List all 26 eval tasks (filter with `--level N`) |
| `picobot eval run` | Run eval suite (`--level`, `--task`, `--runs`, `--output`, `--baseline`) |

Interactive mode exits: `exit`, `quit`, `/exit`, `/quit`, `:q`, or `Ctrl+C`.

## API Server

`picobot serve` starts a universal API that exposes picobot's full capabilities over REST and WebSocket. External clients (Telegram bots, Slack bots, web UIs, mobile apps) consume this API instead of embedding platform-specific code in picobot.

```bash
picobot serve                  # starts on 127.0.0.1:7700, prints auth token
```

**REST** (`/api/v1/...`) provides CRUD for sessions, knowledge base, cron jobs, sub-agents, tools, config, and workspace files. **WebSocket** (`/ws`) handles real-time conversation (streaming agent responses) and observation (subscribe to state-change events like sub-agent completion or cron triggers).

All endpoints require a Bearer token (auto-generated at `~/.picobot/api_token`):

```bash
curl -H "Authorization: Bearer $(cat ~/.picobot/api_token)" http://localhost:7700/api/v1/status
```

OpenAPI docs are served at `http://localhost:7700/docs`. See [docs/research/channel-integrations/channel-readme.md](docs/research/channel-integrations/channel-readme.md) for the full endpoint reference, WebSocket protocol, and integration guide.

## How It Differs from Nanobot

Picobot started as a research fork of nanobot. The core change was cutting 70% of the code (9 chat channels, 12-provider registry, message bus) to get a clean agent loop, then building new capabilities on top.

**Cut**: 9 chat channels (telegram, discord, whatsapp, etc.), channel infrastructure, provider registry, WhatsApp Node.js bridge, flat memory system, demo assets, ~12 dependencies.

**Simplified**: Config from 287 to ~100 lines. Agent loop from MessageBus consumer to direct `process_direct()`. Providers from 12-provider registry to single LiteLLM abstraction.

**Added**: Progressive knowledge base with hybrid search (frontmatter + FTS5 + semantic embeddings + HyPE). Unified tool discovery via plugin system (entry-point plugins, MCP servers, tool group descriptors). Self-improvement skills. Token budget management and error recovery. Browser automation via Playwright. Sub-agent depth tracking and context anchoring. TUI and web dashboards. Daemon mode. JSON-over-stdio protocol. Universal REST + WebSocket API server. KB git sync. Accessibility and test automation skills. Structured tracing.

See the [full documentation](docs/index.md) for detailed guides on every feature.

## Knowledge Base

The `kb` tool is the agent's persistent memory — a structured tree of markdown files with YAML frontmatter, organized into topics (`self/`, `user/`, `projects/`, `domains/`, `journal/`, `tools/`).

**Hybrid search** fuses three retrievers on every query:

| Retriever | How it works |
|-----------|-------------|
| Frontmatter | YAML title + tags word overlap |
| FTS5 | SQLite full-text search with Porter stemming and BM25 ranking |
| Embedding | Nomic `nomic-embed-text-v1.5` cosine similarity (768d vectors) |

Results are combined with Reciprocal Rank Fusion (RRF), with type boosts (skills 1.2x) and recency decay (journal entries, 30-day half-life).

**HyPE** (Hypothetical Question Embedding) generates 5-10 questions per document at index time using the configured LLM. These question vectors are searched alongside document vectors, bridging the gap between agent intent queries ("how do I handle errors?") and document content.

```bash
picobot kb reindex          # rebuild all indexes
picobot kb reindex --force  # clear cache, regenerate HyPE questions
picobot kb sync             # sync with git remote
```

Embeddings run locally by default (no API key needed). Set `knowledge.embeddings.inference_mode` to `"remote"` for faster batch re-indexing via the Nomic API. Set `knowledge.embeddings.hype` to `false` to skip LLM calls (useful in CI).

See [docs/research/kb-retrieval/kb-readme.md](docs/research/kb-retrieval/kb-readme.md) for implementation details.

## Plugin System & Tool Discovery

Picobot supports three ways to add tools, all unified through a single search stack so the agent can discover and load them on demand via the `tool_search` tool.

**Entry-point plugins** — pip-installable packages that register `Tool` subclasses:

```toml
# pyproject.toml
[project.entry-points."picobot.tools"]
greet = "my_plugin.tools:GreetTool"
```

**MCP servers** — Model Context Protocol servers (stdio or HTTP) configured in `config.json`:

```json
{
  "tools": {
    "mcp_servers": {
      "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": { "GITHUB_TOKEN": "ghp_..." }
      }
    }
  }
}
```

Install the optional dependency with `uv pip install picobot[mcp]`.

**Tool group descriptors** — markdown files in `knowledge/tools/` that make tools discoverable via KB search. MCP servers auto-generate descriptors on connect; entry-point plugins can ship their own.

At runtime, the system prompt lists available tool groups (name, source, tool count). When the agent needs a tool it doesn't have loaded, it calls `tool_search` to find matching groups in the KB, then loads them. Sub-agents get their own isolated tool registry — tools loaded by a sub-agent don't leak into the parent.

Security controls include per-server tool allowlists, output truncation limits, and description hash verification for MCP servers. Plugins can be disabled individually via config.

See [docs/research/plugin-system/plan.md](docs/research/plugin-system/plan.md) for the consolidated plugin system plan.

## Configuration

Config file: `~/.picobot/config.json`

| Section | Key fields |
|---------|------------|
| `providers.openai` | `apiKey`, `apiBase` (optional) |
| `providers.local` | `apiKey`, `apiBase` — for local/self-hosted models |
| `agents.defaults` | `model`, `maxToolIterations`, `tokenBudget`, `maxHistoryMessages`, `maxSubagentDepth` |
| `tools.exec` | `timeout` |
| `tools.web.search` | `apiKey` (Brave Search, optional) |
| `tools.web.firecrawl` | `apiKey` (Firecrawl, optional) |
| `tools.browser` | `headless`, `timeout`, `viewportWidth`, `viewportHeight` |
| `tools.mcp_servers.<name>` | `command`, `args`, `env` (stdio) or `url` (HTTP) |
| `tools.mcp_security` | `allowed_tools`, `output_max_tokens`, `hash_tool_descriptions` |
| `tools.restrictToWorkspace` | Sandbox agent to workspace directory (eval uses `true`) |
| `tools.allowPaths` / `blockPaths` | Path access control lists |
| `plugins.disabled` | List of entry-point plugin names to disable |
| `knowledge.remote` | Git remote URL for KB sync |
| `knowledge.embeddings.inference_mode` | `"local"` (offline GGUF) or `"remote"` (Nomic API) |
| `knowledge.embeddings.hype` | Generate HyPE questions on store/reindex (default: `true`) |

## Workspace-Relative Paths

All filesystem tools (`read_file`, `write_file`, `edit_file`, `list_dir`) resolve relative paths against the workspace. The agent writes `data/config.json` instead of the full absolute path — saving tokens and avoiding errors with long temp directories during eval runs.

```
data/config.json      → <workspace>/data/config.json
/etc/hosts            → /etc/hosts  (absolute — unchanged)
~/notes.txt           → $HOME/notes.txt  (tilde-expanded)
```

The shell tool also checks relative path tokens against PathGuard, blocking traversal attempts like `../../etc/passwd` in workspace-restricted mode. See [docs/tools.md](docs/tools.md#workspace-relative-path-resolution) for details.

## Data Layout

```
~/.picobot/
  config.json                     — user configuration
  api_token                       — API server bearer token (auto-generated)
  workspace/
    IDENTITY.md                   — agent identity (templated)
    AGENTS.md                     — behavioral instructions
    SOUL.md                       — personality definition
    USER.md                       — user context
    TODO.md                       — task tracking (injected every turn)
    HEARTBEAT.md                  — periodic task file
    knowledge/                    — progressive knowledge base
      self/, user/, projects/, domains/, journal/, tools/
    skills/                       — editable skill files
  sessions/                       — JSONL session persistence
  data/
    logs/*.jsonl                  — tool call logs with token usage
    subagents/registry.json       — sub-agent lifecycle tracking
    cron/jobs.json                — scheduled jobs
    traces/traces.jsonl           — structured execution traces
    screenshots/                  — browser screenshots
    embeddings.npz                — cached embedding + HyPE vectors
```

## License

MIT. Originally forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot) (v0.1.3.post6).
