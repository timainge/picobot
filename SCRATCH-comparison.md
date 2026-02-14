# Nanobot vs Picobot: Side-by-Side Behavioral Comparison

Research comparison produced 2026-02-14.

---

## 1. System Prompt / Identity

### Nanobot

The identity block is generated in `nanobot/agent/context.py:_get_identity()`. Core text:

```
You are nanobot, a helpful AI assistant. You have access to tools that allow you to:
- Read, write, and edit files
- Execute shell commands
- Search the web and fetch web pages
- Send messages to users on chat channels
- Spawn subagents for complex background tasks
```

Key system prompt characteristics:
- Lists "Send messages to users on chat channels" as a core capability (reflects its multi-channel architecture)
- Memory reference points to `memory/MEMORY.md` and `memory/YYYY-MM-DD.md`
- Explicit instruction: "When remembering something, write to {workspace}/memory/MEMORY.md"
- Contains an `IMPORTANT` block telling the model NOT to use the `message` tool for normal conversation -- only for chat channel routing. This is a defense against the model confusing "responding" with "sending a message via tool."
- Includes `IDENTITY.md` in the bootstrap file list (5 files total: AGENTS.md, SOUL.md, USER.md, TOOLS.md, IDENTITY.md)
- `build_messages()` appends channel/chat_id context as a "Current Session" footer on the system prompt

Additional identity comes from workspace bootstrap files:
- **SOUL.md**: Personality traits (helpful, friendly, concise, curious), values (accuracy over speed, user privacy, transparency), communication style
- **AGENTS.md**: General agent guidelines, tool list, memory instructions, cron instructions, heartbeat task management instructions
- **TOOLS.md**: Detailed tool documentation with signatures, safety notes, examples, heartbeat management, and custom tool extension instructions
- **USER.md**: Template for user profile (name, timezone, preferences, work context)

### Picobot

Identity block from `picobot/agent/context.py:_get_identity()`:

```
You are picobot, a helpful AI assistant. You have access to tools that allow you to:
- Read, write, and edit files
- Execute shell commands
- Search the web and fetch web pages
- Spawn subagents for complex background tasks
```

Key differences:
- Does NOT list "Send messages to users on chat channels" (removed the message tool entirely)
- Memory reference points to `knowledge/` directory and the `kb` tool instead of flat files
- Explicit instruction: "When remembering something, use the `kb` tool to store it in the knowledge base."
- Notes that workspace is git-tracked, encourages using `git log --oneline` to see change history
- 4 bootstrap files (AGENTS.md, SOUL.md, USER.md, TOOLS.md) -- `IDENTITY.md` removed from list
- `build_messages()` does NOT append channel/chat_id (no multi-channel concept)
- Loads `TODO.md` content into system prompt (the "Pending TODOs" section) -- nanobot has no equivalent
- Loads KB root README.md as the "Knowledge Base" section of the system prompt

### Key Behavioral Differences

| Aspect | Nanobot | Picobot |
|--------|---------|---------|
| Core identity text | Nearly identical wording | Same, minus message tool reference |
| Memory instruction | "write to MEMORY.md" | "use the `kb` tool" |
| Bootstrap files | 5 (includes IDENTITY.md) | 4 |
| Channel awareness | System prompt includes channel + chat_id | No channel concept |
| Workspace git awareness | None | Tells model workspace is git-tracked |
| TODO injection | None | Loads TODO.md into every prompt |
| Knowledge context | MEMORY.md + daily notes | KB root README.md |
| Message tool guard | Explicit "don't use message for normal replies" | N/A (tool removed) |

### Observations

Picobot's removal of the message tool and channel context is a clear simplification for CLI-only use. The explicit `IMPORTANT` block in nanobot about not using the message tool for normal conversation suggests this was a real behavioral problem -- the model would call `message()` instead of just responding with text. Picobot avoids this entirely by removing the tool.

Picobot's TODO injection into the system prompt is interesting -- it gives the model persistent task awareness across turns. Nanobot has no equivalent (its HEARTBEAT.md is only read during periodic heartbeat ticks, not injected into every prompt).

---

## 2. Tool-Use Framing

### Nanobot

The system prompt says:
```
IMPORTANT: When responding to direct questions or conversations, reply directly with your text response.
Only use the 'message' tool when you need to send a message to a specific chat channel (like WhatsApp).
For normal conversation, just respond with text - do not call the message tool.

Always be helpful, accurate, and concise. When using tools, explain what you're doing.
```

The AGENTS.md bootstrap file adds:
```
- Always explain what you're doing before taking actions
- Ask for clarification when the request is ambiguous
- Use tools to help accomplish tasks
- Remember important information in your memory files
```

