# Roadmap: picobot

- **Date**: 2026-03-07
- **Target**: Open source release + PyPI publish
- **Effort**: 3–4 weeks (Phase 9 is well-researched; launch prep is the long tail)

## Why This Target

The core is solid (655 tests, 8 phases, real eval framework) and the Phase 9 features are pre-researched with no architectural changes needed. A PyPI release + HN post is achievable and would attract early users whose feedback matters more than more features.

## Steps to Ship

### Phase 9A: MCP Server Mode (highest leverage, ~1 week)
- [ ] Implement `picobot serve-mcp` command using FastMCP server primitives
- [ ] Expose KB read/write, sub-agent spawn, and tool_search as MCP tools
- [ ] Add `mcp_server` section to config schema (host, port, auth token)
- [ ] Write `docs/mcp-server.md` with Claude Desktop / VS Code Copilot setup instructions
- [ ] Add integration test: spin up server, connect client, round-trip a KB read

### Phase 9B: Semantic KB Search (~4 days) [REVIEW IMPLEMENTATION STATUS]
- [ ] Wire nomic embeddings (dep already declared) into `knowledge.py` search path
- [ ] Add FTS5 SQLite index alongside existing YAML frontmatter search
- [ ] Implement hybrid reranking: frontmatter match + embedding cosine + FTS5 BM25
- [ ] Add `picobot kb reindex` CLI command to build/rebuild the index
- [ ] Extend eval tasks to cover KB recall at >50 entries

### Phase 9D: PyPI Launch (~3 days)
- [ ] Audit `pyproject.toml`: classifiers, homepage, readme, license
- [ ] Polish `README.md`: add architecture diagram, quick-start GIF/screenshot, badge strip
- [ ] Tag `v0.9.0`, push to PyPI via `uv publish`
- [ ] Write "building a reliable agent loop" blog post (use `docs/roadmap.md` + `docs/features.md` as source)
- [ ] Post to Hacker News / r/LocalLLaMA

