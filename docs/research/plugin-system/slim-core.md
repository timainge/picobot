# Plugin Marketplace & Tool Extraction Plan

**Date**: 2026-02-25
**Depends on**: `plugin-system/report.md`, `plugin-system/mcp-report.md`, `plugin-system/implementation-plan.md`

## Goal

Extract non-core built-in tools into standalone plugin packages, distributed via a GitHub-hosted plugin marketplace (not bundled in this repo). Picobot ships lean; users install what they need.

---

## 1. What's Core vs Extractable

### Core (stays in picobot)

| Tool | Rationale |
|------|-----------|
| `read_file` | Agent needs to see files |
| `write_file` | Agent needs to produce output |
| `edit_file` | Agent needs to modify code |
| `list_dir` | Agent needs to navigate workspace |
| `exec` | Agent needs to run commands |
| `web_search` | Most agents need web access |
| `web_fetch` | Most agents need to read URLs |
| `spawn` | Sub-agent orchestration is core to the loop |
| `check_subagents` | Paired with spawn |
| `kb` | Memory is fundamental to the loop |
| `cron` | Scheduler is part of the daemon runtime |
| `tool_search` | Discovery mechanism for everything else |

**12 tools.** This matches the plugin-system report Section 4 recommendation: "Core tools that should stay: filesystem, shell, web, kb, spawn, cron."

### Extractable (move to plugins)

| Tool(s) | Plugin Package | Why Extract |
|---------|---------------|-------------|
| `firecrawl_scrape`, `firecrawl_search` | `picobot-firecrawl` | Premium API dependency, already conditional on API key |
| `browser` | `picobot-browser` | Heavy dep (playwright), niche use case, already conditional on optional dep |

These are the two tool sets that are already conditionally loaded in `_register_default_tools()` — they have external deps and gate on availability. They're natural plugin candidates.

**Note on browser**: The MCP ecosystem has mature Playwright/Puppeteer servers (see `plugin-system/enquiry-6.md`). An alternative to extracting browser as a Python plugin is to drop it entirely and recommend users configure a Playwright MCP server instead. Decision deferred to Phase 3 — firecrawl proves the plugin pattern first.

Future candidates as the ecosystem grows: git tools, code analysis, image generation, database access, etc. — born as plugins, never in core.

---

## 2. Proving Ground: `picobot-firecrawl`

Firecrawl is the ideal first extraction (identified in report Section 4 and implementation-plan):

- **Zero coupling**: Only imports `Tool` base class and `os`/`json` stdlib. No references to `AgentLoop`, `KnowledgeBase`, config, or any picobot internals.
- **Already conditional**: `loop.py:172-175` — only registered when `self.firecrawl_api_key` is set. Removing it changes nothing for users without a key.
- **Lazy import**: The `firecrawl` SDK is already lazy-imported inside `_get_client()`. Easy to make it a package dependency of the plugin.
- **Clean boundary**: Two tools (`firecrawl_scrape`, `firecrawl_search`), one shared helper (`_get_client`), one config value (`api_key`).
- **Self-contained tests**: Can be tested with mocked `AsyncFirecrawl` client, no picobot fixtures needed.
- **MCP alternative exists**: `@anthropic/mcp-server-firecrawl` exists, so users who prefer MCP over entry-point plugins have an option (report Section 8).

### Package Layout

```
picobot-firecrawl/
├── pyproject.toml
├── LICENSE
├── README.md
├── src/
│   └── picobot_firecrawl/
│       ├── __init__.py
│       ├── tools.py          # FirecrawlScrapeTool, FirecrawlSearchTool
│       └── descriptor.md     # Tool group descriptor (bundled as package data)
├── skills/
│   └── firecrawl/
│       └── SKILL.md          # Optional: teaches agent when/how to use firecrawl vs web_fetch
└── tests/
    └── test_tools.py
```

### pyproject.toml

