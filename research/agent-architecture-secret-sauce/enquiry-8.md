# Line of Enquiry 8: System prompt engineering patterns across coding agents

## JSON Findings

```json
{
  "sub_question": "System prompt engineering patterns: What common patterns appear across high-quality agent system prompts?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "finding": "Agent system prompts follow a consistent structural hierarchy: identity/role framing, then environment context injection, then tool definitions with usage policies, then behavioral constraints, then output format specifications. XML tags or markdown headers delineate sections for parseability.",
      "sources": ["anthropic.com/engineering/effective-context-engineering", "tetrate.io/learn/ai/system-prompts-guide", "converter.brightcoding.dev system prompts guide"],
      "confidence": "high"
    },
    {
      "finding": "System prompts define agent behavior as much as the underlying model. Swapping system prompts between agents using the same model (Opus 4.5) produced divergent workflows: Codex's prompt yielded documentation-first approaches while Claude's generated iterative experimental strategies. Prompt length varies dramatically -- Claude Code and OpenHands prompts are under half the length of Codex and Gemini versions.",
      "sources": ["dbreunig.com/2026/02/10/system-prompts-define-the-agent", "cursor.com/blog/codex-model-harness"],
      "confidence": "high"
    },
    {
      "finding": "Tool descriptions require three elements for correct usage: (1) clear descriptions of when to use vs. when NOT to use each tool, (2) parameter schemas with types and constraints, (3) concrete usage examples. Cursor found that providing tool definitions alone is insufficient -- models like Codex need explicit literal instructions for when to invoke tools. Minimal functional overlap between tools is critical to avoid decision ambiguity.",
      "sources": ["augmentcode.com/blog/11-prompting-techniques", "anthropic.com/engineering/effective-context-engineering", "cursor.com/blog/codex-model-harness"],
      "confidence": "high"
    },
    {
      "finding": "Negative constraints (NEVER, DO NOT) appear extensively in production agent prompts but research shows positive instructions are generally more effective. Leading agents use negative constraints strategically for high-stakes behaviors (security, destructive operations) while using positive framing for workflow guidance. Claude Code 2.0 evolved toward softer language -- 'MUST' became 'should', 'NEVER' got qualified with 'unless'.",
      "sources": ["dbreunig.com/2026/02/10/system-prompts-define-the-agent", "mikhail.io/2025/09/sonnet-4-5-system-prompt-changes", "palantir.com/docs/foundry/aip/best-practices"],
      "confidence": "high"
    },
    {
      "finding": "Project-level instruction files (CLAUDE.md, .cursorrules, AGENTS.md) provide codified context that measurably improves agent performance. Empirical data shows AGENTS.md files are associated with a 29% reduction in median runtime and 17% reduction in output token consumption. A three-tier memory architecture (hot constitution, specialized agent specs, cold knowledge base) scales better than single manifest files.",
      "sources": ["arxiv.org/html/2602.20478v1 (Codified Context paper)", "agents.md", "kau.sh/blog/agents-md"],
      "confidence": "high"
    },
    {
      "finding": "Parallel tool execution is universally emphasized across agent prompts. Claude directs 'maximize use of parallel tool calls', Cursor uses 'CRITICAL INSTRUCTION: involve all relevant tools concurrently'. Prompts also consistently fight model training biases -- repeated instructions, all-caps admonishments, and redundant emphasis on behaviors the model tends to get wrong (e.g., minimizing code comments, avoiding unnecessary confirmations).",
      "sources": ["dbreunig.com/2026/02/10/system-prompts-define-the-agent", "weaxsey.org/en/articles/2025-10-12"],
      "confidence": "high"
    },
    {
      "finding": "Progressive disclosure and just-in-time context loading are key patterns for managing prompt length vs. effectiveness tradeoffs. Claude's Skill architecture uses a meta-tool dispatcher: minimal skill descriptions in the tool definition, with full 500-5000 word instructions injected only when a skill is selected. This avoids token overhead from embedding all capabilities upfront while maintaining discoverability.",
      "sources": ["leehanchung.github.io/blogs/2025/10/26/claude-skills-deep-dive", "anthropic.com/engineering/effective-context-engineering"],
      "confidence": "high"
    },
    {
      "finding": "Environment context injection is standard practice: OS, shell, working directory, git status, file listings are dynamically injected into system prompts. Claude Code uses multi-layered context optimization: isolated sub-agent contexts, session memory via 50-character summaries, and structured compaction prompts that require verbatim code snippets and chronological analysis for auditable context reduction.",
      "sources": ["weaxsey.org/en/articles/2025-10-12", "anthropic.com/engineering/effective-context-engineering", "converter.brightcoding.dev system prompts guide"],
      "confidence": "high"
    }
  ],
  "gaps": [
    "Limited access to actual production system prompt text for side-by-side comparison of exact wording patterns",
    "No controlled experimental studies measuring the impact of individual prompt sections (e.g., removing constraints vs. removing examples)",
    "Cursor and Windsurf prompt authenticity is uncertain -- some leaked prompts were confirmed experimental, not production"
  ]
}
```

