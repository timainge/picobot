# Line of Enquiry 4: IDE-integrated agent patterns (Cline, Roo Code, Continue)

## JSON Findings

```json
{
  "sub_question": "Cline/Roo Code and Continue: What patterns do IDE-integrated agents use for long-running tasks, user interaction, and maintaining consistency?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "finding": "Cline uses a strict single-tool-per-turn ReAct loop with mandatory user confirmation after every tool invocation before proceeding, enforcing atomic confirmed steps over assumption-based workflows",
      "sources": ["elifuzz.github.io/awesome-system-prompts/cline", "kdjingpai.com/en/jiegou-clineshenba/", "gist.github.com/maoxiaoke/cd960ac88e11b08cbb4fa697439ebc68"],
      "confidence": "high"
    },
    {
      "finding": "Cline's system prompt is dynamically assembled (~11k chars) with three sections: tool definitions (XML-formatted with parameters, descriptions, and usage examples), system/environment information, and user preferences including .clinerules. It implements Plan Mode (strategy only, no file operations) and Act Mode (full tool access) as user-toggled states",
      "sources": ["kdjingpai.com/en/jiegou-clineshenba/", "cline.bot/blog/system-prompt-advanced", "elifuzz.github.io/awesome-system-prompts/cline"],
      "confidence": "high"
    },
    {
      "finding": "Cline manages context windows via a sliding window that removes half the conversation history when approaching limits (maxAllowedSize = max(contextWindow - 40000, contextWindow * 0.8)), auto-compact summarization at ~80% capacity, duplicate file read detection replacing redundant content with [DUPLICATE FILE READ] notices, and proactive context handoff via .clinerules-triggered new_task invocations",
      "sources": ["docs.cline.bot/prompting/understanding-context-management", "cline.bot/blog/clines-context-window-explained", "github.com/cline/cline/discussions/1563"],
      "confidence": "high"
    },
    {
      "finding": "Cline's approval flow categorizes operations by risk: destructive/network operations require explicit approval (requires_approval: true), while read-only operations like file reading and builds proceed with lower friction. File changes are presented as diffs requiring sign-off. The edit-test-repair cycle analyzes failures and proposes corrective edits subject to approval",
      "sources": ["createaiagent.net/tools/cline/", "gist.github.com/maoxiaoke/cd960ac88e11b08cbb4fa697439ebc68", "elifuzz.github.io/awesome-system-prompts/cline"],
      "confidence": "high"
    },
    {
      "finding": "Roo Code (fork of Cline) introduced mode-based specialization with permission-restricted agents: Code (coding tasks), Architect (system design), Ask (exploration), Debug, and Orchestrator. Each mode has granular tool permissions (read, edit, command, mcp), regex-based file restrictions, custom instructions via .roo/rules-{mode-slug}/ directories, and sticky model assignments per mode",
      "sources": ["docs.roocode.com/features/custom-modes", "docs.roocode.com/basic-usage/using-modes/", "dev.to/yigit-konur"],
      "confidence": "high"
    },
    {
      "finding": "Roo Code's Orchestrator mode implements a 'Boomerang' pattern for complex workflows: it decomposes tasks into subtasks delegated to specialist modes via new_task tool, each running in isolated context. The Orchestrator intentionally cannot read/write files or execute commands (preventing context poisoning), receiving only completion summaries back from subtasks",
      "sources": ["docs.roocode.com/features/boomerang-tasks", "deepwiki.com orchestrator-mode", "mychen76.medium.com boomerang-tasks"],
      "confidence": "high"
    },
    {
      "finding": "Continue.dev uses a six-step tool handshake agent loop with three tool policy levels (Ask First, Automatic, Excluded). Its architecture separates into core (business logic), extension (IDE-specific), and gui (rendering) communicating via message passing. It provides 'system message tools' to ensure consistent tool functionality across all models regardless of native capabilities",
      "sources": ["docs.continue.dev/ide-extensions/agent/how-it-works", "docs.continue.dev/ide-extensions/agent/how-to-customize", "continue.dev"],
      "confidence": "high"
    },
    {
      "finding": "Memory/persistence across sessions is handled differently: Cline uses .clinerules context handoff and optional Memory Bank files; Roo Code uses mode-specific rule directories and orchestrator summaries; Continue uses MCP-based memory servers (continuedev/rules-memory) that persist data across sessions via tool calls, plus .continue/rules for behavioral configuration",
      "sources": ["hub.continue.dev/continuedev/rules-memory", "docs.cline.bot/prompting/understanding-context-management", "docs.roocode.com/features/custom-instructions"],
      "confidence": "medium"
    }
  ],
  "gaps": [
    "Cline's exact error recovery code paths when replace_in_file SEARCH blocks fail to match (model-specific delimiter adjustments for Claude 4 are mentioned but not fully documented)",
    "Continue's internal conversation manager strategies for keeping history within context windows -- documentation is sparse on this",
    "Quantitative comparison of context efficiency between the three tools",
    "How Continue handles failed tool calls in practice beyond returning error results to the model"
  ]
}
```

