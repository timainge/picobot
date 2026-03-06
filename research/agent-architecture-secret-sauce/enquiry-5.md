# Line of Enquiry 5: Claude Code system prompt and loop mechanics

## JSON Findings

```json
{
  "sub_question": "Claude Code: What system prompt patterns, tool design, and loop mechanics does it use for autonomous task completion?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "finding": "Claude Code uses a single-threaded master loop (TAOR: Think-Act-Observe-Repeat) that continues as long as the model's response includes tool calls. When the model produces plain text without tool invocations, the loop naturally terminates. The runtime is deliberately 'dumb' (~50 lines of loop logic); the model is the decision-maker ('the CEO'). This prioritizes debuggability over complex orchestration.",
      "sources": ["PromptLayer blog", "ZenML architecture analysis", "Substack reverse-engineering", "Anthropic official docs"],
      "confidence": "high"
    },
    {
      "finding": "The tool design philosophy centers on 'capability primitives' (Read, Write, Execute, Connect) rather than specialized integrations. Bash serves as the universal adapter, letting the model use any tool a developer would (git, npm, docker). The system includes ~18 built-in tools organized by category: file operations (Read, Edit, Write, Glob, Grep), execution (Bash), web (WebSearch, WebFetch), planning (TodoWrite), and orchestration (Task for sub-agents). A small set of capability primitives is considered to outperform 100 specialized tools.",
      "sources": ["Anthropic official docs", "Substack reverse-engineering", "Piebald-AI system prompts repo"],
      "confidence": "high"
    },
    {
      "finding": "The system prompt is modular, not monolithic: 110+ conditionally-assembled strings totaling ~24K tokens. It uses XML tags (<system-reminder>, <good-example>/<bad-example>) for structure, CAPITALIZED 'IMPORTANT' markers for emphasis, and includes detailed tool descriptions, sub-agent prompts, safety guidelines, and behavioral directives. Core directives mandate concise responses (<4 lines unless detail requested), proactive TodoWrite usage for complex tasks, and defensive security posture.",
      "sources": ["Piebald-AI system prompts repo", "Hacker News discussion", "Weaxsey analysis", "Medium coding-nexus leak analysis"],
      "confidence": "high"
    },
    {
      "finding": "Context window management uses auto-compaction triggering at ~98% of effective capacity (refined from earlier 65% threshold). The compaction process sends conversation history to the Messages API for intelligent summarization, stripping images and PDFs first. Large tool outputs are saved to disk with file references rather than kept in context. MCP tool descriptions are auto-deferred when exceeding 10% of context. Skill descriptions are capped at 2% of context and scale dynamically.",
      "sources": ["DeepWiki context window analysis", "Anthropic official docs", "Substack reverse-engineering"],
      "confidence": "high"
    },
    {
      "finding": "Sub-agents provide context isolation through separate TAOR loops with independent 200K context windows. Three built-in variants exist: Explore (Haiku model, read-only for lightweight file discovery), Plan (read-only research), and General-purpose (Sonnet, full tool access). Sub-agents cannot spawn their own sub-agents (depth limitation). They can run in foreground (blocking, with permission prompts) or background (concurrent, permissions pre-approved). Results return as summaries to prevent 'context collapse' in the parent.",
      "sources": ["Anthropic official docs", "Substack reverse-engineering", "RichSnapp context management article", "Weaxsey analysis"],
      "confidence": "high"
    },
    {
      "finding": "CLAUDE.md implements a 6-layer hierarchical memory system loaded at session start: organization policies, project rules (project-root/CLAUDE.md), directory-specific context, user preferences (~/.claude/CLAUDE.md), local settings (CLAUDE.local.md, gitignored), and auto-learned patterns (Auto Memory in ~/.claude/projects/<project>/memory/). These layers merge with more specific levels overriding on conflicts. Persistent instructions belong here rather than in conversation history, which may be lost during compaction.",
      "sources": ["Anthropic official docs", "SFEIR Institute deep dive", "alexop.dev full stack analysis", "ccforpms.com"],
      "confidence": "high"
    },
    {
      "finding": "The permission model implements a trust spectrum: plan (read-only), default (asks before modifications), acceptEdits (auto-approves file edits), dontAsk (auto-approves allowlisted actions), and bypassPermissions (managed orgs only). Tool-level rules use glob patterns for granular allow/deny. Bash commands are classified by risk level with injection attempt blocking. File edits are shown as diffs for review. This 'ask before act' default balances safety with operational flexibility.",
      "sources": ["Anthropic official docs", "Substack reverse-engineering", "skywork.ai permission model analysis"],
      "confidence": "high"
    },
    {
      "finding": "TodoWrite is the structured planning mechanism that keeps Claude on track during long tasks. It creates a JSON checklist rendered in the terminal UI and critically re-injected into the context window every 5-10 turns as system reminders. Items track three states (pending, in_progress, completed). The system prompt explicitly and repeatedly instructs Claude to use TodoWrite 'VERY frequently' for multi-step work, creating visibility and preventing model drift.",
      "sources": ["GitHub issue #6968", "claudefa.st guide", "Weaxsey analysis", "Anthropic platform docs"],
      "confidence": "high"
    },
    {
      "finding": "The hooks system provides 8 deterministic lifecycle intervention points that execute outside the LLM loop with zero AI involvement: SessionStart, UserPromptSubmit, PreToolUse, PermissionRequest, PostToolUse, PostToolUseFailure, PreCompact, and SessionEnd. Hooks run shell commands or HTTP POST requests, enabling linting, auditing, context injection, and gating without model overhead. This separates deterministic automation from probabilistic LLM behavior.",
      "sources": ["Anthropic official hooks docs", "alexop.dev full stack analysis", "Substack reverse-engineering"],
      "confidence": "high"
    },
    {
      "finding": "Real-time steering is enabled by an asynchronous dual-buffer queue (internally 'h2A') that allows users to inject new instructions mid-task without full restarts. Combined with session checkpointing (file snapshots before every edit), Esc-to-rewind, session resume/fork capabilities, and the conversational correction model, this creates a human-in-the-loop system where the user can interrupt and redirect at any point while the agent maintains autonomous forward progress.",
      "sources": ["PromptLayer blog", "ZenML analysis", "Anthropic official docs"],
      "confidence": "high"
    }
  ],
  "gaps": [
    "Exact system prompt text for the core identity/personality section (available in Piebald-AI repo but not deeply analyzed here)",
    "Quantitative benchmarks comparing Claude Code's loop effectiveness vs. multi-agent alternatives",
    "Internal Anthropic metrics on compaction quality and information loss rates",
    "Details on how the model itself was trained/tuned specifically for agentic tool use vs. relying purely on prompt engineering"
  ]
}
```