```toml
[project]
name = "picobot-firecrawl"
version = "0.1.0"
description = "Firecrawl web scraping and search tools for picobot"
requires-python = ">=3.11"
dependencies = [
    "picobot-core>=0.1.0",
    "firecrawl-py>=1.0",
]

[project.entry-points."picobot.tools"]
firecrawl_scrape = "picobot_firecrawl.tools:FirecrawlScrapeTool"
firecrawl_search = "picobot_firecrawl.tools:FirecrawlSearchTool"

[project.entry-points."picobot.descriptors"]
firecrawl = "picobot_firecrawl:descriptor.md"

[project.entry-points."picobot.skills"]
firecrawl = "picobot_firecrawl:skills/firecrawl"
```

### Skill bundling

The plugin-system report (Section 4, Layer 3) emphasizes that plugins should bundle skills alongside tools: "An a11y plugin is not just 2 tools — it is 2 tools + a skill that teaches the agent." For firecrawl, the skill is lightweight — guidance on when to use `firecrawl_scrape` vs `web_fetch` (JS-heavy sites, SPAs, content behind renders). The `picobot.skills` entry point makes the skill discoverable by picobot's SkillsLoader.

### Descriptor (shipped with plugin)

```markdown
---
title: "Firecrawl Web Scraping"
topic: tools
tags: [web, scrape, firecrawl, javascript, search, crawl]
source: entry-point
package: picobot-firecrawl
skill: firecrawl
created: 2026-02-25T00:00:00
updated: 2026-02-25T00:00:00
---

# Firecrawl Web Scraping

JS-rendered web scraping and search via the Firecrawl API.
Better than web_fetch for JavaScript-heavy sites, SPAs, and
pages that require rendering.

## When to Use

- Scraping JS-rendered or SPA pages that web_fetch can't handle
- Searching the web and scraping result pages in one step
- Extracting clean markdown from complex web pages

## Tools

### firecrawl_scrape
Scrape a URL and extract clean markdown content.
- `url` (string, required): URL to scrape
- `formats` (array of string): Output formats — markdown, html, links

### firecrawl_search
Search the web with optional content scraping of result pages.
- `query` (string, required): Search query
- `limit` (integer, 1-10): Max results
- `scrapeResults` (boolean): Also scrape markdown from result pages
```

This descriptor gets copied to `~/.picobot/workspace/knowledge/tools/` on install, making the tools discoverable via `tool_search`.

---

## 3. `picobot-core` Extraction

Before any plugin can exist independently, the shared interface needs to be a separate package. Plugins depend on `picobot-core`, not on `picobot` itself.

### What moves to `picobot-core`

```
picobot-core/
├── pyproject.toml
├── src/
│   └── picobot_core/
│       ├── __init__.py       # exports Tool, ToolRegistry
│       ├── tool.py           # Tool ABC, validate_params, to_schema
│       └── registry.py       # ToolRegistry (name → Tool dict, register/execute)
```

That's it. Minimal surface area. `PathGuard` and config models stay in picobot — plugins don't need them.

This aligns with the report's recommendation: "Plugin packages depend on `picobot`" (Section 4 template). We deviate slightly by extracting just the `Tool` ABC into `picobot-core` to avoid pulling the full picobot dependency into lightweight plugins. Picobot re-exports for backward compat.

### Import Path

```python
# Plugin code
from picobot_core import Tool

# Picobot itself re-exports for backward compat
# picobot/agent/tools/base.py
from picobot_core import Tool  # re-export
```

### pyproject.toml

```toml
[project]
name = "picobot-core"
version = "0.1.0"
description = "Core tool interface for picobot plugins"
requires-python = ">=3.11"
dependencies = []  # zero deps — just the ABC
```

---

## 4. Plugin Discovery & Loading

### Discovery (already implemented)