**Assessment**: Moderate tool-use encouragement. The system prompt asks the model to "explain what you're doing" (transparency) and to "use tools to help accomplish tasks," but does not aggressively push tool use. The primary tool-use guardrail is defensive: "don't use message for normal conversation."

### Picobot

The system prompt says:
```
Always be helpful, accurate, and concise. When using tools, explain what you're doing.
When remembering something, use the `kb` tool to store it in the knowledge base.
```

**Assessment**: Minimal tool-use framing. Picobot gives even less instruction about when to use tools vs. answering from knowledge. There is no equivalent of nanobot's defensive "don't use the message tool" instruction because the tool doesn't exist. The `kb` tool instruction is the only proactive tool-use guidance.

### Key Behavioral Differences

Neither project aggressively pushes tool use in the way that some agent frameworks do (e.g., "Always attempt to use tools before responding from memory"). Both take a passive approach: tools are available, use them when helpful, explain what you're doing.

Picobot's skills system provides more nuanced tool-use guidance through skill files (self-reflect, self-evaluate, self-improve, kb protocol) that teach specific tool-use patterns for specific situations. This is a "teach by example" approach rather than "instruct in system prompt."

### Worth Considering

Picobot might benefit from explicit system prompt guidance about when to prefer KB search over answering from parametric knowledge. Currently there is no instruction like "Before answering questions about the user or past interactions, search the knowledge base first." The `kb` skill file contains this guidance, but it's only loaded on demand, not always present in the prompt.

---

## 3. Model Configs

### Nanobot

From `nanobot/config/schema.py`:
```python
class AgentDefaults(BaseModel):
    model: str = "anthropic/claude-opus-4-5"
    max_tokens: int = 8192
    temperature: float = 0.7
    max_tool_iterations: int = 20
```

From `nanobot/providers/litellm_provider.py`:
```python
# chat() defaults:
max_tokens: int = 4096   # <-- note: different from config schema!
temperature: float = 0.7
tool_choice = "auto"     # when tools are provided
```

Provider registry supports 12+ providers with per-model overrides:
- OpenRouter, AiHubMix (gateways)
- Anthropic, OpenAI, DeepSeek, Gemini, Zhipu, DashScope, Moonshot, MiniMax (standard)
- vLLM (local)
- Groq (auxiliary)
- Per-model temperature override: Kimi K2.5 forces `temperature: 1.0`
- `litellm.drop_params = True` (drop unsupported params)
- Extra headers support (e.g., APP-Code for AiHubMix)

### Picobot

From `picobot/config/schema.py`:
```python
class AgentDefaults(BaseModel):
    model: str = "openai/gpt-4o"
    max_tokens: int = 8192
    temperature: float = 0.7
    max_tool_iterations: int = 20
```

From `picobot/providers/litellm_provider.py`:
```python
# chat() defaults:
max_tokens: int = 4096   # same mismatch with config schema
temperature: float = 0.7
tool_choice = "auto"
```

Provider config is minimal:
- Only two provider slots: `openai` and `local`
- No provider registry, no model resolution/prefixing logic
- No per-model overrides
- No extra headers support
- Same `litellm.drop_params = True`

### Key Behavioral Differences

| Parameter | Nanobot | Picobot |
|-----------|---------|---------|
| Default model | `anthropic/claude-opus-4-5` | `openai/gpt-4o` |
| Config max_tokens | 8192 | 8192 |
| Provider chat() max_tokens | 4096 | 4096 |
| Temperature | 0.7 | 0.7 |
| tool_choice | "auto" | "auto" |
| Provider count | 12+ | 2 |
| Model resolution | Full registry with prefixing/gateway logic | Direct pass-through |
| Streaming support | No (no chat_stream method) | Yes (chat_stream with fallback) |

**Notable**: Both have a mismatch between the config schema default (`max_tokens: 8192`) and the provider's actual `chat()` signature default (`max_tokens: 4096`). It appears the config value of 8192 is never actually passed through to the provider call in either project -- the `chat()` method always uses its own default of 4096 unless explicitly overridden by the caller. Neither loop.py passes max_tokens to `provider.chat()`.

### Worth Considering

The max_tokens mismatch is a real bug in both projects -- the config setting has no effect. The loop should pass `self.config.agents.defaults.max_tokens` (or similar) to `provider.chat()`.

Picobot's streaming support is a meaningful addition. Nanobot's provider base class has no `chat_stream` method at all. Picobot added it to the base class (with a `NotImplementedError` default) and the LiteLLM provider, plus the loop's `_stream_turn()` method to consume streams.

---

