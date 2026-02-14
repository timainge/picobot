# Scratch

---

## Next Up (mini plan)

### [ ] Sub-agent status listing

Two complementary mechanisms:

- **CLI command** (`picobot subagents` or `picobot agent --status`): user-facing, shows running/completed sub-agents, timestamps, labels.
- **`check_subagents` tool**: agent-facing, reads the registry. Useful when agent needs to explicitly wait for results before proceeding (e.g. "I spawned 5 sub-agents, let me check if they're all done before summarizing").

Even with passive injection, the agent sometimes needs to explicitly check status.

### [ ] Context loss on sub-agent return (TODO anchoring)

**Problem:** By the time sub-agent results arrive (especially long-running ones), the parent's message history may be truncated. The original task context — including what should be done with the results — is lost.

**Two approaches:**

1. **Registry/dict:** Structured data (`{id, label, task, expected_action, status}`) persisted to disk. Robust, explicit, queryable. But it's a new system to build and maintain.

2. **TODO anchoring:** Every spawn creates/links to a TODO item: "Spawned sub-agent X to do Y. When results arrive, do Z." TODO.md is re-injected every turn (see `_load_todo()` in context.py), so these instructions survive context truncation. Sub-agent result gets appended to the TODO item on completion. Piggybacks on existing infrastructure.

**Leaning toward TODO anchoring** — simpler, self-documenting, uses existing infrastructure. The "what to do with results" instructions survive context loss because TODO.md is always re-read. A skill/convention that says "always create a TODO when spawning" enforces the pattern. Risk: model might not always follow convention, but that's prompt engineering not architecture.

Could also combine: TODO for human-readable tracking + a lightweight registry for structured status queries.

### [ ] Cleanup command (`picobot clean`)

Need a way to cleanly remove picobot's runtime artifacts without touching workspace or config. Separate from `wipe` (which resets workspace content).

**Full data inventory (`~/.picobot/`):**

```
~/.picobot/
├── config.json                    ← PRESERVE (API keys, model settings)
├── data/
│   ├── cron/jobs.json             ← Cron jobs (outside workspace, survives wipe)
│   ├── subagents/registry.json    ← Sub-agent registry
│   └── logs/*.jsonl               ← Tool call logs (per-session JSONL)
├── history/
│   └── cli_history                ← REPL readline history
├── sessions/
│   └── *.jsonl                    ← Conversation history (per-session)
└── workspace/                     ← Managed by wipe, not clean
    ├── .git/                      ← Git tracking (deleted by wipe)
    ├── knowledge/, skills/, *.md  ← User content (deleted by wipe)
```

No system-level services (launchd, systemd), no `~/Library/` files, no env vars created. All state is file-based.

**`picobot clean` scope:**

| Path | Action | Notes |
|------|--------|-------|
| `data/logs/*.jsonl` | DELETE | Tool call logs, safe to clear |
| `data/subagents/registry.json` | DELETE | Sub-agent registry, safe to clear |
| `history/cli_history` | DELETE | REPL history |
| `sessions/*.jsonl` | DELETE (or `--keep-sessions`) | Conversation history — might want to preserve |
| `data/cron/jobs.json` | Remove non-heartbeat | Or `--all-cron` to remove everything |
| `config.json` | PRESERVE | Unless `--full` flag |
| `workspace/` | PRESERVE | Use `wipe` for this |

**`picobot clean --full`** (nuclear option): removes entire `~/.picobot/` directory. For complete uninstall.

**Orphaned cron job detection:** A cron job is orphaned if its message references a workspace file that doesn't exist. Could scan job messages for file paths and check existence. Low priority but nice diagnostic.

**Wipe currently cleans:** workspace (rmtree), non-heartbeat cron jobs. Does NOT clean: config, logs, history, sessions.