`discover_tool_plugins()` in `picobot/agent/plugins.py` scans `picobot.tools` entry points. Currently not wired into the agent loop. The report (Section 4) calls this the immediate action: "Add `importlib.metadata.entry_points()` discovery to `_register_default_tools()`. ~20 lines of code."

### Wiring into the loop

Two loading paths, both work:

**Path A — Eager (on session start):**
Add to `_register_default_tools()`:

```python
# After registering core tools...
from picobot.agent.plugins import discover_tool_plugins
for tool_cls in discover_tool_plugins(disabled=self.plugins_disabled):
    try:
        tool = tool_cls()  # or tool_cls(api_key=...) via config
        self.tools.register(tool)
    except Exception as e:
        logger.warning(f"Failed to init plugin tool {tool_cls}: {e}")
```

**Path B — Lazy (via tool_search):**
Agent calls `tool_search("firecrawl")` → finds descriptor → `ToolGroupRegistry` resolves `source: entry-point` → loads and registers tools.

This is the report's "Strategy 2: Tool Search" (Section 5), already implemented in T7 of the implementation plan.

**Recommendation**: Support both. Eager for installed plugins the user wants always-available. Lazy via `tool_search` for on-demand discovery. Picobot config controls which:

```json
{
  "plugins": {
    "disabled": [],
    "lazy": ["picobot-firecrawl"]
  }
}
```

Default: eager. Lazy is opt-in for users who want to keep their tool set minimal until needed.

### Descriptor Sync

When picobot discovers entry-point plugins, it checks that their KB descriptors exist:

```python
def sync_plugin_descriptors():
    """Ensure installed plugins have KB descriptors."""
    from importlib.resources import files as pkg_files
    from importlib.metadata import entry_points

    kb_tools_dir = Path("~/.picobot/workspace/knowledge/tools/").expanduser()

    # Copy descriptors from installed plugins
    for ep in entry_points(group="picobot.descriptors"):
        desc_path = kb_tools_dir / f"plugin-{ep.name}.md"
        if not desc_path.exists():
            try:
                resource = ep.load()  # path to descriptor.md in package
                content = pkg_files(resource).read_text()
                desc_path.write_text(content)
            except Exception:
                pass  # generate a minimal one from tool metadata

    # Clean up descriptors for uninstalled plugins
    installed_names = {ep.name for ep in entry_points(group="picobot.descriptors")}
    for desc_file in kb_tools_dir.glob("plugin-*.md"):
        plugin_name = desc_file.stem.removeprefix("plugin-")
        if plugin_name not in installed_names:
            desc_file.unlink()
```

Runs on: `picobot plugin install/uninstall` and lazily on first `tool_search`.

---

## 5. Plugin Config

Plugins read config via env vars or constructor args. This is the simplest approach — the report (Section 8) explicitly says "What Not to Build" includes complex plugin config systems.

The current `FirecrawlScrapeTool.__init__` already falls back to `FIRECRAWL_API_KEY` env var:

```python
def __init__(self, api_key: str | None = None):
    self.api_key = api_key or os.environ.get("FIRECRAWL_API_KEY", "")
```

When loaded as a plugin, users set the env var. This works for the proving ground.

---

## 6. GitHub Plugin Marketplace

### Timing: Phase 4, Not Phase 1

The plugin-system report (Section 8, "What Not to Build") explicitly recommends against building a marketplace early: "PyPI is the registry. `uv pip install` is the installer." And: "Not until there are 5+ community plugins" (Phase B/C).

The marketplace is a Phase 4 goal — only built after the plugin pattern is proven with firecrawl and at least one community plugin exists. Until then, `uv pip install picobot-firecrawl` is sufficient.

### Structure (when built)

```
github.com/picobot-plugins/registry
├── registry.json          # machine-readable index
├── README.md              # human-readable catalog
└── CONTRIBUTING.md        # how to submit a plugin
```

Start with a registry-only repo. Each plugin lives in its own repo (or wherever the author wants). The registry just points to them.