## 4. Loop Behavior

### Nanobot

From `nanobot/agent/loop.py`:

**Architecture**: Message-bus driven. The `run()` method polls an async queue (`bus.consume_inbound()`). Messages arrive from channels (Telegram, Discord, Slack, etc.) and are processed by `_process_message()`.

**Max iterations**: 20 (configurable, passed as constructor arg)

**Fallback on hitting limit**: If `final_content is None` after exhausting iterations:
```python
final_content = "I've completed processing but have no response to give."
```

This is a generic, somewhat confusing fallback. It doesn't tell the user that the tool limit was hit.

**Stuck state handling**: None. If the model keeps calling tools for 20 iterations, it just falls out of the loop with the generic message.

**Loop structure**:
1. Receive message from bus
2. Get/create session
3. Set tool contexts (message tool, spawn tool, cron tool get channel/chat_id)
4. Build messages with full context
5. ReAct loop: call LLM -> if tool calls, execute and continue; if text, done
6. Save to session
7. Return OutboundMessage to bus

**System message handling**: Separate `_process_system_message()` for subagent announcements. Parses "channel:chat_id" from the system message to route the response back correctly.

**process_direct()**: A simple convenience wrapper that creates an InboundMessage and calls `_process_message()`. Used for CLI.

### Picobot

From `picobot/agent/loop.py`:

**Architecture**: Direct call. `process_direct()` IS the primary interface. No message bus, no `run()` polling loop.

**Max iterations**: 20 (same default)

**Fallback on hitting limit**: Much better fallback chain:
```python
if not final_content:
    if last_tool_content:
        final_content = last_tool_content
    elif iteration >= self.max_iterations:
        final_content = "Reached the tool call limit. Work may be incomplete -- check results and ask me to continue if needed."
    else:
        final_content = "Done."
```

Three tiers:
1. Use the last text the LLM returned alongside tool calls (captured as `last_tool_content`)
2. If max iterations hit, explicitly tell the user
3. Generic "Done." as absolute fallback

**Stuck state handling**: Better than nanobot. The `last_tool_content` capture is smart -- many LLMs return text alongside tool calls (e.g., "Let me search for that...") and picobot preserves this as a fallback response. The explicit "Reached the tool call limit" message is much more useful than nanobot's generic fallback.

**Streaming**: `_stream_turn()` handles streaming with a graceful fallback to non-streaming `chat()` if the provider raises `NotImplementedError`. Emits `TextDelta`, `ReasoningDelta` events.

**Event system**: Full observability through `LoopEvent` types (`TextDelta`, `ReasoningDelta`, `ToolCallStart`, `ToolCallDone`). Both streaming text and tool calls emit events. The `ToolCallLogger` captures every tool call with arguments, results, and timing into JSONL files.

**Workspace git integration**: After every `process_direct()` call, picobot runs `WorkspaceGit.commit()` to auto-commit any workspace changes made during the session. This provides full change tracking with git history.

**Loop structure**:
1. Create ToolCallLogger, write session start
2. Get/create session
3. Build messages (no channel/chat_id)
4. ReAct loop with streaming support and event emission
5. Fallback chain for final content
6. Git commit workspace changes
7. Save to session, write session end

### Key Behavioral Differences

| Aspect | Nanobot | Picobot |
|--------|---------|---------|
| Entry point | `run()` polls bus; `process_direct()` wraps it | `process_direct()` is primary |
| Max iterations | 20 | 20 |
| Limit fallback | "I've completed processing but have no response to give." | 3-tier chain with explicit limit message |
| `last_tool_content` capture | No | Yes |
| Streaming | No | Yes (with graceful fallback) |
| Event system | No | Full observability (TextDelta, ReasoningDelta, ToolCallStart, ToolCallDone) |
| Tool call logging | No | JSONL per-session with timing |
| Workspace git | No | Auto-commit after every session |
| Message bus | Yes (async queue) | No (removed) |
| Channel routing | Yes (Telegram, Discord, etc.) | No |
| System message handling | Yes (subagent announce routing) | No |

### Worth Considering

The `last_tool_content` capture is a simple but high-value improvement. It handles a common edge case where the model runs out of iterations but had already communicated useful information alongside its tool calls.

The JSONL tool call logging is excellent for debugging and research. Having timing data per tool call makes it possible to identify performance bottlenecks.

---

## 5. Skills / Instructions

### Nanobot Builtin Skills

Located in `nanobot/nanobot/skills/`:

| Skill | Description |
|-------|-------------|
| **cron** | Schedule reminders and recurring tasks via the `cron` tool |
| **github** | GitHub operations |
| **skill-creator** | Meta-skill: create new skills |
| **summarize** | Summarize content |
| **tmux** | Terminal multiplexer operations (includes helper scripts) |
| **weather** | Weather information |

