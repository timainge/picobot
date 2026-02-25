# Plugin System — Testing Guide

How to author, register, and test each plugin type end-to-end.

---

## 1. Entry-Point Plugins (pip packages)

### Authoring a plugin

Create a Tool subclass anywhere in a Python package:

```python
# my_plugin/tools.py
from typing import Any
from picobot.agent.tools.base import Tool

class GreetTool(Tool):
    @property
    def name(self) -> str:
        return "greet"

    @property
    def description(self) -> str:
        return "Say hello to someone"

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {"who": {"type": "string"}},
            "required": ["who"],
        }

    async def execute(self, **kwargs) -> str:
        return f"Hello, {kwargs['who']}!"
```

Register it in the package's `pyproject.toml`:

```toml
[project.entry-points."picobot.tools"]
greet = "my_plugin.tools:GreetTool"
```

Install with `uv pip install -e ./my_plugin` (or `pip install`).

### Verifying discovery

```python
from picobot.agent.plugins import discover_tool_plugins, list_plugin_info

# Check what's installed
for info in list_plugin_info():
    print(f"{info['name']}: loaded={info['loaded']} error={info['error']}")

# Get the classes
classes = discover_tool_plugins()
for cls in classes:
    print(f"  {cls.__name__} -> tool name: {cls().name if callable(cls) else '?'}")
```

### Testing in isolation (mocked entry points)

No installed packages needed — mock `entry_points()`:

```python
from unittest.mock import MagicMock, patch
from picobot.agent.plugins import discover_tool_plugins

def _ep(name, cls):
    ep = MagicMock()
    ep.name = name
    ep.load = MagicMock(return_value=cls)
    return ep

with patch("picobot.agent.plugins.entry_points", return_value=[_ep("greet", GreetTool)]):
    tools = discover_tool_plugins()
    assert len(tools) == 1
    assert tools[0] is GreetTool
```

### Disabling plugins

```json
// ~/.picobot/config.json
{ "plugins": { "disabled": ["greet"] } }
```

Existing tests: `tests/test_plugins.py`

---

## 2. MCP Server Tools

### Setup

Add a server to `~/.picobot/config.json`:

```json
{
  "tools": {
    "mcp_servers": {
      "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": { "GITHUB_TOKEN": "ghp_..." }
      },
      "local": {
        "url": "http://localhost:8080/mcp"
      }
    },
    "mcp_security": {
      "allowed_tools": { "github": ["search_repositories", "get_file_contents"] },
      "output_max_tokens": 25000,
      "hash_tool_descriptions": true
    }
  }
}
```

Install the optional dep: `uv pip install picobot[mcp]`

### Manual verification

```python
import asyncio
from picobot.agent.tools.mcp_client import MCPClientManager

async def main():
    mgr = MCPClientManager(
        server_configs={"github": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"]}},
        security_config={"allowed_tools": {"github": ["search_repositories"]}},
    )
    await mgr.connect("github")
    tools = mgr.get_tools("github")
    for t in tools:
        print(f"{t.name}: {t.description[:60]}")
    result = await tools[0].execute(query="picobot")
    print(result[:200])
    await mgr.disconnect_all()

asyncio.run(main())
```

### Testing with mocks (no real servers)

```python
from unittest.mock import AsyncMock, MagicMock
from picobot.agent.tools.mcp_client import MCPClientManager, MCPToolProxy

MOCK_TOOL = {
    "name": "search",
    "description": "Search repos",
    "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}},
}

def test_proxy_name():
    proxy = MCPToolProxy("gh", MOCK_TOOL, MagicMock())
    assert proxy.name == "mcp_gh_search"

def test_allowlist():
    mgr = MCPClientManager(
        server_configs={"gh": {"command": "echo"}},
        security_config={"allowed_tools": {"gh": ["search"]}},
    )
    mgr._tool_defs["gh"] = [MOCK_TOOL, {"name": "delete", "description": "x", "inputSchema": {}}]
    mgr._connected.add("gh")
    names = [t.name for t in mgr.get_tools("gh")]
    assert "mcp_gh_search" in names
    assert "mcp_gh_delete" not in names

async def test_output_truncation():
    mgr = MCPClientManager(
        server_configs={"s": {"command": "echo"}},
        security_config={"output_max_tokens": 50},
    )
    mgr._connected.add("s")
    mgr._clients["s"] = AsyncMock()
    mgr._clients["s"].call_tool = AsyncMock(return_value="x" * 200)
    result = await mgr.call_tool("s", "t", {})
    assert len(result) < 200
```

### Guard behaviour

