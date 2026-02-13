# picobot

A lightweight AI agent research platform, forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot).

Focused on agent loop reliability, progressive knowledge management, and self-improvement capabilities.

## Install

```bash
git clone https://github.com/timainge/picobot.git
cd picobot
uv venv && uv pip install -e ".[dev]"
```

## Quick Start

**1. Initialize**

```bash
picobot onboard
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
picobot agent   # interactive REPL
```

## CLI Reference

| Command | Description |
|---------|-------------|
| `picobot onboard` | Initialize config and workspace |
| `picobot agent` | Interactive chat mode |
| `picobot agent -m "..."` | Single message mode |
| `picobot agent --logs` | Show runtime logs |
| `picobot agent --no-markdown` | Plain-text output |
| `picobot status` | Show config and workspace status |
| `picobot cron list` | List scheduled jobs |
| `picobot cron add "message" --every 3600` | Add a recurring job (seconds) |
| `picobot cron add "message" --cron "0 9 * * *"` | Add a cron-scheduled job |
| `picobot cron remove <id>` | Remove a job |
| `picobot cron enable <id> [--disable]` | Enable/disable a job |
| `picobot cron run <id>` | Manually trigger a job |

Interactive mode exits: `exit`, `quit`, `/exit`, `/quit`, `:q`, or `Ctrl+C`.

## Architecture

```
picobot/                          ~3,350 lines
  cli/commands.py                 — onboard, agent REPL, status, cron subcommands
  agent/
    loop.py                       — ReAct loop, process_direct() interface
    context.py                    — system prompt assembly (identity + memory + skills)
    skills.py                     — progressive skill loading (always-loaded vs on-demand)
    subagent.py                   — background task execution
    memory.py                     — MEMORY.md + daily notes
    tools/                        — read/write/edit/listdir, exec, web search/fetch, cron, spawn
  cron/
    types.py                      — CronSchedule, CronJob, CronStore dataclasses
    service.py                    — scheduling engine (at/every/cron, persistence, async timer)
  providers/
    base.py                       — LLMProvider ABC
    litellm_provider.py           — LiteLLM wrapper (OpenAI-compatible + Anthropic)
  session/manager.py              — JSONL session persistence
  config/                         — Pydantic config, JSON loader
  bus/                            — message event types, async queue
  skills/                         — built-in skills (github, weather, summarize, tmux, skill-creator)
```

## Cron and Heartbeat

The cron service runs scheduled jobs through the agent loop. Jobs are persisted to `~/.picobot/data/cron/jobs.json`.

A default **heartbeat** job is created during `picobot onboard` — it runs every 30 minutes and checks `HEARTBEAT.md` in the workspace for tasks. Edit that file to give the agent periodic work.

The cron service starts automatically in interactive mode (`picobot agent`). The agent can also self-schedule jobs using the built-in `cron` tool.

## Configuration

Config file: `~/.picobot/config.json`

| Section | Key fields |
|---------|------------|
| `providers.openai` | `apiKey`, `apiBase` (optional) |
| `providers.local` | `apiKey`, `apiBase` — for local/self-hosted models |
| `agents.defaults` | `model`, `maxToolIterations` |
| `tools.exec` | `timeout`, `allowedCommands` |
| `tools.web.search` | `apiKey` (Brave Search, optional) |
| `tools.restrictToWorkspace` | Sandbox agent to workspace directory |

## Roadmap

See [ROADMAP.md](ROADMAP.md) for detailed changelog and next steps.

- **Phase 1**: Strip and simplify (8,500 -> ~2,800 lines) -- done
- **Phase 1.5**: Re-add cron service with heartbeat -- done
- **Phase 2**: Progressive knowledge base
- **Phase 3**: Self-improvement skills (reflect, evaluate, improve)
- **Phase 4**: Agent loop reliability (token budget, error recovery, tracing)
- **Phase 5**: JSON-over-stdio channel

## License

MIT. Originally forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot) (v0.1.3.post6).