## Findings (prose)

Cline's architecture centers on a strict single-tool-per-turn ReAct loop where the model must wait for explicit user confirmation after every tool invocation before proceeding to the next step. The system prompt is not static text but a dynamically assembled document (~11,000 characters) comprising three sections: detailed XML-formatted tool definitions (each with parameters, descriptions, and usage examples), system environment information (OS, working directory, open files), and user preferences including custom instructions from `.clinerules` files. Tools are invoked via XML syntax (e.g., `<read_file><path>...</path></read_file>`), and the prompt enforces thinking via `<thinking>` tags before any tool selection to assess information gaps. A dual Plan/Act mode system lets the user toggle between strategic planning (no file operations permitted) and execution (full tool access), preventing premature implementation of poorly-considered changes (sources: [Cline system prompt analysis](https://elifuzz.github.io/awesome-system-prompts/cline), [Deconstructing Cline](https://www.kdjingpai.com/en/jiegou-clineshenba/), [Cline blog](https://cline.bot/blog/system-prompt-advanced)).

The human-in-the-loop approval flow is a defining pattern of IDE-integrated agents. Cline categorizes tool operations by risk level: destructive operations (package installation, file deletion, network requests with side effects) set `requires_approval: true`, while read-only operations (file reading, directory listing, dev server execution) can proceed with lower friction. File modifications are always presented as diffs requiring developer sign-off before being written. When a user rejects an action, the rejection message is fed back to the model as context, allowing it to adjust its approach. The system supports an iterative edit-test-repair cycle where test failures are analyzed and corrective edits proposed, each subject to approval. Critically, the `attempt_completion` tool cannot execute until all previous tool uses are confirmed successful, acting as a guard against code corruption (sources: [Cline human-in-the-loop](https://createaiagent.net/tools/cline/), [Cline system prompt gist](https://gist.github.com/maoxiaoke/cd960ac88e11b08cbb4fa697439ebc68)).

Context window management is a major engineering challenge for IDE agents running long tasks. Cline employs several strategies: a sliding window algorithm that removes half the conversation history (in user-assistant pairs to preserve conversational coherence) when approaching limits, calculated as `maxAllowedSize = max(contextWindow - 40000, contextWindow * 0.8)`; automatic compaction that summarizes conversations at ~80% capacity while preserving decisions and code changes; duplicate file read detection that replaces redundant content with `[DUPLICATE FILE READ]` notices to save tokens; and proactive context handoff triggered by `.clinerules` thresholds (e.g., "if context usage exceeds 50%") that invoke the `new_task` tool with essential context (summaries, file states, next steps) preloaded into a fresh session. The documentation notes that models show degradation at 70-80% capacity, and effective operation typically stays within 50-70% of advertised limits (sources: [Cline context management docs](https://docs.cline.bot/prompting/understanding-context-management), [Cline context window blog](https://cline.bot/blog/clines-context-window-explained-maximize-performance-minimize-cost)).

Roo Code, which began as "Roo Cline" (a fork of Cline), introduced a paradigm shift from single-behavior assistants to context-aware, permission-restricted agents through its modes system. Each mode (Code, Architect, Ask, Debug, Orchestrator) functions as a distinct behavioral profile with its own role definition placed at the beginning of the system prompt, granular tool group permissions (`read`, `edit`, `command`, `mcp`), regex-based file restrictions (e.g., limiting edits to `.js|.ts` files only), and mode-specific custom instructions loaded from `.roo/rules-{mode-slug}/` directories. Custom modes support sticky model assignments, so switching to Architect mode can automatically select a reasoning model while Code mode uses a faster model. The configuration hierarchy (project `.roomodes` > global `custom_modes.yaml` > built-in defaults) enables team standardization through version-controlled mode definitions (sources: [Roo Code custom modes](https://docs.roocode.com/features/custom-modes), [Roo Code modes usage](https://docs.roocode.com/basic-usage/using-modes/)).

The Orchestrator mode and its "Boomerang" task pattern represent the most sophisticated architectural innovation in Roo Code. The Orchestrator decomposes complex workflows into subtasks delegated to specialist modes via the `new_task` tool, each running in its own isolated conversation context. Critically, the Orchestrator itself cannot read files, write files, call MCP tools, or execute commands -- this deliberate restriction prevents "context poisoning" where excessive implementation details would contaminate the high-level planning context. When a subtask completes, only a summary "boomerangs" back to the Orchestrator via the `attempt_completion` tool's `result` parameter. This creates a clean separation between planning and execution, where results from one subtask can be passed to the next in a pipeline. The pattern mirrors how a human tech lead delegates work: breaking down requirements, assigning to specialists, reviewing summaries, and deciding next steps without getting buried in implementation details (sources: [Roo Code Boomerang Tasks](https://docs.roocode.com/features/boomerang-tasks), [Boomerang Tasks Medium article](https://mychen76.medium.com/boomerang-tasks-make-ai-agent-powered-development-fun-again-522bf8962dc4)).

Continue.dev takes a different architectural approach with a three-component message-passing architecture: "core" (reusable business logic), "extension" (IDE-specific integration), and "gui" (UI rendering). Its agent mode implements a six-step tool handshake loop where tools are sent with requests, the model optionally calls them, user permission is requested (unless policy is Automatic), tools execute, results return, and the cycle repeats. Continue differentiates itself through three configurable tool policies per tool (Ask First, Automatic, Excluded), distinct system messages per mode (`baseAgentSystemMessage` vs `basePlanSystemMessage`), and "system message tools" -- an innovation that ensures consistent tool functionality across all models regardless of their native tool-calling capabilities. For memory persistence, Continue leverages MCP-based memory servers (like `continuedev/rules-memory`) that provide session-spanning storage, plus `.continue/rules` for behavioral configuration that persists across conversations (sources: [Continue agent docs](https://docs.continue.dev/ide-extensions/agent/how-it-works), [Continue customization](https://docs.continue.dev/ide-extensions/agent/how-to-customize), [Continue rules-memory](https://hub.continue.dev/continuedev/rules-memory)).

A cross-cutting pattern across all three tools is the preference for `replace_in_file` / `edit_existing_file` over full file rewrites. Cline's system prompt explicitly instructs defaulting to `replace_in_file` for targeted changes and reserving `write_to_file` for new files or complete rewrites. This diff-based editing approach preserves existing code integrity, reduces token consumption (only the changed portion needs to be in context), and makes changes more reviewable for the human. Cline additionally notes model-specific considerations: Claude 4 required delimiter adjustments (replacing `<>` with `-` and `+`) to improve search-and-replace success rates, demonstrating that prompt engineering for tool use must account for model parsing preferences (sources: [Deconstructing Cline](https://www.kdjingpai.com/en/jiegou-clineshenba/), [Cline advanced system prompt](https://cline.bot/blog/system-prompt-advanced)).

Error recovery in IDE agents generally follows a "feed errors back to the model" pattern rather than programmatic retry logic. When tool execution fails, the error information returns to the model as context, giving it the opportunity to try alternatives. Cline's system prompt includes the pragmatic fallback: "When executing commands, if you don't see the expected output, assume the terminal executed the command successfully," preventing unnecessary blocking. Continue similarly returns tool failures as error results rather than terminating the loop. The broader pattern is that IDE agents rely on the LLM's reasoning capabilities to interpret failures and adapt, with the human approval gate serving as an additional error correction checkpoint (sources: [Cline system prompt](https://elifuzz.github.io/awesome-system-prompts/cline), [Continue agent docs](https://docs.continue.dev/ide-extensions/agent/how-it-works)).

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://www.kdjingpai.com/en/jiegou-clineshenba/ | Deconstructing Cline: Delving into the Engineering Aesthetics of Prompt Design | Tier 2 - Technical blog | Yes |
| 2 | https://docs.roocode.com/features/custom-modes | Customizing Modes - Roo Code Documentation | Tier 1 - Official docs | Yes |
| 3 | https://docs.continue.dev/ide-extensions/agent/how-it-works | How Agent Mode Works - Continue Docs | Tier 1 - Official docs | Yes |
| 4 | https://docs.cline.bot/prompting/understanding-context-management | Context Management - Cline Docs | Tier 1 - Official docs | Yes |
| 5 | https://gist.github.com/maoxiaoke/cd960ac88e11b08cbb4fa697439ebc68 | An example of Cline system prompt | Tier 2 - Primary source (code artifact) | Yes |
| 6 | https://docs.continue.dev/ide-extensions/agent/how-to-customize | How to Customize Agent Mode - Continue Docs | Tier 1 - Official docs | Yes |
| 7 | https://elifuzz.github.io/awesome-system-prompts/cline | Cline - Awesome System Prompts | Tier 2 - Curated collection | Yes |
| 8 | https://cline.bot/blog/system-prompt-advanced | Chapter 4: System Prompt Advanced - Cline | Tier 1 - Official blog | Yes |
| 9 | https://cline.bot/blog/clines-context-window-explained-maximize-performance-minimize-cost | Cline's Context Window Explained | Tier 1 - Official blog | Yes |
| 10 | https://docs.roocode.com/features/boomerang-tasks | Boomerang Tasks - Roo Code Documentation | Tier 1 - Official docs | Yes |
| 11 | https://createaiagent.net/tools/cline/ | Cline: Human-in-the-Loop Coding Agent | Tier 3 - Aggregator | Yes |
| 12 | https://docs.roocode.com/basic-usage/using-modes/ | Using Modes - Roo Code Documentation | Tier 1 - Official docs | Yes |
| 13 | https://hub.continue.dev/continuedev/rules-memory | continuedev/rules-memory - Continue Hub | Tier 1 - Official hub | Yes |
| 14 | https://cline.bot/blog/system-prompt | Chapter 3: System Prompt Fundamentals - Cline | Tier 1 - Official blog | Partial |
| 15 | https://medium.com/@balajibal/dissecting-cline-cline-context-management-260aec3d84cb | Dissecting Cline - Context Management | Tier 2 - Technical blog | No (403) |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://elifuzz.github.io/awesome-system-prompts/cline | Cline system prompt collection | Full system prompt text revealing tool definitions, XML format, thinking tags, guardrails, and single-tool-per-turn enforcement |
| 2 | https://www.kdjingpai.com/en/jiegou-clineshenba/ | Deconstructing Cline prompt design | Detailed analysis of system prompt structure, ReAct framework implementation, Plan/Act modes, and model-specific adaptations |
| 3 | https://docs.cline.bot/prompting/understanding-context-management | Cline context management docs | Auto-compact, context monitoring, task separation, and .clinerules handoff patterns |
| 4 | https://cline.bot/blog/clines-context-window-explained-maximize-performance-minimize-cost | Cline context window blog | Sliding window formula, performance thresholds, .clinerules workflow for proactive handoff |
| 5 | https://docs.roocode.com/features/custom-modes | Roo Code custom modes | Mode architecture, tool group permissions, file restrictions, configuration hierarchy, import/export |
| 6 | https://docs.roocode.com/features/boomerang-tasks | Roo Code Boomerang Tasks | Orchestrator pattern, subtask isolation, context poisoning prevention, summary-only return flow |
| 7 | https://docs.continue.dev/ide-extensions/agent/how-it-works | Continue agent architecture | Six-step tool handshake, tool availability by mode, system message tools concept |
| 8 | https://docs.continue.dev/ide-extensions/agent/how-to-customize | Continue agent customization | Tool policies (Ask First/Automatic/Excluded), system message configuration, MCP integration |
| 9 | https://createaiagent.net/tools/cline/ | Cline human-in-the-loop | Approval workflow, diff presentation, edit-test-repair cycle, traceability |
| 10 | https://gist.github.com/maoxiaoke/cd960ac88e11b08cbb4fa697439ebc68 | Cline system prompt gist | Concrete tool parameter definitions, approval flag mechanics, behavioral constraints |
| 11 | https://hub.continue.dev/continuedev/rules-memory | Continue rules-memory | MCP-based session-spanning memory persistence |
| 12 | https://cline.bot/blog/system-prompt-advanced | Cline advanced system prompt | Tool categories, four-phase orchestration strategy, MCP integration approach |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: All three tools (Cline, Roo Code, Continue) are open source with substantial official documentation. Key claims about system prompt structure, tool definitions, context management, approval flows, and the Boomerang pattern are supported by multiple independent sources including official docs, the actual system prompt text, and detailed technical analyses. The primary gap is Continue's less-documented internal context management, but its overall architecture is well-covered.

### Further Research Needed
- Cline's exact code paths for handling `replace_in_file` match failures and model-specific delimiter adjustments
- Continue's internal conversation manager implementation (how it truncates/compresses history)
- Comparative token efficiency benchmarks across the three tools on equivalent tasks
- How these patterns perform with different underlying models (Claude vs GPT-4 vs open-source)