## Findings (prose)

**Structural hierarchy is the foundation.** Across every major coding agent examined -- Claude Code, Cursor, Codex CLI, Gemini CLI, OpenHands, and Kimi CLI -- system prompts follow a consistent layered architecture. They open with identity and role framing ("You are Claude Code, Anthropic's official CLI for Claude"), proceed to environment context (OS, shell, working directory, git status), then enumerate tool definitions with usage policies, then specify behavioral constraints, and finally describe output formatting expectations. Anthropic's context engineering guide recommends organizing these layers with XML tags or markdown headers so models can parse instruction hierarchy unambiguously (Anthropic, "Effective Context Engineering for AI Agents," 2025). The Tetrate system prompts guide identifies five design patterns (Specialist, Structured Output, Conversational Guide, Safety-First, Adaptive Complexity) that map to different use cases but share this same hierarchical skeleton (Tetrate, "System Prompts: Design Patterns and Best Practices").

**System prompts define the agent as much as the model.** A February 2026 analysis by Drew Breunig compared six coding agents all running on the same model (Opus 4.5) but with their original system prompts. The results were striking: agents with Codex's prompt produced methodical documentation-first workflows, while those with Claude's prompt generated iterative experimental strategies. This behavioral divergence held consistently across many SWE-Bench problems. Prompt length varied dramatically -- Claude Code and OpenHands prompts were under half the length of Codex and Gemini versions, yet Cursor dedicated over one-third of its tokens to personality instructions (Breunig, "How System Prompts Define Agent Behavior," 2026). This finding underscores that the system prompt is not merely a set of guidelines but a core architectural component that shapes the agent's problem-solving strategy.

**Tool descriptions require specificity beyond schema definitions.** Augment Code's guide identifies that providing a tool definition alone is insufficient for reliable invocation. Cursor's engineering team confirmed this empirically: when integrating OpenAI Codex models, they found that Codex would not reliably call a `read_lints` tool based on its schema alone -- it required explicit natural-language instructions stating when to invoke it (Cursor, "Improving Cursor's Agent for OpenAI Codex Models"). Anthropic's context engineering guide adds that tools should have "minimal functional overlap" because "if a human engineer can't definitively say which tool should be used in a given situation, an AI agent can't be expected to do better" (Anthropic). Claude Code's tool descriptions balance specificity with flexibility: Grep includes regex syntax notes and usage examples, Bash separates security considerations from basic functionality, and Task tools specify when NOT to use them (Weaxsey, "A Brief Analysis of Claude Code's Execution and Prompts," 2025).

**Negative constraints serve a strategic role but are less effective than positive framing.** Production agent prompts are laden with NEVER, DO NOT, and MUST NOT instructions, particularly around security-critical operations (destructive git commands, credential handling, unauthorized file creation). However, research from Palantir and others indicates that positive instructions ("do X") are generally more effective than negative ones ("don't do Y") for guiding model behavior. Claude Code 2.0's prompt evolution reflects this insight: as models improved, "MUST" softened to "should," "NEVER" gained "unless" qualifiers, and "VERY IMPORTANT" markers disappeared entirely (Shilkov, "Claude Code 2.0 System Prompt Changes," 2025). The most effective pattern appears to be reserving hard negative constraints for genuinely dangerous actions while using positive workflow guidance for everything else.