When `fastmcp` is not installed, `MCP_AVAILABLE` is `False` and `get_tools()` returns `[]`. No crash.

Existing tests: `tests/test_mcp_client.py`

---

## 3. Tool Group Descriptors (KB search integration)

Tool groups are markdown files in `~/.picobot/workspace/knowledge/tools/` that make tools discoverable via KB search.

### Writing a descriptor

```markdown
---
title: "My Custom Tools"
topic: tools
tags: [custom, example, automation]
source: entry-point
package: my-plugin
skill: my-workflow
created: 2026-02-25T10:00:00
updated: 2026-02-25T10:00:00
---

# My Custom Tools

Automation tools for X.

## When to Use

- When you need to do X

## Tools

### greet
Say hello to someone.
- `who` (string, required): Person to greet

### farewell
Say goodbye.
- `who` (string, required): Person to bid farewell
```

### Parsing

```python
from picobot.agent.tool_descriptors import parse_tool_group

with open("tools/my-tools.md") as f:
    desc = parse_tool_group(f.read())

assert desc.title == "My Custom Tools"
assert desc.source == "entry-point"
assert desc.tool_names == ["greet", "farewell"]
assert desc.skill == "my-workflow"
```

### Verifying KB indexing

After placing a descriptor in `~/.picobot/workspace/knowledge/tools/`:

```bash
picobot agent -m "Search KB for 'custom automation'" --show-tools
```

The descriptor will be indexed by both FTS5 (BM25 + stemming) and embeddings, and appear in search results.

Existing tests: `tests/test_tool_descriptors.py`, `tests/test_fts_search.py`

---

## 4. FTS5 Search

The KB search pipeline uses SQLite FTS5 with Porter stemming. Verify it works:

```python
from picobot.agent.knowledge import KnowledgeBase

kb = KnowledgeBase(workspace=Path("/tmp/test-ws"))
kb.ensure_structure()
kb.store("domains", "Python testing", "How to test with pytest.", tags=["python", "testing"])
kb.store("domains", "Rust basics", "Getting started with Rust.", tags=["rust"])

result = kb.search("python testing")
assert "Python testing" in result
```

Key behaviours to test:
- **Stemming**: search "running" matches "run" in documents
- **Topic scoping**: `search("x", topic="user")` only returns user/ entries
- **Index invalidation**: after `store()`, new entries appear without manual rebuild

Existing tests: `tests/test_fts_search.py`, `tests/test_knowledge.py`

---

## 5. Embedding Index

Semantic search via `nomic-embed-text-v1.5`. Optional dep — all tests use mocks.

```python
from unittest.mock import MagicMock, patch
import numpy as np
from picobot.agent.knowledge_embeddings import EmbeddingIndex

def mock_embed(texts, **kwargs):
    vecs = [np.random.randn(768).astype(np.float32) for _ in texts]
    return {"embeddings": [v.tolist() for v in vecs]}

with patch("picobot.agent.knowledge_embeddings.nomic_embed") as m:
    m.text = MagicMock(side_effect=mock_embed)
    with patch("picobot.agent.knowledge_embeddings.NOMIC_AVAILABLE", True):
        idx = EmbeddingIndex(cache_path=Path("/tmp/test.npz"))
        idx.build([{"doc_id": "a.md", "title": "A", "tags": [], "body": "content"}])
        results = idx.search("content")
        assert len(results) > 0
```

Existing tests: `tests/test_knowledge_embeddings.py`

---

## Running the full test suite

```bash
uv pip install -e ".[dev]"       # install with dev deps
pytest tests/ -v                  # all 565 tests
pytest tests/test_plugins.py -v   # just plugin discovery
pytest tests/test_mcp_client.py -v  # just MCP client
pytest tests/test_fts_search.py -v  # just FTS5
pytest tests/test_tool_descriptors.py -v  # just descriptors
pytest tests/test_knowledge_embeddings.py -v  # just embeddings
ruff check picobot/ tests/        # lint
```

---

## What's not yet testable (Wave 2+)

These depend on integration tasks not yet implemented:

| Component | Task | Blocked on |
|-----------|------|------------|
| `tool_search` tool in agent loop | T7 | T4 (RRF fusion), T6 (tool group indexing) |
| MCP-to-descriptor auto-generation | T11 | T10 + T5 (done, needs bridge) |
| Plugin-to-descriptor auto-generation | T12 extension | T5 (done, needs bridge) |
| HyPE question generation | T3 | T2 (done, needs LLM wiring) |
| Sub-agent tool inheritance | T9 | T7 |