### registry.json

```json
{
  "version": 1,
  "plugins": [
    {
      "name": "picobot-firecrawl",
      "description": "JS-rendered web scraping and search via Firecrawl API",
      "version": "0.1.0",
      "repo": "https://github.com/picobot-plugins/picobot-firecrawl",
      "pypi": "picobot-firecrawl",
      "source": "entry-point",
      "tools": ["firecrawl_scrape", "firecrawl_search"],
      "skills": ["firecrawl"],
      "tags": ["web", "scrape", "firecrawl", "javascript"],
      "requires": ["picobot-core>=0.1.0", "firecrawl-py>=1.0"],
      "config_keys": ["FIRECRAWL_API_KEY"]
    },
    {
      "name": "picobot-browser",
      "description": "Browser automation via Playwright",
      "version": "0.1.0",
      "repo": "https://github.com/picobot-plugins/picobot-browser",
      "pypi": "picobot-browser",
      "source": "entry-point",
      "tools": ["browser"],
      "skills": ["browser-automation"],
      "tags": ["browser", "automation", "playwright", "screenshot"],
      "requires": ["picobot-core>=0.1.0", "playwright>=1.40"],
      "config_keys": ["tools.browser"]
    }
  ],
  "mcp_servers": [
    {
      "name": "firecrawl-mcp",
      "description": "Firecrawl via MCP (alternative to picobot-firecrawl entry-point plugin)",
      "source": "mcp",
      "package": "@anthropic/mcp-server-firecrawl",
      "config_template": {
        "command": "npx",
        "args": ["-y", "@anthropic/mcp-server-firecrawl"],
        "env": {"FIRECRAWL_API_KEY": "..."}
      },
      "tags": ["web", "scrape", "firecrawl"]
    }
  ]
}
```

**MCP servers in the registry**: The report (Section 6) positions MCP as the primary mechanism for external tool integration. The registry should list both entry-point plugins and MCP server configs, since they serve the same discovery need. An `mcp_servers` section lets `picobot plugin install firecrawl-mcp` write the MCP config to `config.json` automatically.

### CLI Commands (Phase 4)

```
picobot plugin install <name>     # resolve from registry → uv pip install (or write MCP config)
picobot plugin uninstall <name>   # uv pip uninstall + remove descriptor
picobot plugin update [name]      # uv pip install --upgrade
picobot plugin list               # installed + available from registry
picobot plugin search <query>     # search registry by name/tags/description
picobot plugin info <name>        # show details, tools, config needed
```

Implementation: `picobot/cli/plugin_commands.py` as a typer sub-app.

The report (Section 8) says "custom plugin CLI" is in "What Not to Build" for Phase A. That's fine — Phase 4 is when this gets built, well after the plugin pattern is proven. Until then, `uv pip install` works.

### Registry Fetch & Caching

```python
REGISTRY_URL = "https://raw.githubusercontent.com/picobot-plugins/registry/main/registry.json"
CACHE_TTL = 3600  # 1 hour

def fetch_registry() -> dict:
    cache = Path("~/.picobot/cache/registry.json").expanduser()
    if cache.exists() and (time.time() - cache.stat().st_mtime) < CACHE_TTL:
        return json.loads(cache.read_text())
    resp = httpx.get(REGISTRY_URL, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data))
    return data
```

Offline: falls back to cache, or to installed plugins (entry points still work without registry).

---

## 7. Local Directory Plugins (Development)

The report (Section 7) recommends local directory plugins for project-specific tools:

```json
{
  "plugins": {
    "local_dirs": ["./plugins/my-custom-tool"]
  }
}
```

This is lower priority than entry-point plugins but important for the development loop. When authoring `picobot-firecrawl`, the workflow is:

1. Clone the plugin repo locally
2. `uv pip install -e ./picobot-firecrawl` (editable install — entry points work immediately)
3. Edit, test, iterate