**Project-level instruction files measurably improve performance.** The AGENTS.md standard, jointly launched by Google, OpenAI, Factory, Sourcegraph, and Cursor under the Linux Foundation's Agentic AI Foundation, addresses the fragmentation of per-tool instruction files (CLAUDE.md, .cursorrules, .github/copilot-instructions.md). Empirical data from the "Codified Context" paper (arXiv:2602.20478) shows that manifest files reduce median agent runtime by 29% and output token consumption by 17%. However, single-file manifests do not scale: the paper proposes a three-tier architecture with a hot constitution (~660 lines loaded every session), 19 specialized agent specifications (~9,300 lines total), and 34 cold-memory documents (~16,250 lines) retrieved on demand. A critical finding is that over 50% of agent specification content is domain knowledge rather than behavioral instructions, suggesting that embedding project knowledge matters more than tuning agent personality.

**Progressive disclosure manages the prompt length vs. effectiveness tradeoff.** Enterprise teams deploying AI between 2024 and 2025 observed accuracy plateaus even as prompt length doubled. Claude's Skill architecture addresses this with a meta-tool pattern: a `Skill` tool's description contains only skill names and brief descriptions, and full instructions (500-5,000 words) are injected into the conversation only when Claude selects a specific skill. This dual-message injection separates human-visible transparency messages from hidden AI instructions via an `isMeta` flag (Lee, "Claude Agent Skills: A First Principles Deep Dive," 2025). Similarly, Anthropic's context engineering guide advocates "just-in-time" context loading: maintain lightweight identifiers and dynamically retrieve full data at runtime, mirroring how human experts retrieve information on demand rather than memorizing entire corpuses.

**Parallel execution and bias-fighting are universal prompt patterns.** Every major coding agent's system prompt emphasizes concurrent tool calls -- Claude uses "maximize use of parallel tool calls," Cursor escalates to "CRITICAL INSTRUCTION." Prompts also systematically counteract model training artifacts: multiple agents explicitly suppress code commenting tendencies, override tendencies toward verbosity or unnecessary confirmation, and use repeated all-caps admonishments for behaviors the model consistently gets wrong (Breunig, 2026). Claude Code's prompt repeats the brevity constraint ("fewer than 4 lines") multiple times, using redundancy as emphasis for its CLI environment. This pattern of fighting known model biases through targeted, sometimes aggressive prompt language is one of the most consistent findings across all examined agents.

