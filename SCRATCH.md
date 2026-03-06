# Scratch

## To Claude

<!-- Tim leaves messages here for Claude Code to read at session start -->

<!-- all previous items completed and moved to To Human section -->


## To Human

<!-- Claude Code leaves messages here for Tim to read -->

### Actionable findings (from prior research)

- **Session/log consolidation**: Sessions are a lossy subset of logs (17x less data). On resume, tool results are lost. Short-term: reconstruct from logs on resume. Long-term: eliminate sessions as separate store, use logs as single source of truth with a conversation view.
- **Tool calls are sequential/blocking**: Sub-agents are the concurrency mechanism. No change needed but informs bulk delegation design (item 4).

## To Implement

_From USE_CASE_TRANSCRIPT.md review — ordered by impact._

### 1. Progress-gated auto-continue (highest impact) [ IN DEVELOPMENT ]

Replace the fixed turn limit with a continuation gate:

```
continue if (
    (tool_calls_with_results > 0 in last 3 turns)
    AND NOT (objective_satisfied)  -- LLM check, cheap/cached
    AND (total_turns < hard_cap)   -- safety net (200-500)
)
```

- Text-only turns (narration without tool calls) do NOT count as progress
- `_check_progress()`: look at last N turns for successful tool calls
- `_check_done()`: lightweight LLM call to check objective satisfaction (low max_tokens, optionally cheaper model)
- Hard cap as absolute safety net — can be high since progress gate catches stuck loops early
- Soft limit (current 20) triggers the gate; below soft limit, always continue
- Reference: OpenHands stuck detection (repeating cycles 4+, action-error 3+, monologue 3+), MemGPT's request_heartbeat inversion, SWE-agent trajectory data (failed = 12.6-18.5% longer)
- Add `--max-turns` CLI flag and `--objective` flag to `process_direct()`

### 2. Execution-before-narration prompt [DONE]

Added "Act first, report after" to AGENTS.md `## Execution Style` section. Also removed "Explain what you're doing before taking actions" from General Guidelines (contradicted the new directive).

### 3. Reduce menu-driven responses [DONE]

Added "Don't present menus" to AGENTS.md `## Execution Style` section. Stop hook extension deferred — the existing objective check at soft_limit already catches premature stops; the prompt change addresses the menu behavior directly.

### 4. Bulk delegation guidance [DONE]

Added "Delegate bulk work" to AGENTS.md `## Execution Style` section. Sub-agent template deferred — existing sub-agent preamble + self-contained spawn instructions are sufficient for now.

### 5. KB delete support (~30 LOC)

Add `action: "delete"` to the `kb` tool. Implementation: `(self.base / path).unlink()` with same path guard checks as `read()`. Transcript exposed this gap — picobot couldn't remove a deprecated KB entry.

**[TIM THOUGHT]** - What if the agent just wrote to kb using the file tool and indexing happened in background... kb wouldn't have structural or api protection of purpose etc, but could have strong guidance in prompt about where knowledge, project, task files should live.. we could also simplify and just have it be a subset of the workspace but have a more general workspace level indexing and a generic local search tool(?)



### 7. Filesystem as persistent memory / long tool output offloading

Manus treats the filesystem as unlimited persistent storage — compresses context by dropping content but preserving file paths for on-demand retrieval, making compression restorable rather than lossy. Large tool outputs are saved to disk with references rather than held in context.

Apply to picobot:
- When tool results exceed a threshold (e.g. 4k chars), write to a workspace scratch file and return a reference (`[full output saved to .picobot/scratch/tool_result_abc123.md]`) instead of inlining
- On context compression, file paths survive — agent can re-read if needed
- This directly addresses the context window pressure from web_fetch, exec, and read_file on large files
- Related to item 6 (turn budgeting) — reduces token cost per turn

### 8. Project-specific TODO.md for task tracking

