# Sub-agents

Sub-agents are background instances of the agent loop that handle independent tasks. The parent agent spawns them, continues its own work, and receives results when they complete.

## Why Sub-agents?

One context window isn't always enough. When the agent needs to:
- Research something without losing its current context
- Run a long task while continuing to respond to you
- Parallelize independent work items

It spawns sub-agents. Each one gets its own context, its own tool set, and its own session.

## Spawning

The agent uses the `spawn` tool:

```
spawn(task="Research Python asyncio best practices and store findings in KB", label="asyncio-research")
```

The `label` is optional but helpful — it shows up in notifications and the dashboard.

## What Sub-agents Get

Each sub-agent receives an isolated environment:

**Included:**
- System prompt (identity, bootstrap files, personality)
- Knowledge base access (search, read, store)
- Core tools: filesystem, shell, web search/fetch, browser, KB
- Skills summary (can read full skills on demand)

**Excluded at max depth:**
- `spawn` tool (prevents infinite recursion)
- `cron` tool (scheduling is the parent's concern)
- TODO.md (task tracking belongs to the parent)

## Depth Tracking

Sub-agents can spawn their own sub-agents, up to a configurable maximum depth:

```
Parent (depth 0) → Sub-agent (depth 1) → Sub-agent (depth 2, max)
```

At max depth (default 2), the `spawn` tool is not registered. The sub-agent's system prompt tells it to complete work directly rather than delegating.

Configure the limit:

```json
{
  "agents": {
    "defaults": {
      "maxSubagentDepth": 2
    }
  }
}
```

At depth 1 (one level below max), the sub-agent gets a different preamble explaining it can spawn but with limited depth remaining.

## Context Anchoring

When a sub-agent is spawned, a TODO.md entry is created:

```markdown
## Sub-agent: asyncio-research
- [ ] asyncio-research (spawned: "Research Python asyncio best practices")
```

When the sub-agent completes or fails, the entry is updated:

```markdown
- [x] asyncio-research — completed: "Found 5 key patterns, stored in domains/python-asyncio.md"
```

This anchoring means the parent agent remembers what it delegated even after context compression. TODO.md is injected every turn, so spawned task references survive indefinitely.

## Result Delivery

Results flow through the sub-agent registry (`~/.picobot/data/subagents/registry.json`):

1. Sub-agent finishes → registry entry updated with result (or error)
2. Next `process_direct()` call → pending results are prepended to the user message
3. LLM sees the results naturally as part of the conversation
4. Registry marks results as delivered

In interactive mode, a console notification appears immediately:

```
Sub-agent [asyncio-research] completed
```

In message mode (`-m`), the CLI waits up to 5 minutes for running sub-agents before exiting.

## Checking Status

The agent can check on its sub-agents:

```
check_subagents(action="list")
```

Returns all sub-agents for the current session with their status, depth, and timestamps.

```
check_subagents(action="check", id="abc123")
```

Returns full details for a specific sub-agent including the result if completed.

## Best Practices

- **Use labels.** A descriptive label makes it easy to track what each sub-agent is doing.
- **Keep tasks independent.** Sub-agents can't communicate with each other — design tasks that don't need coordination.
- **Use KB for results.** Have sub-agents store their findings in the KB rather than returning long text results. The parent can then read the KB entry.
- **Don't over-delegate.** Sub-agents add latency (full agent loop per task). Use them for genuinely independent work, not for simple tool calls.
- **Watch depth.** If you need more than 2 levels of sub-agents, the task decomposition probably needs rethinking.