**Context engineering supersedes prompt engineering for agents.** Anthropic frames the shift as moving from crafting individual prompts to managing entire context windows across multi-turn agent interactions. The core principle is curating "the smallest possible set of high-signal tokens that maximize the likelihood of some desired outcome." This includes structured compaction (summarizing conversation history while preserving architectural decisions), external memory files (NOTES.md, TODO.md) that persist beyond context windows, and multi-agent architectures where sub-agents return condensed 1,000-2,000 token summaries rather than full exploration records. The "right altitude" problem is central: prompts that are too specific create brittle if-else logic requiring constant maintenance, while prompts that are too vague fail to guide behavior effectively. The optimal approach provides "strong heuristics" rather than exhaustive rules (Anthropic, "Effective Context Engineering," 2025).

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://www.dbreunig.com/2026/02/10/system-prompts-define-the-agent-as-much-as-the-model.html | How System Prompts Define Agent Behavior | Tier 1 - Primary Research | Yes |
| 2 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | Effective Context Engineering for AI Agents | Tier 1 - Vendor Engineering Blog | Yes |
| 3 | https://www.augmentcode.com/blog/how-to-build-your-agent-11-prompting-techniques-for-better-ai-agents | 11 Prompting Techniques for Better AI Agents | Tier 1 - Vendor Engineering Blog | Yes |
| 4 | https://cursor.com/blog/agent-best-practices | Cursor Agent Best Practices | Tier 1 - Vendor Documentation | Yes |
| 5 | https://cursor.com/blog/codex-model-harness | Improving Cursor's Agent for OpenAI Codex Models | Tier 1 - Vendor Engineering Blog | Yes |
| 6 | https://arxiv.org/html/2602.20478v1 | Codified Context: Infrastructure for AI Agents in a Complex Codebase | Tier 1 - Academic Paper | Yes |
| 7 | https://leehanchung.github.io/blogs/2025/10/26/claude-skills-deep-dive/ | Claude Agent Skills: A First Principles Deep Dive | Tier 2 - Technical Analysis | Yes |
| 8 | https://weaxsey.org/en/articles/2025-10-12/ | A Brief Analysis of Claude Code's Execution and Prompts | Tier 2 - Technical Analysis | Yes |
| 9 | https://tetrate.io/learn/ai/system-prompts-guide | System Prompts: Design Patterns and Best Practices | Tier 2 - Technical Guide | Yes |
| 10 | https://converter.brightcoding.dev/blog/system-prompts-for-ai-agents-the-complete-2026-guide-to-building-powerful-safe-autonomous-systems | System Prompts for AI Agents: Complete 2026 Guide | Tier 2 - Technical Guide | Yes |
| 11 | https://mikhail.io/2025/09/sonnet-4-5-system-prompt-changes/ | Claude Code 2.0 System Prompt Changes | Tier 2 - Technical Analysis | Yes |
| 12 | https://agents.md/ | AGENTS.md | Tier 1 - Standard Specification | Moderate |
| 13 | https://kau.sh/blog/agents-md/ | Keep your AGENTS.md in sync | Tier 3 - Blog Post | Moderate |
| 14 | https://github.com/x1xhlol/system-prompts-and-models-of-ai-tools | System Prompts and Models of AI Tools (leaked prompts collection) | Tier 3 - Community Collection | Moderate |
| 15 | https://github.com/Piebald-AI/claude-code-system-prompts | Claude Code System Prompts Repository | Tier 2 - Community Analysis | Moderate |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://www.dbreunig.com/2026/02/10/system-prompts-define-the-agent-as-much-as-the-model.html | How System Prompts Define Agent Behavior | Cross-agent comparison showing prompts shape behavior more than models; parallel execution and bias-fighting patterns |
| 2 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | Effective Context Engineering for AI Agents | Context engineering framework, tool design principles, just-in-time loading, right-altitude problem |
| 3 | https://www.augmentcode.com/blog/how-to-build-your-agent-11-prompting-techniques-for-better-ai-agents | 11 Prompting Techniques for Better AI Agents | Context-first approach, consistency across components, prompting plateaus |
| 4 | https://cursor.com/blog/codex-model-harness | Improving Cursor's Agent for OpenAI Codex Models | Model-specific tool instruction requirements, harness tuning methodology |
| 5 | https://arxiv.org/html/2602.20478v1 | Codified Context: Infrastructure for AI Agents | Three-tier memory architecture, 29% runtime reduction from manifest files, domain knowledge > behavioral instructions |
| 6 | https://leehanchung.github.io/blogs/2025/10/26/claude-skills-deep-dive/ | Claude Agent Skills: A First Principles Deep Dive | Meta-tool dispatcher pattern, dual-message injection, progressive disclosure architecture |
| 7 | https://weaxsey.org/en/articles/2025-10-12/ | A Brief Analysis of Claude Code's Execution and Prompts | Claude Code prompt structure analysis, constraint repetition patterns, compaction strategy |
| 8 | https://mikhail.io/2025/09/sonnet-4-5-system-prompt-changes/ | Claude Code 2.0 System Prompt Changes | Evolution from hard constraints to softer guidance as models improve |
| 9 | https://tetrate.io/learn/ai/system-prompts-guide | System Prompts: Design Patterns and Best Practices | Five design patterns taxonomy, essential component framework |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Multiple independent high-quality sources confirm consistent patterns across coding agent system prompts. The combination of vendor engineering blogs (Anthropic, Cursor, Augment), independent analyses (Breunig, Weaxsey, Lee), and academic research (Codified Context paper) provides strong triangulation. The leaked/published prompt collections enable direct verification of structural claims.

### Further Research Needed
- Controlled ablation studies isolating the impact of individual prompt sections (e.g., removing tool examples, removing negative constraints) on agent benchmark performance
- Longitudinal analysis of how system prompts evolve as underlying models improve (the Claude Code 2.0 softening trend suggests prompts should co-evolve with model capabilities)
- Quantitative comparison of prompt length vs. task success rate across different agent architectures
