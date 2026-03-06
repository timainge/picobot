# Line of Enquiry 7: Multi-file consistency and long-running task completion techniques

## JSON Findings

```json
{
  "sub_question": "Multi-file consistency and long-running task completion: What specific techniques keep agents on task across complex changes?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "finding": "TODO/checklist rewriting as attention manipulation",
      "detail": "Manus pioneered constantly rewriting a todo.md file during task execution, pushing the global plan into the model's recent attention span to counteract 'lost-in-the-middle' degradation. Claude Code adopted similar patterns where markdown todo lists persist through compaction, preserving architectural decisions across context resets. However, Manus found ~1/3 of all actions were spent updating the todo list, leading them to shift to a dedicated planner agent that delegates to executor sub-agents.",
      "sources": ["manus.im/blog/Context-Engineering-for-AI-Agents", "sankalp.bearblog.dev/my-experience-with-claude-code-20", "blog.langchain.com/context-engineering"]
    },
    {
      "finding": "File system as unlimited external memory",
      "detail": "Agents treat the file system as the ultimate context store — unlimited size, persistent, and agent-operable. Context offloading stores large tool responses externally and returns only summaries plus reference IDs. Manus compresses by dropping content from context while preserving file paths and URLs for on-demand retrieval, making compression restorable rather than lossy. LangGraph uses reducer patterns to merge file state dictionaries safely across concurrent operations.",
      "sources": ["manus.im/blog/Context-Engineering-for-AI-Agents", "flowhunt.io/blog/advanced-ai-agents-with-file-access", "blog.langchain.com/context-engineering"]
    },
    {
      "finding": "Context compression and compaction strategies",
      "detail": "Claude Code auto-compacts at 95% context capacity using recursive/hierarchical summarization. Codex uses compaction to replace conversation history with smaller representative summaries, enabling multi-hour reasoning. Best practice is to compact proactively at ~60% capacity on complex tasks rather than waiting for limits. Persistent files (todo lists, plans, CLAUDE.md) survive compaction, providing continuity anchors across context resets.",
      "sources": ["rlancemartin.github.io/2025/06/23/context_engineering", "sankalp.bearblog.dev/my-experience-with-claude-code-20", "developers.openai.com/codex/app/features"]
    },
    {
      "finding": "Edit format choice critically affects multi-file consistency",
      "detail": "Aider benchmarks show edit format alone swings GPT-4 Turbo from 26% to 59% success rate. Successful formats converge on avoiding line numbers and clearly delimiting original/replacement code. Key approaches: Codex uses structured patch format with context lines instead of line numbers; aider supports search/replace blocks; Cursor uses a two-stage 'sketching and applying' approach with a dedicated apply model. Unified diffs reduced GPT laziness by 3x by encouraging rigorous, machine-readable output. Most systems process multi-file edits sequentially, managing dependencies through ordered application.",
      "sources": ["fabianhertwig.com/blog/coding-assistants-file-edits", "aider.chat/docs/unified-diffs.html", "morphllm.com/edit-formats"]
    },
    {
      "finding": "Sub-agent isolation prevents context contamination",
      "detail": "Effective multi-file systems use isolated context windows per sub-agent. Claude Code's explore agent starts with fresh context; general-purpose agents inherit conversation history. Cursor runs up to 8 parallel agents using git worktrees to prevent file conflicts. The key insight is that sub-agent summaries are lossy — the main agent should re-read files directly so attention mechanisms can extract pairwise relationships between all ingested content.",
      "sources": ["sankalp.bearblog.dev/my-experience-with-claude-code-20", "javacodegeeks.com (Cursor parallel agents)", "blog.langchain.com/context-engineering"]
    },
    {
      "finding": "Testing as the primary consistency verification mechanism",
      "detail": "Aider's benchmark loop runs unit tests after each edit and feeds failures back for correction. This test-fix cycle is the most reliable way to catch cross-file inconsistencies. Codex traces include verification steps before proceeding. The pattern is universal: agents that run tests after edits significantly outperform those that don't, because tests surface dependency violations that are invisible from examining individual files.",
      "sources": ["aider.chat/docs/benchmarks.html", "developers.openai.com/codex/app/features", "render.com/blog/ai-coding-agents-benchmark"]
    },
    {
      "finding": "Agent failure modes in long tasks: loops, drift, and pattern collapse",
      "detail": "Research identifies failed self-refinement (repeating failed strategies in infinite loops), context window exhaustion (disconnected responses), and few-shot pattern collapse (agents mimicking repetitive patterns causing drift and hallucination). Manus counters pattern collapse with structured variation — different serialization templates, alternate phrasing, minor formatting noise. Keeping failed actions with stack traces in context helps models update beliefs and avoid repeating mistakes.",
      "sources": ["arxiv.org/html/2508.13143v1", "manus.im/blog/Context-Engineering-for-AI-Agents", "arxiv.org/pdf/2503.13657"]
    },
    {
      "finding": "KV-cache optimization enables affordable long tasks",
      "detail": "Stable prompt prefixes are critical — even single-token differences (like timestamps) invalidate downstream cache. Append-only context design avoids modifying previous messages. Deterministic JSON serialization ensures cache hits. Tool definitions should remain stable rather than being dynamically added/removed. Cached tokens cost 10x less (0.30 vs 3.00 USD/MTok for Claude Sonnet), making the difference between viable and unaffordable long-running tasks.",
      "sources": ["manus.im/blog/Context-Engineering-for-AI-Agents"]
    }
  ],
  "gaps": [
    "Limited public documentation on Factory Code Droid's internal consistency mechanisms beyond marketing descriptions",
    "No rigorous academic benchmarks specifically measuring multi-file consistency (most benchmarks test single-file edits or task completion)",
    "Dependency graph construction between files — how agents build and maintain understanding of cross-file relationships — remains poorly documented",
    "Quantitative data on how different compression strategies affect downstream task accuracy in coding contexts is sparse"
  ]
}
```

