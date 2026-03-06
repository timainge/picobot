---
research_query: "What makes high-quality coding agents effective — system prompts, loops, and architectural patterns that help them execute tasks well (long-running task completion, staying on task, multi-file consistency)?"
date: 2026-03-06
slug: agent-architecture-secret-sauce
subagents: 8
total_sources_consulted: 87
total_sources_cited: 52
overall_confidence: high
---

# Research Report: What Makes High-Quality Coding Agents Effective

## Executive Summary

The "secret sauce" of effective coding agents is not a single technique but a convergence of six architectural patterns that compound: (1) a simple ReAct-style loop that defers strategic decisions to the LLM rather than encoding them in scaffolding, (2) tools designed for LLM ergonomics rather than human ergonomics, (3) structured system prompts that define agent behavior as much as the underlying model, (4) aggressive context curation that prioritizes signal density over information completeness, (5) external state anchors (todo lists, persistent files, test results) that survive context compression and keep the agent on task, and (6) error guardrails enforced at the interface level rather than relying on the model to self-correct.

The most surprising finding is the "unreasonable effectiveness" of simplicity. Claude Code's entire loop is ~50 lines. Mini-swe-agent achieves >74% on SWE-bench Verified in ~100 lines of bash. The Agentless approach (no loop at all) matches agent-based systems at 10x lower cost for well-scoped tasks. Complex multi-agent orchestration adds value only for genuinely ambiguous, multi-step tasks — and even then, the most effective patterns (Roo Code's Boomerang, Claude Code's Task tool) use simple delegation with isolated contexts rather than sophisticated coordination protocols.

What matters most is not loop complexity but *context engineering*: curating the smallest possible set of high-signal tokens that maximize the model's ability to make correct decisions. This encompasses repository mapping (Aider's tree-sitter + PageRank approach achieves ~98% token reduction), edit format selection (format alone swings success rates from 26% to 59%), todo-list rewriting as attention manipulation, and persistent instruction files (AGENTS.md reduces median runtime by 29%). As models improve, elaborate scaffolding becomes less necessary — but the principles of structured feedback, error guardrails, and curated context remain essential regardless of model capability.

Overall confidence is high: findings are triangulated across 52 cited sources including 4 peer-reviewed papers, official documentation from all major agents, and multiple independent reverse-engineering analyses.

## Findings

### The ReAct Loop Dominates — And Simpler Is Better

The overwhelming pattern across top coding agents is a simple think-act-observe-repeat loop. Claude Code runs a single-threaded TAOR (Think-Act-Observe-Repeat) loop that terminates when the model produces text without tool calls — the entire logic is reportedly ~50 lines [1][3]. SWE-agent generates atomic `{thought, command}` pairs [8]. OpenHands structures iterations as event-stream steps where the agent reads a State object, calls the LLM, and executes the returned action [9][10]. The design thesis, stated explicitly by Anthropic, is "the runtime is dumb; the model is the CEO" [1].

Plan-and-execute architectures exist but are rarely the primary pattern. Planning emerges organically through mechanisms like Claude Code's TodoWrite, Aider's upfront file identification, and Cursor's recursive sub-planners rather than as a formal separate phase [1][19]. The trend is toward hybrid architectures: lightweight planning with local adaptive ReAct loops for execution.

The Agentless counterpoint deserves attention: its simple three-phase pipeline (localize → repair → validate) achieved competitive SWE-bench results at ~10x lower cost [20], suggesting loop complexity should be proportional to task ambiguity.

**Confidence**: high — Multiple Tier 1 papers and official documentation confirm across all major agents.

### Tools Designed for LLMs, Not Humans

The SWE-agent paper's central contribution — the Agent-Computer Interface (ACI) — established that LLM agents need fundamentally different tools than human developers [8]. Four evidence-based design features emerged: (1) automatic syntax validation via linting on edits, rejecting invalid changes before they propagate; (2) optimized file viewing showing ~100 lines with line numbers instead of unbounded `cat` output; (3) directory search returning filenames rather than verbose context; (4) explicit confirmation messages when commands produce no output ("Your command ran successfully and did not produce any output"). Ablation showed the full ACI solved 10.7 percentage points more than a shell-only baseline [8].