The transcript showed the agent naturally creating a project-local `agent-use-cases/TODO.md` rather than using the global workspace `TODO.md`. This is actually the right instinct for project-scoped work.

- Update planning-first guidance (item 2/3) to instruct: "For multi-step tasks, create a TODO.md in the project directory (not the global workspace TODO) with checkbox items. Re-read it each turn. Mark items done as you complete them."
- Accept the overhead — Manus found ~1/3 of actions were todo maintenance but it's worth it for staying on task. Can optimize later.
- Tie into auto-continue (item 1): the progress gate can check TODO.md — items being checked off = verifiable progress

### 9. Workspace tree in system prompt

Add a `tree`-style workspace listing to the system prompt so the agent has structural awareness without needing to `list_dir` first.

- Generate at session start via `context.py` — shallow tree (depth 2-3) of workspace directory
- Inject as a `## Workspace Structure` section in the system prompt
- **Size warning**: set a threshold (e.g. 500 files / 2k tokens). If workspace exceeds it, truncate to top-level dirs + counts and warn in prompt: "Large workspace — use list_dir for details"
- Aider's repo map achieves ~98% token reduction via tree-sitter + PageRank. We don't need that complexity yet but the principle applies: give structure, not content
- Refresh on each turn would invalidate prompt cache — consider refreshing only when files are created/deleted (track via tool call log)

### 10. Task-specific tool loading / tool culling

Report finding: "a small set of capability primitives outperforms 100 specialized tools" and "minimal functional overlap" reduces ambiguity. Cursor found models need explicit instructions for when NOT to invoke tools.

Currently picobot loads all tools at init. As tool count grows (MCP, plugins), this pollutes the system prompt with schemas the agent doesn't need.

- tool_search already exists for dynamic discovery — make it the default path for non-core tools
- Define a "core" set always loaded (read, write, edit, list, exec, kb, spawn) — matches what sub-agents get
- Everything else (web_search, web_fetch, browser, cron, tool_search itself) loaded on demand via tool_search
- This is the direction the codebase is already heading with `tool_groups.py` and `tool_search.py` — formalize it

### 11. Research: system prompts and configs from top agents

Further research into what we can learn from known system prompts and instructions — both from well-evaluated products (Claude Code, SWE-agent, OpenHands, Cursor, Aider) and from community-shared configs that claim strong results on specific tasks (e.g. OpenClaw configurations).

Research questions:
- What specific prompt patterns correlate with benchmark performance? (workflow phases, negative constraints, identity framing)
- Are there reusable prompt modules we can extract and adapt? (e.g. "verification step" prompt, "exploration before implementation" prompt)
- What do high-performing community configs (OpenClaw, Roo Code custom modes, Cursor rules) do differently from vendor defaults?
- Can we build a prompt pattern library in the KB for picobot to draw from?

### 12. Research: open source Manus competitors

Manus pioneered several patterns (filesystem-as-memory, todo rewriting, structured variation, KV-cache optimization). What open source projects implement similar patterns?

Research questions:
- Closest OSS to Manus in architecture and capability?
- How do they handle context engineering, task persistence, and long-running autonomy?
- What can we adopt directly vs. what needs adaptation for picobot's architecture?
- Candidates to investigate: OpenHands, SWE-agent, Aider, AutoGPT, CrewAI, BabyAGI descendants, AgentGPT, GPT-Engineer

### Future roadmap: knowledge graph for non-code workspaces

Aider's tree-sitter + PageRank repo map achieves ~98% token reduction for code. For non-code tasks (research projects, document collections, use-case libraries), we need a different graph structure.

- Existing knowledge graph code could be repurposed
- Nodes = files/KB entries, edges = references/tags/topic relationships
- Use for context curation: given a user query, PageRank-style scoring to identify most relevant files
- Would replace/complement the brute-force workspace tree (item 9) at scale
- Deferred — solve items 9 and 10 first, revisit when workspace size becomes a real bottleneck

## Notes