## Findings (prose)

The most distinctive technique for maintaining agent focus during long tasks is **todo-list rewriting as attention manipulation**. Pioneered by Manus and adopted by Claude Code, this approach has the agent continuously rewrite a todo.md or checklist file, pushing the global plan into the tail of the context where transformer attention is strongest ([Manus blog](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus), [Sankalp's Claude Code analysis](https://sankalp.bearblog.dev/my-experience-with-claude-code-20-and-how-to-get-better-at-using-coding-agents/)). This counteracts the "lost-in-the-middle" problem where models lose track of objectives buried in lengthy conversation histories. However, Manus discovered that roughly one-third of all agent actions were consumed by todo-list maintenance, leading them to evolve toward a dedicated planner agent that delegates to executor sub-agents — a lesson relevant to any system considering this pattern.

**File-system-as-memory** has emerged as the dominant strategy for context management in long-running tasks. Rather than attempting aggressive lossy compression, systems like Manus treat the file system as unlimited persistent storage that the agent can read and write at will ([Manus blog](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)). Context offloading — storing large tool responses externally and returning only summaries with reference IDs — prevents context window exhaustion while preserving the ability to retrieve full details on demand ([FlowHunt](https://www.flowhunt.io/blog/advanced-ai-agents-with-file-access-mastering-context-offloading-and-state-management/)). LangGraph implements this through reducer patterns that safely merge file dictionaries across concurrent operations ([LangChain blog](https://blog.langchain.com/context-engineering-for-agents/)). The key design principle is that compression should be restorable: drop content from context but preserve access paths (URLs, file paths) so nothing is permanently lost.

**Context compaction** is the safety net for multi-hour tasks. Claude Code auto-compacts at 95% context capacity using hierarchical summarization, while Codex replaces conversation history with representative summaries to enable extended reasoning sessions ([Lance Martin](https://rlancemartin.github.io/2025/06/23/context_engineering/), [Sankalp](https://sankalp.bearblog.dev/my-experience-with-claude-code-20-and-how-to-get-better-at-using-coding-agents/)). Practitioners report that proactive compaction at ~60% capacity on complex tasks produces better results than waiting for automatic triggers. Crucially, persistent files — todo lists, plans, CLAUDE.md instruction files — survive compaction, serving as continuity anchors that preserve architectural decisions and task state across context resets.

**Edit format choice** has an outsized impact on multi-file consistency. Aider's benchmarks demonstrate that format alone can swing success rates from 26% to 59% for the same model ([Aider benchmarks](https://aider.chat/docs/benchmarks.html), [Fabian Hertwig](https://fabianhertwig.com/blog/coding-assistants-file-edits/)). The industry has converged on several principles: avoid line numbers (use surrounding code context instead), clearly delimit original and replacement code, and provide detailed error feedback when edits fail to apply. Notably, unified diffs reduced GPT's "laziness" (leaving informal comments instead of writing code) by 3x, because the machine-readable format encouraged rigorous output ([Aider unified diffs](https://aider.chat/docs/unified-diffs.html)). Most systems process multi-file edits sequentially rather than attempting sophisticated cross-file orchestration, relying on ordered application and test verification to catch dependency issues.

**Sub-agent isolation** prevents context contamination in complex tasks. Claude Code's explore agent starts with a fresh context window, while its general-purpose agents inherit conversation history ([Sankalp](https://sankalp.bearblog.dev/my-experience-with-claude-code-20-and-how-to-get-better-at-using-coding-agents/)). Cursor takes this further by running up to eight parallel agents in separate git worktrees, preventing file-level conflicts entirely. A critical insight from practitioners: sub-agent summaries are inherently lossy, so the main agent should re-read files directly rather than relying on returned summaries, allowing attention mechanisms to discover pairwise relationships across all ingested content.

**Testing serves as the primary cross-file consistency verification mechanism.** Aider's benchmark loop runs unit tests after each edit and feeds failures back for correction — this test-fix cycle is the most reliable way to surface dependency violations invisible from examining individual files ([Aider benchmarks](https://aider.chat/docs/benchmarks.html)). Codex incorporates verification steps in its execution traces before proceeding to the next phase. The pattern is universal: agents that test after editing significantly outperform those that rely solely on the model's understanding of cross-file dependencies.

Research on **agent failure modes** reveals three primary patterns in long tasks: failed self-refinement (repeating the same broken strategy in loops), context window exhaustion (producing disconnected responses), and few-shot pattern collapse where agents start mimicking repetitive patterns in their own history ([arXiv 2508.13143](https://arxiv.org/html/2508.13143v1), [arXiv 2503.13657](https://arxiv.org/pdf/2503.13657)). Manus counters pattern collapse with "structured variation" — injecting different serialization templates, alternate phrasing, and minor formatting noise to break brittle repetition patterns ([Manus blog](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)). They also retain failed actions and stack traces in context, allowing models to implicitly update beliefs and shift away from repeating mistakes — a practice they consider "one of the clearest indicators of true agentic behavior."

Finally, **KV-cache optimization** makes the economic difference between viable and unaffordable long-running tasks. Stable prompt prefixes are essential — even a single-token difference like a changing timestamp invalidates all downstream cache. Append-only context design, deterministic JSON serialization, and stable tool definitions (using logit masking rather than dynamic addition/removal) maximize cache hit rates. With cached tokens costing 10x less than uncached equivalents, these optimizations directly determine whether multi-hour agent sessions are commercially feasible ([Manus blog](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)).

## Sources

### All Sources Accessed
| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus | Context Engineering for AI Agents: Lessons from Building Manus | Tier 1 (primary source) | Highly useful |
| 2 | https://sankalp.bearblog.dev/my-experience-with-claude-code-20-and-how-to-get-better-at-using-coding-agents/ | A Guide to Claude Code 2.0 and getting better at using coding agents | Tier 2 (practitioner analysis) | Highly useful |
| 3 | https://blog.langchain.com/context-engineering-for-agents/ | Context Engineering (LangChain) | Tier 1 (framework authors) | Very useful |
| 4 | https://rlancemartin.github.io/2025/06/23/context_engineering/ | Context Engineering for Agents (Lance Martin) | Tier 2 (practitioner synthesis) | Very useful |
| 5 | https://fabianhertwig.com/blog/coding-assistants-file-edits/ | Code Surgery: How AI Assistants Make Precise Edits to Your Files | Tier 2 (technical analysis) | Very useful |
| 6 | https://arxiv.org/html/2508.13143v1 | Exploring Autonomous Agents: A Closer Look at Why They Fail | Tier 1 (academic) | Useful |
| 7 | https://arxiv.org/pdf/2503.13657 | Why Do Multi-Agent LLM Systems Fail? | Tier 1 (academic) | Useful |
| 8 | https://www.flowhunt.io/blog/advanced-ai-agents-with-file-access-mastering-context-offloading-and-state-management/ | Advanced AI Agents with File Access: Mastering Context Offloading | Tier 2 (technical guide) | Useful |
| 9 | https://aider.chat/docs/unified-diffs.html | Unified diffs make GPT-4 Turbo 3X less lazy | Tier 1 (tool authors with benchmarks) | Very useful |
| 10 | https://aider.chat/docs/benchmarks.html | GPT code editing benchmarks (Aider) | Tier 1 (benchmarks) | Useful |
| 11 | https://developers.openai.com/codex/app/features/ | Codex app features | Tier 1 (vendor docs) | Moderately useful |
| 12 | https://devin.ai/agents101 | Coding Agents 101 (Devin) | Tier 1 (vendor) | Moderately useful (blocked) |
| 13 | https://www.javacodegeeks.com/2025/12/ai-assisted-coding-in-2026-how-github-copilot-cursor-and-amazon-q-are-reshaping-developer-workflows.html | AI-Assisted Coding in 2026 | Tier 3 (overview) | Slightly useful |
| 14 | https://www.morphllm.com/edit-formats | AI Code Edit Formats Guide 2025 | Tier 2 (technical guide) | Useful |

### Sources Cited in Findings
| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus | Context Engineering for AI Agents: Lessons from Building Manus | Todo rewriting as attention manipulation, file-system-as-memory, KV-cache optimization, error retention, structured variation against pattern collapse |
| 2 | https://sankalp.bearblog.dev/my-experience-with-claude-code-20-and-how-to-get-better-at-using-coding-agents/ | Claude Code 2.0 guide | Todo persistence through compaction, sub-agent isolation patterns, proactive compaction at 60%, re-reading files vs. using summaries |
| 3 | https://blog.langchain.com/context-engineering-for-agents/ | Context Engineering (LangChain) | Reducer patterns for file state, memory type taxonomy (episodic/procedural/semantic), state checkpointing |
| 4 | https://rlancemartin.github.io/2025/06/23/context_engineering/ | Context Engineering for Agents | Scratchpad patterns, auto-compact at 95%, file-based instruction persistence |
| 5 | https://fabianhertwig.com/blog/coding-assistants-file-edits/ | Code Surgery: How AI Assistants Make Precise Edits | Edit format comparison across 5 systems, matching strategies, multi-file sequential processing |
| 6 | https://arxiv.org/html/2508.13143v1 | Why Autonomous Agents Fail | Failed self-refinement loops, context window exhaustion, formatting inconsistency |
| 7 | https://arxiv.org/pdf/2503.13657 | Why Multi-Agent LLM Systems Fail | Circular loops, context loss, duplicate effort patterns |
| 8 | https://www.flowhunt.io/blog/advanced-ai-agents-with-file-access-mastering-context-offloading-and-state-management/ | Advanced AI Agents with File Access | Context offloading implementation, reducer pattern for concurrent state updates |
| 9 | https://aider.chat/docs/unified-diffs.html | Unified diffs make GPT-4 Turbo 3X less lazy | Edit format impact on model rigor, 26% to 59% success swing |
| 10 | https://aider.chat/docs/benchmarks.html | Aider benchmarks | Test-fix verification loop, format benchmarking methodology |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Multiple independent high-quality sources confirm the core techniques (todo rewriting, file-system memory, compaction, edit formats, test verification). The Manus blog, Aider benchmarks, and academic failure-mode research provide strong triangulation. Commercial agent internals (Devin, Factory) remain partially opaque but enough public documentation exists to characterize the patterns.

### Further Research Needed
- Quantitative benchmarks specifically measuring multi-file consistency (current benchmarks focus on single-file or task completion)
- How agents construct and maintain dependency graphs between files during large refactoring tasks
- Comparative analysis of compression strategies and their impact on downstream coding accuracy
- Devin's internal vectorized memory system and replay timeline architecture (mentioned in marketing but not technically documented)