Editable installs via `uv pip install -e` already provide the local-dev experience. A separate `local_dirs` config mechanism is only needed for plugins that aren't Python packages (e.g., just a `tools.py` + `SKILL.md` directory). Defer this until there's demand.

---

## 8. Migration Path

### Relationship to report phasing

The report's phasing (Section 8):
- **Phase A** (now): Entry point discovery + MCP client + extract firecrawl
- **Phase B** (5+ plugins): `picobot plugin install` CLI, local dir plugins, Tool Search scaling
- **Phase C** (community): Marketplace, plugin hooks, settings overlay

This plan's phasing maps to:
- Phase 1-2 = report's Phase A
- Phase 3 = report's Phase A/B boundary
- Phase 4-5 = report's Phase B/C

### Phase 1: Extract `picobot-core`

1. Create `picobot-core/` as a separate package (can start as a directory in this repo, split to own repo when ready)
2. Move `Tool` ABC and `ToolRegistry` to it
3. `picobot` depends on `picobot-core`, re-exports `Tool` from `picobot.agent.tools.base`
4. All existing tests pass — pure refactor

### Phase 2: Extract `picobot-firecrawl` (proving ground)

1. Create `picobot-plugins/picobot-firecrawl` GitHub repo
2. Copy `FirecrawlScrapeTool`, `FirecrawlSearchTool`, `_get_client` from `picobot/agent/tools/firecrawl.py`
3. Add skill (SKILL.md with usage guidance)
4. Add `pyproject.toml` with entry points (`picobot.tools`, `picobot.descriptors`, `picobot.skills`), descriptor, tests
5. Wire `discover_tool_plugins()` into `_register_default_tools()` (eager path)
6. Remove firecrawl from picobot's `_register_default_tools()` (the 4-line conditional block at `loop.py:172-175`)
7. Remove `picobot/agent/tools/firecrawl.py` from this repo
8. Remove `firecrawl-py` from picobot's dependencies (it becomes the plugin's dep)
9. Remove `FirecrawlConfig` from `picobot/config/schema.py` (config moves to env var)
10. Update tool group descriptor for KB discovery
11. Run full test suite — firecrawl tests move to plugin repo, picobot tests that referenced firecrawl updated

### Phase 3: Browser decision