Claude Code's "capability primitives" philosophy takes a complementary approach: ~18 tools organized as Read, Edit, Write, Glob, Grep, Bash, WebSearch, WebFetch, TodoWrite, and Task, with Bash as the "universal adapter" [2][3]. The Edit tool requires a prior Read, enforcing observe-before-act. The principle: "a small set of capability primitives outperforms 100 specialized tools" [3].

Cursor found that providing tool schemas alone is insufficient — models need explicit natural-language instructions for when and when NOT to invoke each tool [30]. Anthropic's context engineering guide adds that tools should have "minimal functional overlap" because ambiguity in tool selection degrades performance [29].

Notably, mini-swe-agent (SWE-agent's successor) achieves >74% on SWE-bench Verified by dropping all custom tools and using only bash [11]. This suggests that as models improve, elaborate ACI scaffolding becomes less critical — but the underlying principles (structured feedback, bounded output, error guardrails) remain embedded in how every modern agent formats tool results.

**Confidence**: high — Ablation data from peer-reviewed paper plus convergent implementations across all agents.

### System Prompts Define the Agent as Much as the Model

A February 2026 cross-agent comparison by Breunig showed that swapping system prompts between agents running on the same model (Opus 4.5) produced dramatically different behaviors: Codex's prompt yielded documentation-first approaches while Claude's generated iterative experimental strategies [25]. This held consistently across many SWE-bench problems.

System prompts follow a consistent structural hierarchy across all examined agents: identity/role framing → environment context (OS, shell, git status) → tool definitions with usage policies → behavioral constraints → output format specifications [25][29]. XML tags or markdown headers delineate sections for parseability. Claude Code's prompt is modular — 110+ conditionally-assembled strings totaling ~24K tokens — engineered for prompt caching (the date was moved out specifically to improve cache hit rates) [2][3].

OpenHands structures its system prompt around a PROBLEM_SOLVING_WORKFLOW with four phases: EXPLORATION, ANALYSIS, IMPLEMENTATION, VERIFICATION [9]. SWE-agent embeds a five-step workflow: find code, reproduce bug, edit source, verify fix, consider edge cases [12]. These workflow prompts explicitly instruct agents to understand context before making changes and verify afterward — preventing the failure mode of jumping straight to implementation.

Negative constraints (NEVER, DO NOT) appear extensively but are evolving. Claude Code 2.0 softened "MUST" to "should" and "NEVER" to "unless" as models improved [28]. The effective pattern reserves hard negative constraints for genuinely dangerous actions while using positive guidance for workflow [28][29].

**Confidence**: high — Convergent evidence from vendor blogs, leaked prompts, and independent analyses.

### Context Engineering Is the Real Secret Sauce

Context management separates effective agents from mediocre ones more than any other factor. The core principle: curate "the smallest possible set of high-signal tokens" rather than dumping maximum information [29].

**Repository mapping**: Aider builds a graph of the codebase using tree-sitter ASTs, applies PageRank with personalization vectors (chat files get 100x weight, mentioned identifiers get 10x), and binary-searches for maximum tags within a token budget. This achieves ~98% token reduction while improving multi-file success from ~40% to ~85% [14][15].

**Context hierarchy**: All agents allocate tokens in the same priority order — system instructions and repo structure first, relevant file contents second, chat history last. When budgets tighten, history is the first to go [14][22].

**Compaction**: Claude Code auto-compacts at ~98% of effective context capacity, sending history for API-based summarization while stripping images and PDFs [2][3]. Practitioners report proactive compaction at ~60% produces better results than waiting for limits [22]. Critically, persistent files (todo lists, CLAUDE.md) survive compaction as continuity anchors [22].

**File-system-as-memory**: Manus treats the filesystem as unlimited persistent storage, compressing context by dropping content but preserving file paths for on-demand retrieval — making compression restorable rather than lossy [21]. Large tool outputs are saved to disk with references rather than held in context.

**KV-cache optimization**: Stable prompt prefixes are essential — even single-token differences (like timestamps) invalidate downstream cache. With cached tokens costing 10x less, this determines whether long-running agent sessions are commercially viable [21].

**Confidence**: high — Quantitative data from Aider benchmarks, Manus production experience, and multiple independent analyses.

### Staying on Task: External Anchors Beat Internal Memory

The most distinctive technique for maintaining focus during long tasks is **todo-list rewriting as attention manipulation**. Pioneered by Manus and adopted by Claude Code, the agent continuously rewrites a checklist, pushing the global plan into the tail of the context where transformer attention is strongest [21][22]. Claude Code's TodoWrite creates a JSON checklist re-injected every 5-10 turns as system reminders [2][3]. However, Manus discovered ~1/3 of all actions were consumed by todo maintenance, leading them toward dedicated planner agents [21].

**Sub-agent isolation** prevents context contamination. Claude Code's Task tool spawns separate TAOR loops with independent 200K context windows; results return as summaries to prevent "context collapse" [2][3]. Roo Code's Orchestrator mode takes this further — the orchestrator intentionally cannot read/write files or execute commands, receiving only completion summaries, preventing "context poisoning" from implementation details [18]. Cursor runs up to 8 parallel agents in separate git worktrees [22].

**Testing is the primary consistency verification mechanism** for multi-file changes. Aider runs unit tests after each edit and feeds failures back for correction. SWE-agent validates linting on every edit (51.7% of trajectories contain at least one failed edit caught by linting) [8][13]. The pattern is universal: agents that test after editing significantly outperform those that don't, because tests surface dependency violations invisible from examining individual files [22].

**Project instruction files** provide stable context that survives compaction and session boundaries. CLAUDE.md implements a 6-layer hierarchy (organization → project → directory → user → local → auto-learned) [2]. The AGENTS.md standard (backed by Google, OpenAI, Factory, Sourcegraph, Cursor) shows manifest files reduce median runtime by 29% and output tokens by 17% [26]. Over 50% of effective agent specification content is domain knowledge rather than behavioral instructions [26].

**Confidence**: high — Production-validated patterns from Manus, Claude Code, and empirical AGENTS.md data.

### Error Recovery: Interface-Level Guardrails Over Model Self-Correction

The most impactful error recovery pattern is **enforcing correctness at the interface level** rather than hoping the model self-corrects. SWE-agent's linter rejects syntactically invalid edits before they enter the event stream — without this, over 51.7% of trajectories would propagate syntax errors into subsequent reasoning [8][13]. Aider's flexible patching system applies multiple fallback strategies when diffs don't match; disabling it causes a 9x increase in editing errors [15].

**Stuck detection** requires external enforcement because agents are unreliable at recognizing when they're stuck. OpenHands monitors five patterns: repeating action-observation cycles (4+ times), action-error cycles (3+ times), monologue without user input (3+ messages), alternating action ping-pong (6+ cycles), and context window errors [9]. Effective termination mechanisms include hard iteration caps (25 turns is common), repetition detection, and token/time budgets [23]. MemGPT's elegant inversion — agents terminate by default and must explicitly request continuation via `request_heartbeat` — prevents runaway loops by design [24].

**Error information handling** varies significantly. SWE-agent omits all but the first error message on retries, preventing context pollution from repeated failures [8]. Cursor separates diff generation (main LLM) from application (cheaper model), with a `reapply` fallback to a more expensive model when standard apply fails [19]. Manus retains failed actions with stack traces in context, allowing models to implicitly update beliefs — which they consider "one of the clearest indicators of true agentic behavior" [21].

**Edit format choice** has an outsized impact on error rates. Aider's benchmarks show format alone swings success from 26% to 59% for the same model [15]. Unified diffs reduced GPT's "laziness" by 3x by framing output as machine-readable patch data [15]. The architect mode pattern (one model reasons freely, another formats edits) achieved 85% vs 77.4% baseline by eliminating the cognitive tax of simultaneously solving and formatting [16].

**Confidence**: high — Quantitative ablation data from SWE-agent paper, Aider benchmarks, and convergent implementations.

### Agent Failure Modes in Long Tasks

Research identifies three primary failure patterns: **failed self-refinement** (repeating the same broken strategy in loops), **context window exhaustion** (producing disconnected responses), and **few-shot pattern collapse** where agents mimic repetitive patterns in their own history, causing drift and hallucination [31][32].

Trajectory analysis of 2,294 SWE-agent tasks found that failed trajectories are 12.6-18.5% longer than successful ones. File-level localization reaches 95.9% on successes but function-level accuracy is only 33.5% — success depends on approximate localization and iterative refinement rather than precise initial targeting [13]. Anti-patterns include non-adaptive retry cycles and generating fixes without intermediate testing.

Manus counters pattern collapse with "structured variation" — injecting different serialization templates, alternate phrasing, and minor formatting noise to break brittle repetition patterns [21]. This is a practical technique that picobot could adopt: when the agent's recent history shows repetitive action patterns, vary the prompt formatting to break the pattern.

**Confidence**: high — Academic papers on agent failure modes plus production data from Manus.

## Contradictions and Open Questions

### Contradictions Found

Mini-swe-agent's success (>74% SWE-bench Verified with ~100 lines, no custom tools) appears to contradict SWE-agent's ablation findings showing custom ACI tools provide 10.7 percentage points improvement [8][11]. The resolution is temporal: as models improve (GPT-4 → Claude 4 era), the scaffolding that was critical in 2024 becomes less necessary. The underlying principles (structured feedback, bounded output) remain important but can be achieved through simpler means.

Manus found todo-list rewriting consumed ~1/3 of actions (overhead concern) [21], while Claude Code treats TodoWrite as a critical staying-on-task mechanism [2]. The resolution may be scale-dependent: for shorter tasks, inline todo tracking is efficient; for very long tasks, a dedicated planner agent is worth the architectural complexity.

### Open Questions

- **Multi-file consistency benchmarks**: No standardized benchmarks specifically measure cross-file consistency. Current benchmarks test single-file edits or overall task completion, making it hard to isolate multi-file patterns empirically.
- **Optimal retry thresholds**: The number of retry iterations before backtracking vs. abandoning an approach is not well-studied. Cursor caps at 3, but the optimal number likely depends on error type.
- **Model training vs. prompt engineering**: How much of Claude Code's effectiveness comes from model fine-tuning for agentic tool use vs. the system prompt and scaffolding? This is nearly impossible to isolate externally.
- **Commercial agent architectures**: Devin's vectorized memory and replay timeline, Factory Code Droid's consistency mechanisms, and Copilot Workspace's internal loop structure remain undocumented.
- **Dependency graph construction**: How agents build and maintain understanding of cross-file relationships during large refactoring tasks is poorly documented across all agents.

## Sources

See [sources.md](sources.md) for the full deduplicated source list.

### Key Sources

| # | URL | Title | Tier | Contribution |
|---|-----|-------|------|-------------|
| 1 | https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/ | Claude Code: Behind-the-scenes of the master agent loop | 2 | Detailed reverse-engineering of TAOR loop, tool philosophy, compressor, real-time steering |
| 2 | https://code.claude.com/docs/en/how-claude-code-works | How Claude Code works | 1 | Authoritative description of loop, tools, context management, permissions, sub-agents |
| 3 | https://github.com/Piebald-AI/claude-code-system-prompts | Claude Code System Prompts Archive | 1 | Full inventory of 110+ system prompt strings and 18 tool descriptions |
| 8 | https://arxiv.org/abs/2405.15793 | SWE-agent: Agent-Computer Interfaces (NeurIPS 2024) | 1 | ACI concept, ablation study, linter impact, custom tool design principles |
| 9 | https://arxiv.org/html/2407.16741v3 | OpenHands platform paper (ICLR 2025) | 1 | Event-stream architecture, sandbox runtime, multi-agent delegation |
| 14 | https://aider.chat/docs/repomap.html | Aider Repository Map | 1 | Tree-sitter + PageRank context curation, 98% token reduction |
| 15 | https://aider.chat/docs/unified-diffs.html | Unified diffs make GPT-4 Turbo 3X less lazy | 1 | Edit format impact on success rates, flexible patching |
| 21 | https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus | Context Engineering: Lessons from Building Manus | 1 | Todo rewriting, file-system memory, KV-cache optimization, structured variation |
| 25 | https://www.dbreunig.com/2026/02/10/system-prompts-define-the-agent-as-much-as-the-model.html | System Prompts Define the Agent | 1 | Cross-agent prompt comparison on same model, behavioral divergence evidence |
| 29 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | Effective Context Engineering | 1 | Context engineering framework, tool design principles, progressive disclosure |