## Findings (prose)

Claude Code's architecture is a deliberate rejection of the prevailing trend toward complex multi-agent orchestration frameworks. At its core lies a single-threaded master loop implementing the TAOR pattern (Think-Act-Observe-Repeat): the model reasons about the current state, invokes a tool, observes the result, and repeats until it produces a plain text response without tool calls, at which point the loop naturally terminates. The entire loop logic is reportedly around 50 lines of code. Anthropic's explicit design thesis is that "the runtime is dumb; the model is the CEO" -- the scaffolding intentionally defers all strategic decisions to the LLM rather than encoding workflow logic in code ([PromptLayer blog](https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/), [Substack reverse-engineering](https://vrungta.substack.com/p/claude-code-architecture-reverse)).

The tool design follows a "capability primitives" philosophy rather than building specialized integrations. Approximately 18 built-in tools are organized into five categories: file operations (Read, Edit, Write, Glob, Grep), execution (Bash), search (WebSearch, WebFetch), planning (TodoWrite), and orchestration (Task for sub-agents). Bash acts as the "universal adapter" -- rather than building dedicated tools for git, npm, or docker, the model uses Bash to access any CLI tool a developer would. The Edit tool requires a prior Read of the target file, enforcing an observe-before-act pattern that reduces errors. GrepTool uses regex rather than embeddings because the model already has sufficient code understanding to craft sophisticated search patterns. This approach embodies the principle that "a small set of capability primitives outperforms 100 specialized tools" ([Anthropic official docs](https://code.claude.com/docs/en/how-claude-code-works), [Piebald-AI system prompts repo](https://github.com/Piebald-AI/claude-code-system-prompts)).

The system prompt is not a single monolithic string but a modular assembly of 110+ conditionally-composed strings totaling approximately 24,000 tokens. It uses XML tags (`<system-reminder>`, `<good-example>`/`<bad-example>`) for structural clarity, CAPITALIZED "IMPORTANT" markers for behavioral emphasis, and includes detailed tool descriptions with JSON schema parameters. Core behavioral directives mandate concise responses (fewer than 4 lines unless detail is requested), proactive use of TodoWrite for any non-trivial multi-step task, and a defensive security posture that refuses malicious code assistance. The prompt structure is engineered for prompt caching -- the date was moved out of the system prompt specifically to improve cache hit rates ([Piebald-AI system prompts repo](https://github.com/Piebald-AI/claude-code-system-prompts), [Weaxsey analysis](https://weaxsey.org/en/articles/2025-10-12/), [Hacker News discussion](https://news.ycombinator.com/item?id=43909409)).

Context window management is sophisticated and multi-layered. Auto-compaction triggers at approximately 98% of effective context capacity (total window minus reserved output tokens), a threshold refined from earlier overly-aggressive implementations. Before compaction, the system strips images, PDFs, and empty text blocks, then sends conversation history for API-based summarization. Large tool outputs are saved to disk with file references rather than held in context. MCP tool descriptions are automatically deferred when they exceed 10% of the context window, and skill descriptions are capped at 2%. The TodoWrite checklist is periodically re-injected every 5-10 turns as a system reminder, combating model drift in long sessions. Users can manually trigger compaction with `/compact` and optionally specify a focus area to guide what is preserved ([DeepWiki analysis](https://deepwiki.com/anthropics/claude-code/3.3-context-window-and-compaction), [Anthropic official docs](https://code.claude.com/docs/en/how-claude-code-works)).

Sub-agents provide context isolation through the Task tool, which spawns separate TAOR loops with independent 200K-token context windows. Three built-in variants serve different purposes: Explore (uses Haiku model, read-only, for lightweight file discovery), Plan (read-only research and analysis), and General-purpose (Sonnet model, full tool access for multi-step implementation). A critical design constraint is that sub-agents cannot spawn their own sub-agents, preventing recursive proliferation. Sub-agents return only summaries to the parent context, preventing "context collapse" where verbose tool outputs overwhelm the main conversation. Custom sub-agents can be defined via YAML frontmatter in Markdown files, specifying allowed tools, model selection, and specialized system prompts ([Anthropic sub-agents docs](https://code.claude.com/docs/en/sub-agents), [RichSnapp context management](https://www.richsnapp.com/article/2025/10-05-context-management-with-subagents-in-claude-code), [alexop.dev full stack](https://alexop.dev/posts/understanding-claude-code-full-stack/)).

The CLAUDE.md memory system implements a 6-layer hierarchy that loads at session start: organization policies, project rules (project-root/CLAUDE.md), directory-specific context, user preferences (~/.claude/CLAUDE.md), local settings (CLAUDE.local.md, gitignored), and auto-learned patterns stored in ~/.claude/projects/. These layers merge with more specific levels overriding on conflicts. This design solves the "amnesia" problem -- persistent instructions survive compaction because they are reloaded from files rather than depending on conversation history. The hooks system adds 8 deterministic lifecycle intervention points (SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PreCompact, etc.) that execute shell commands or HTTP requests outside the LLM loop with zero AI involvement, enabling linting, auditing, and gating without model overhead ([Anthropic memory docs](https://code.claude.com/docs/en/how-claude-code-works), [Anthropic hooks docs](https://code.claude.com/docs/en/hooks), [SFEIR Institute deep dive](https://institute.sfeir.com/en/claude-code/claude-code-memory-system-claude-md/deep-dive/)).

What makes Claude Code effective compared to competitors is the disciplined simplicity of its architecture combined with strong model capabilities. The permission model (5-level trust spectrum from read-only to full bypass), real-time steering via the h2A dual-buffer queue (allowing mid-task instruction injection), session checkpointing with Esc-to-rewind, and the TodoWrite planning tool create a system where the human can intervene at any granularity while the agent maintains autonomous forward progress. The architecture explicitly addresses eight universal agent failure modes: runaway loops (turn limits + natural stop), context collapse (compaction + sub-agents), permission issues (trust spectrum), amnesia (6-layer memory), monolithic context (isolated sub-agents), hard-coded behavior (declarative extensions), opacity (deterministic hooks), and single-threading limitations (parallel agent teams). The system's practical effectiveness is demonstrated by adoption intense enough to require Anthropic to implement weekly usage limits ([Substack reverse-engineering](https://vrungta.substack.com/p/claude-code-architecture-reverse), [ZenML analysis](https://www.zenml.io/llmops-database/claude-code-agent-architecture-single-threaded-master-loop-for-autonomous-coding), [Anthropic official docs](https://code.claude.com/docs/en/how-claude-code-works)).

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://code.claude.com/docs/en/how-claude-code-works | How Claude Code works - Official Docs | T1 (Primary) | Yes |
| 2 | https://github.com/Piebald-AI/claude-code-system-prompts | Claude Code System Prompts Archive | T1 (Primary) | Yes |
| 3 | https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/ | Claude Code: Behind-the-scenes of the master agent loop | T2 (Analysis) | Yes |
| 4 | https://www.zenml.io/llmops-database/claude-code-agent-architecture-single-threaded-master-loop-for-autonomous-coding | ZenML: Claude Code Agent Architecture | T2 (Analysis) | Yes |
| 5 | https://vrungta.substack.com/p/claude-code-architecture-reverse | Claude Code Architecture (Reverse Engineered) | T2 (Analysis) | Yes |
| 6 | https://deepwiki.com/anthropics/claude-code/3.3-context-window-and-compaction | DeepWiki: Context Window & Compaction | T2 (Analysis) | Yes |
| 7 | https://weaxsey.org/en/articles/2025-10-12/ | Brief Analysis of Claude Code's Execution and Prompts | T2 (Analysis) | Yes |
| 8 | https://alexop.dev/posts/understanding-claude-code-full-stack/ | Understanding Claude Code's Full Stack | T2 (Analysis) | Yes |
| 9 | https://medium.com/coding-nexus/claude-codes-entire-system-prompt-just-leaked-10d16bb30b87 | Claude Code's entire system prompt just leaked | T3 (Commentary) | Partially |
| 10 | https://news.ycombinator.com/item?id=43909409 | Claude's system prompt is over 24k tokens | T3 (Commentary) | Partially |
| 11 | https://www.richsnapp.com/article/2025/10-05-context-management-with-subagents-in-claude-code | Context Management with Subagents | T2 (Analysis) | Yes |
| 12 | https://code.claude.com/docs/en/hooks | Hooks reference - Official Docs | T1 (Primary) | Yes |
| 13 | https://institute.sfeir.com/en/claude-code/claude-code-memory-system-claude-md/deep-dive/ | CLAUDE.md Memory System Deep Dive | T2 (Analysis) | Yes |
| 14 | https://medium.com/@georgesung/tracing-claude-codes-llm-traffic-agentic-loop-sub-agents-tool-use-prompts-7796941806f5 | Tracing Claude Code's LLM Traffic | T2 (Analysis) | Blocked (403) |
| 15 | https://github.com/anthropics/claude-code | Claude Code GitHub repo | T1 (Primary) | Reference only |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://code.claude.com/docs/en/how-claude-code-works | How Claude Code works - Official Docs | Authoritative description of agentic loop, tool categories, context management, permissions, and sub-agents |
| 2 | https://github.com/Piebald-AI/claude-code-system-prompts | Claude Code System Prompts Archive | Full inventory of 110+ system prompt strings, 18 tool descriptions, sub-agent prompts |
| 3 | https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/ | PromptLayer: Master Agent Loop | Detailed breakdown of loop mechanics, tool philosophy, permission model, compressor, real-time steering |
| 4 | https://www.zenml.io/llmops-database/claude-code-agent-architecture-single-threaded-master-loop-for-autonomous-coding | ZenML Architecture Analysis | Single-threaded design thesis, tool ecosystem taxonomy, usage limit evidence |
| 5 | https://vrungta.substack.com/p/claude-code-architecture-reverse | Reverse-Engineered Architecture | Capability primitives philosophy, 6-layer memory, trust spectrum, 8 failure modes, hooks lifecycle |
| 6 | https://deepwiki.com/anthropics/claude-code/3.3-context-window-and-compaction | DeepWiki Context Analysis | Compaction threshold (98%), preprocessing steps, prompt caching, large file handling |
| 7 | https://weaxsey.org/en/articles/2025-10-12/ | Execution & Prompts Analysis | Tiered agent system, system prompt directives, tool categorization, context optimization |
| 8 | https://alexop.dev/posts/understanding-claude-code-full-stack/ | Full Stack Analysis | MCP/Skills/Subagents/Hooks integration, decision framework, plugin architecture |
| 9 | https://news.ycombinator.com/item?id=43909409 | HN: 24K token system prompt | Community analysis of system prompt scale |
| 10 | https://www.richsnapp.com/article/2025/10-05-context-management-with-subagents-in-claude-code | Subagent Context Management | Context isolation patterns, summary-only return to parent |
| 11 | https://code.claude.com/docs/en/hooks | Official Hooks Docs | Lifecycle hook types, command vs HTTP modes |
| 12 | https://institute.sfeir.com/en/claude-code/claude-code-memory-system-claude-md/deep-dive/ | CLAUDE.md Deep Dive | Memory hierarchy, auto-memory, cross-session persistence |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Claude Code's architecture is well-documented both officially and through extensive community reverse-engineering. Key claims about the loop structure, tool design, context management, sub-agents, memory system, hooks, and permission model are corroborated by 3+ independent sources including Anthropic's own documentation, the extracted system prompts repository, and multiple independent technical analyses. The system prompt text itself is publicly available in the Piebald-AI repository.

### Further Research Needed
- Quantitative comparison of Claude Code's single-loop approach vs. multi-agent frameworks on standardized benchmarks (SWE-bench, etc.)
- Analysis of how model fine-tuning (vs. pure prompt engineering) contributes to agentic tool-use effectiveness
- Detailed study of compaction information loss rates and their impact on task completion for very long sessions (100+ tool calls)
- Investigation of the internal "h2A" queue implementation details and how real-time steering interacts with the model's reasoning process