Choose one of:
- **A**: Extract `picobot-browser` as entry-point plugin (same pattern as firecrawl, harder due to `BrowserManager` lifecycle)
- **B**: Drop built-in browser, recommend Playwright MCP server instead (see `enquiry-6.md` — mature MCP servers exist)
- **C**: Keep browser in core as an optional dep (status quo, just don't extract it)

Decision informed by how firecrawl extraction goes and whether MCP client is integrated by then.

### Phase 4: Marketplace infrastructure (report Phase B/C)

Only after 2+ plugins exist and there's a reason to discover them:

1. Create `picobot-plugins/registry` GitHub repo with `registry.json`
2. Implement `picobot plugin` CLI commands
3. Document plugin authoring guide
4. Include MCP server configs in registry alongside entry-point plugins

### Phase 5: Community (report Phase C)

1. `CONTRIBUTING.md` in registry repo: how to submit
2. CI validation: entry points resolve, descriptor parses, tests pass
3. Optional: plugin signing / checksum verification
4. Hook system for plugins (if demonstrated need — report says "not until there is demonstrated need")

---

## 9. What Changes in This Repo

Summary of deletions/modifications in picobot when firecrawl is extracted:

| File | Change |
|------|--------|
| `picobot/agent/tools/firecrawl.py` | **Delete** |
| `picobot/agent/loop.py:172-175` | Remove firecrawl conditional block |
| `picobot/agent/loop.py` | Add `discover_tool_plugins()` call in `_register_default_tools()` |
| `picobot/config/schema.py` | Remove `FirecrawlConfig` (or keep as dead config — harmless) |
| `pyproject.toml` | Remove `firecrawl-py` from deps, add `picobot-core` |
| `tests/` | Remove/update firecrawl-specific tests |

Net effect: **~120 lines removed** from picobot, tool still works identically for users who `uv pip install picobot-firecrawl`.

---

## 10. Alignment with Research

### Confirmed by research

| Decision | Source |
|----------|--------|
| Core tool list (fs, shell, web, kb, spawn, cron) | report Section 4 |
| Firecrawl as first extraction | report Section 4, Section 8 |
| Entry points as primary distribution | report Section 7 |
| Tool Search for lazy loading (already built) | report Section 5 Strategy 2, implementation-plan T7 |
| Skills bundled with plugins | report Section 4 Layer 3 |
| MCP servers as alternative to entry-point plugins | report Section 6, mcp-report |
| Marketplace deferred until community exists | report Section 8 "What Not to Build" |

### Deliberate deviations from research

| Decision | Report says | We do instead | Rationale |
|----------|-----------|---------------|-----------|
| `picobot-core` package | Plugins depend on `picobot` | Plugins depend on `picobot-core` | Avoids pulling full picobot dep tree into lightweight plugins |
| GitHub registry | "PyPI is the registry" | GitHub registry.json + PyPI | PyPI has no browsing/discovery UX for picobot-specific plugins; a curated registry adds discoverability |
| Marketplace in Phase 4 | Phase C "when there is a community" | Phase 4 after 2+ plugins | We'll have 2 plugins (firecrawl + browser) by then — enough to justify basic infrastructure |

### Open from research, resolved here

| Question | Resolution |
|----------|-----------|
| "Should picobot just use MCP for everything?" (report Section 8) | No — entry-point plugins for Python-native tools (firecrawl, browser), MCP for external services (GitHub, databases). Both in registry. |
| "Browser: extract or drop?" (report Section 4) | Deferred to Phase 3, decide after firecrawl proves pattern. MCP alternative exists. |
| "Plugin config mechanism?" | Env vars + constructor args (Option C). No custom config system. |
| "Hook system for plugins?" | Not now. Report says Phase C. |

---

## 11. Risk Assessment

| Risk | Mitigation |
|------|-----------|
| Users with firecrawl configured lose it on upgrade | Migration note in changelog; `uv pip install picobot-firecrawl` is a one-liner |
| `picobot-core` API instability breaks plugins | Semver. `Tool` ABC has been stable since inception — 4 abstract methods, unlikely to change |
| Registry unavailable | Offline fallback to local cache + installed entry points. Entry points work without any registry. |
| Entry point scanning is slow | It's not — `importlib.metadata.entry_points()` is fast, cached by Python. No measurable impact |
| Third-party plugins inject malicious tools | Entry points are opt-in (user installs the package). Registry PR review for listed plugins |
| Over-engineering the plugin system | Report's phasing is the guard rail: only build what's needed at each phase. Phase A is ~20 lines of new code in loop.py |

---

## 12. Open Questions

1. **Should `picobot-core` live in its own repo from day one?** For the proving ground, it can be a subdirectory here published as a separate package. Split to own repo when a second plugin needs it.

2. **Browser extraction timeline?** After firecrawl proves the pattern. Browser has the `BrowserManager` lifecycle complication but is otherwise clean. The MCP alternative (Playwright MCP server) may make extraction unnecessary.

3. **Toolset composition patterns?** The report (Section 9, from framework-adoption research) recommends porting PydanticAI's `FilteredToolset`/`PrefixedToolset` patterns to `ToolRegistry` (~150 LOC). Not directly related to plugin extraction but helps manage plugin tools at scale. Could be done in parallel with Phase 2.

4. **`picobot.skills` entry point loader?** Picobot's `SkillsLoader` currently scans workspace directories. Need to extend it to also scan `picobot.skills` entry points to find plugin-bundled skills. Small addition (~30 LOC) needed in Phase 2.