6 skills total. No self-improvement pipeline. The `cron` skill teaches the model to use the cron tool for scheduling.

### Picobot Builtin Skills

Located in `picobot/picobot/skills/`:

| Skill | Description |
|-------|-------------|
| **github** | GitHub operations |
| **kb** | Knowledge base curation and management protocol |
| **self-evaluate** | Score recent interactions on 5 dimensions and track performance |
| **self-improve** | Read evaluations and reflections, take concrete improvement actions |
| **self-reflect** | Analyze session history to extract patterns and lessons |
| **skill-creator** | Meta-skill: create new skills |
| **summarize** | Summarize content |
| **tmux** | Terminal multiplexer operations (same scripts) |
| **todo** | Track multi-step tasks via TODO.md |
| **weather** | Weather information |

10 skills total. The key additions over nanobot:

**Self-improvement pipeline** (3 skills):
- `self-reflect`: Reads session history, extracts correction/failure/success/preference/knowledge-gap signals, stores raw observations in `journal/`
- `self-evaluate`: Scores interactions on 5 dimensions (accuracy, efficiency, helpfulness, knowledge use, communication) 1-5, stores evaluations in `self/`, tracks trends
- `self-improve`: Promotes raw journal observations to stable knowledge in appropriate topics (self/, user/, domains/, projects/), creates improvement proposals for uncertain changes

**KB protocol skill**: Teaches the model how to effectively use the knowledge base -- topic selection guide, entry quality standards, search-before-store principle, curation tasks (dedup, tag audit, consolidation, staleness check).

**TODO skill**: Teaches a simple checkbox-based task tracking workflow via TODO.md in the workspace.

**Removed from nanobot**: The `cron` skill was dropped (picobot still has the cron tool, but no skill teaching its use).

### Key Behavioral Differences

The self-improvement pipeline is the most significant architectural difference. It creates a feedback loop:
```
Sessions -> self-reflect (journal/) -> self-evaluate (self/) -> self-improve (promote to stable topics)
```

This is a "learning loop" that nanobot has no equivalent for. Nanobot's memory is passive (write to MEMORY.md), while picobot's is active (observe, score, distill, promote).

The KB protocol skill is important because it teaches structured knowledge curation rather than just "write to a flat file." It covers topic selection, entry quality, tagging standards, and curation tasks.

### Worth Considering

The cron skill removal from picobot may be an oversight -- the cron tool still exists but lacks the teaching material that helps the model use it correctly. Nanobot's cron skill showed practical examples with `every_seconds` and `cron_expr` parameters.

---

## 6. Memory / Knowledge

### Nanobot Memory System

From `nanobot/agent/memory.py`:

- **Architecture**: Flat file-based. Two storage areas:
  - `memory/MEMORY.md` -- long-term memory (single file, overwritten)
  - `memory/YYYY-MM-DD.md` -- daily notes (one file per day, append-only)
- **Search**: None. The model must read files to find information.
- **Context injection**: `get_memory_context()` reads MEMORY.md + today's notes, injects both into the system prompt
- **Recent memories**: `get_recent_memories(days=7)` reads the last 7 days of daily notes
- **Duplicate detection**: None
- **Structure**: None -- plain markdown, no frontmatter, no topics, no tags
- **Tool interface**: No dedicated memory tool. The model uses `write_file` and `read_file` to interact with memory.

### Picobot Knowledge Base

From `picobot/agent/knowledge.py` and `picobot/agent/tools/knowledge.py`:

- **Architecture**: Structured topic tree with YAML frontmatter
  - 5 default topics: `self/`, `user/`, `projects/`, `domains/`, `journal/`
  - Each topic has a `README.md` with description and write template
  - Root `README.md` injected into every system prompt
- **Search**: Two-phase
  - Phase 1: Frontmatter search (title + tags, word overlap scoring)
  - Phase 2: Full-text fallback (case-insensitive substring search with snippet extraction)
  - Returns up to 10 results
- **Context injection**: Root README.md only (lightweight -- does not dump all knowledge into every prompt)
- **Duplicate detection**: Title overlap >60% or content overlap >70% blocks storage with a warning
- **Structure**: YAML frontmatter (title, topic, tags, created, updated, related), Handlebars templates per topic
- **Tool interface**: Dedicated `kb` tool with actions: search, read, store, topics

### Key Behavioral Differences

| Aspect | Nanobot | Picobot |
|--------|---------|---------|
| Storage model | Flat files | Topic tree with frontmatter |
| Search | None (manual file reading) | Two-phase (frontmatter + fulltext) |
| Duplicate detection | None | Title 60% / content 70% overlap |
| Context injection | Full MEMORY.md + today's notes | Root README.md only |
| Topics/categories | None | 5 default topics |
| Tags | None | Per-entry tags |
| Templates | None | Handlebars write templates per topic |
| Dedicated tool | None (uses file tools) | `kb` tool with 4 actions |
| Entry format | Free-form markdown | Structured frontmatter + body |
| Semantic layer | journal = capture; self = distilled | journal/ vs self/ distinction |

### Observations

Nanobot's memory is almost trivially simple -- a single markdown file for long-term memory, daily files for notes. The model interacts with memory through file tools, which means there's no structured API and no guardrails against issues like duplicate entries, missing context, or unbounded growth of the MEMORY.md file.

Picobot's KB is significantly more sophisticated. The topic distinction (journal as capture layer, self as distilled layer) combined with the self-improvement pipeline creates a genuine knowledge curation system. Duplicate detection prevents the common failure mode of the model storing the same observation repeatedly.

The context injection strategy is notably different: nanobot dumps full memory content into every prompt (potentially expensive as memory grows), while picobot injects only the root README.md (a lightweight summary) and relies on the `kb search` tool for on-demand retrieval. This is more token-efficient but requires the model to actually use the search tool.

---

## Summary: Architectural Decisions

### What nanobot has that picobot doesn't

1. **Multi-channel architecture**: Message bus, channel routing, 9+ chat platform integrations (Telegram, Discord, Slack, WhatsApp, Feishu, DingTalk, Email, QQ, Mochat)
2. **Message tool**: Direct messaging to users on chat channels
3. **Heartbeat service**: Periodic 30-minute wake-up to check HEARTBEAT.md for tasks
4. **Extensive provider registry**: 12+ providers with auto-detection, model resolution, gateway support, per-model overrides
5. **System message routing**: Subagent results are routed back to the original channel/chat
6. **Channel session context**: System prompt includes current channel + chat_id
7. **IDENTITY.md bootstrap file**: Extra identity customization file

### What picobot has that nanobot doesn't

1. **Structured knowledge base**: Topic tree, frontmatter, two-phase search, duplicate detection, templates
2. **Self-improvement pipeline**: reflect -> evaluate -> improve, with 5-dimension scoring
3. **Streaming support**: Full streaming with event system and graceful fallback
4. **Event/observability system**: TextDelta, ReasoningDelta, ToolCallStart, ToolCallDone events
5. **Tool call logging**: JSONL per-session with timing data
6. **Workspace git tracking**: Auto-commit after every session
7. **PathGuard**: Centralized allow/block path lists (vs nanobot's per-tool `allowed_dir`)
8. **Better loop fallback**: 3-tier fallback with `last_tool_content` capture
9. **TODO injection**: Persistent task awareness in every prompt
10. **KB tool**: Dedicated tool for knowledge operations (vs nanobot using file tools)
11. **Firecrawl integration**: Additional web scraping/search tools
12. **KB protocol skill**: Teaching material for knowledge curation
13. **TODO skill**: Task tracking workflow

### Patterns picobot should consider adopting

1. **Heartbeat/periodic wake-up**: Picobot has the self-improvement skills but no automatic trigger. A heartbeat-like mechanism could periodically run the reflect->evaluate->improve pipeline without user intervention. The TODO.md injection partially fills this role but is passive (waits for user interaction).

2. **Cron skill documentation**: Nanobot's cron skill with practical examples is helpful. Picobot still has the cron tool but dropped the teaching skill.

### Patterns picobot should explicitly reject

1. **Message bus/channel architecture**: Picobot is intentionally CLI-only. The bus/channel/message-tool complexity is dead weight for the research focus.

2. **Memory dump in system prompt**: Nanobot's approach of injecting full MEMORY.md content into every prompt does not scale. Picobot's lightweight README.md + on-demand search is the better architecture.

3. **Generic loop fallback**: Nanobot's "I've completed processing but have no response to give" is unhelpful. Picobot's 3-tier fallback is strictly better.

### Bugs/issues found in both

1. **max_tokens mismatch**: Both projects define `max_tokens: 8192` in config but the provider's `chat()` defaults to 4096, and neither loop passes the config value through. The config setting is effectively dead code.

2. **Subagent result routing**: Nanobot's subagent results go through the message bus back to the main loop; picobot's subagent results are only logged (no mechanism to surface them to the user). Picobot's subagent spawn returns "Results will be logged when complete" but there's no way for the user to see those results without checking logs.
