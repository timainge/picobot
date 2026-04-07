# Enquiry 2: SWE-bench Top Agents — Planning Phase Architecture

## Key Findings (JSON)

```json
{
  "confidence": "high",
  "findings": [
    {
      "claim": "Agentless uses a fixed three-step hierarchical localization pipeline (file → function/class → edit location) as a pre-editing phase, with no dynamic replanning. Each step is a discrete LLM call with a structured output format.",
      "source_url": "https://arxiv.org/html/2407.01489v1",
      "source_tier": 1
    },
    {
      "claim": "Agentless Step 1 (file localization): LLM receives the repository directory tree and issue text, asked to output a ranked list of the top N (default 3) suspicious files. Uses greedy decoding.",
      "source_url": "https://arxiv.org/html/2407.01489v1",
      "source_tier": 1
    },
    {
      "claim": "Agentless Step 2 (function localization): LLM receives skeleton files (class/function signatures only) for each suspicious file, asked to output a list of classes and functions to examine. Reduces context to ~813 average lines while covering 55.3% of ground truth.",
      "source_url": "https://arxiv.org/html/2407.01489v1",
      "source_tier": 1
    },
    {
      "claim": "Agentless Step 3 (edit location): LLM receives full code of identified classes/functions, asked to identify final edit locations (by line numbers, function, or class names). Generates 4 samples. Reduces context to ~246 lines at 50.8% ground truth coverage.",
      "source_url": "https://arxiv.org/html/2407.01489v1",
      "source_tier": 1
    },
    {
      "claim": "Agentless repair phase: LLM receives edit locations and is asked to produce multiple candidate patches in a Search/Replace diff format (two blocks: original snippet + replacement). No re-evaluation of the plan during repair — patches are filtered by syntax/test validity then ranked by majority voting.",
      "source_url": "https://arxiv.org/html/2407.01489v1",
      "source_tier": 1
    },
    {
      "claim": "SWE-agent has no explicit pre-editing planning phase. It uses a pure ReAct loop with a custom ACI (Agent-Computer Interface) providing tools: find_file, search_file, search_dir, view, edit. Localization emerges from tool use over iterations, not from a dedicated planning call.",
      "source_url": "https://arxiv.org/abs/2405.15793",
      "source_tier": 1
    },
    {
      "claim": "SWE-agent's ACI design principle: shape actions, documentation, and environment feedback to complement LM limitations. Custom tools return concise, context-limited outputs to prevent context window overflow. History processor compresses conversation before each LLM call.",
      "source_url": "https://swe-agent.com/latest/background/architecture/",
      "source_tier": 1
    },
    {
      "claim": "MASAI (Modular Architecture for Software-engineering AI Agents) uses five specialized sequential sub-agents: (1) Test Template Generator, (2) Issue Reproducer, (3) Edit Localizer, (4) Fixer, (5) Ranker. Each sub-agent runs its own ReAct loop with a specific objective.",
      "source_url": "https://arxiv.org/html/2406.11638v1",
      "source_tier": 1
    },
    {
      "claim": "MASAI Edit Localizer: dedicated ReAct sub-agent whose sole objective is to identify files/classes/functions to edit (not to fix anything). Up to 25 steps, temperature=0. Achieves 75% localization rate vs SWE-agent's 61%.",
      "source_url": "https://arxiv.org/html/2406.11638v1",
      "source_tier": 1
    },
    {
      "claim": "MASAI Fixer: uses Chain-of-Thought without environment actions. Takes localization output, produces multiple candidate patches in 'pre/post' format with line numbers. Temperature=0.5, 5 candidates sampled.",
      "source_url": "https://arxiv.org/html/2406.11638v1",
      "source_tier": 1
    },
    {
      "claim": "Moatless Tools uses a finite state machine with states: Search, Plan, Edit. Semantic search tool with natural language queries finds relevant code chunks. Plan state can transition to any other state (not just Edit), enabling dynamic replanning.",
      "source_url": "https://github.com/aorwall/moatless-tools",
      "source_tier": 1
    },
    {
      "claim": "OpenHands/CodeAct has no dedicated pre-execution planning phase. It uses an event-driven action loop where ActionEvents capture tool calls with embedded reasoning (ThinkingBlock). Planning is emergent from the ReAct loop, not a separate LLM call.",
      "source_url": "https://arxiv.org/html/2511.03690v1",
      "source_tier": 1
    },
    {
      "claim": "SWE-Search (Moatless variant) adds MCTS over the FSM state space. Value Agent evaluates each state-action pair with a (score, explanation) tuple. This provides iterative re-evaluation during execution, which is the closest to plan revision among these systems.",
      "source_url": "https://arxiv.org/html/2410.20285v1",
      "source_tier": 1
    },
    {
      "claim": "The leaderboard analysis paper (2506.17208) identifies three architecture patterns: Fixed Execution (rigid pipeline), Scaffolded Execution (LLM decisions within predefined stages), and Emergent Autonomy (fully agentic). No single pattern dominates top performance.",
      "source_url": "https://arxiv.org/html/2506.17208v2",
      "source_tier": 1
    }
  ],
  "gaps": [
    "Exact verbatim prompts for Agentless localization steps not published in paper — implementation in source code only",
    "OpenHands CodeAct 2.1 internal prompting details not publicly documented",
    "Moatless Tools FSM state transition prompts and output schemas not fully documented publicly",
    "Whether top 2025 commercial agents (Claude Code, Devin, Cursor) use pre-execution planning phases is not publicly disclosed"
  ]
}
```

## Findings (prose)

### Agentless: The Clearest Two-Phase Architecture

Agentless (OpenAutoCoder, arXiv 2407.01489) is the canonical example of explicit pre-editing planning. It deliberately removes the agent loop and replaces it with a fixed three-step localization pipeline followed by a repair phase. The localization phase makes three sequential LLM calls, each narrowing scope: (1) file localization — the LLM receives the repository directory tree plus issue text and outputs a ranked list of at most 3 suspicious files; (2) function/class localization — skeleton representations of those files (signatures only, no bodies) are passed together and the LLM outputs a list of relevant classes and functions; (3) edit location — full code of identified elements is passed and the LLM identifies specific line numbers, functions, or classes to edit. Steps 1-2 use greedy decoding; step 3 generates 4 samples. The paper reports 77.7% file-level ground truth coverage after step 1, dropping to 55.3% after step 2 and 50.8% after step 3 — each step reduces context size at a cost of coverage. Total localization cost: $0.05 per issue. The repair phase then generates multiple patches in a Search/Replace diff format and selects among them by majority voting after filtering out syntax errors and test failures. Critically, there is no re-evaluation of the localization during repair: the plan is fixed before editing begins.

### SWE-agent: Emergent Localization via ACI

SWE-agent (Princeton/arXiv 2405.15793) takes the opposite approach: no pre-editing planning call at all. The agent operates in a pure ReAct loop, receiving the issue text and using a custom Agent-Computer Interface (ACI) — a curated set of shell-style tools (find_file, search_file, search_dir, view, edit) designed to produce concise outputs that fit the context window. Localization is emergent: the agent typically begins by attempting to reproduce the issue or searching for relevant code, and the trajectory that emerges from these tool calls constitutes its "understanding" of where to edit. The ACI's design is the key design artifact — tool outputs are constrained to prevent context overflow, and a history processor compresses conversation history before each model call. Mini-SWE-agent (the successor) distills this further to bash-only with no specialized tools, achieving >74% on SWE-bench Verified. The localization vs. editing distinction exists in SWE-agent's typical execution order but is not architecturally enforced.

### MASAI: Modular Sub-Agents with Dedicated Localizer

MASAI (arXiv 2406.11638) is the most architecturally explicit about separating planning from editing. It uses five specialized sequential sub-agents: Test Template Generator (explores repo docs, produces a template test + run command via ReAct), Issue Reproducer (writes a bug-reproducing test via ReAct), Edit Localizer (a dedicated ReAct sub-agent whose sole purpose is identifying which files/classes/functions to change — it never writes a fix), Fixer (uses Chain-of-Thought reasoning without tool access to generate 5 candidate patches in pre/post format with line numbers), and Ranker (executes reproduction test against each patch candidate and selects the best). MASAI's key insight is that localizing and fixing require different capabilities — the Edit Localizer achieves 75% localization accuracy (vs SWE-agent's 61%) precisely because it has no other objective. The Fixer operates without environment access: it receives localization output and reasons to a patch purely via CoT.

### Moatless Tools and SWE-Search: FSM with Optional Replanning

Moatless Tools uses a finite state machine with Search, Plan, and Edit states, where a semantic search tool (natural language query over code embeddings) provides context injection. The critical design decision is that the Plan state can transition to any state — this allows the agent to decide mid-execution to search more rather than proceed to editing. SWE-Search (arXiv 2410.20285) extends this with Monte Carlo Tree Search over the FSM state space: a Value Agent evaluates each state-action pair with a (numerical score, natural language explanation) tuple, enabling iterative re-evaluation during execution — the closest any of these systems comes to continuous plan revision. The Moatless philosophy is that tool design matters more than reasoning sophistication: "it is crucial to build good tools to insert the right context into the prompt" rather than relying on the LLM to reason its way to a solution.

### OpenHands/CodeAct: Pure Action Loop

OpenHands (arXiv 2407.16741, updated 2511.03690) uses a pure event-driven action loop with no dedicated pre-execution planning call. The LLM generates ActionEvents that embed both a tool call and reasoning (ThinkingBlock for extended thinking on Anthropic models). Planning is emergent from the loop, not architecturally separated. CodeAct 2.1 achieves 53% on SWE-bench and 72% on SWE-bench Verified with extended thinking — suggesting that sufficiently capable models can handle planning implicitly within the ReAct loop when given adequate context and compute. The SDK architecture (v2) is designed for composability: agents, runtimes, and evaluation harnesses are separate, but the default agent does not have a pre-loop planning phase.

### Cross-Cutting Pattern

The survey paper (arXiv 2506.17208) identifies three architectural patterns: Fixed Execution (Agentless-style rigid pipeline), Scaffolded Execution (MASAI-style predefined stages with LLM decisions within each), and Emergent Autonomy (SWE-agent/OpenHands-style fully agentic loops). The paper finds no single pattern dominates top performance — the leaderboard includes high-performing representatives of all three. The trend in 2025 (DeepSWE, mini-SWE-agent) appears to be toward the emergent autonomy end, with better models internalizing planning rather than requiring explicit scaffolding.

## Sources

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://arxiv.org/html/2407.01489v1 | Agentless: Demystifying LLM-based Software Engineering Agents (HTML) | 1 | Yes — primary source for Agentless architecture |
| 2 | https://arxiv.org/abs/2407.01489 | Agentless paper abstract | 1 | Yes |
| 3 | https://github.com/OpenAutoCoder/Agentless | Agentless GitHub repo | 1 | Partial — README lacks prompt details |
| 4 | https://arxiv.org/abs/2405.15793 | SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering | 1 | Yes — primary source for SWE-agent ACI |
| 5 | https://swe-agent.com/latest/background/architecture/ | SWE-agent architecture docs | 1 | Yes |
| 6 | https://arxiv.org/html/2406.11638v1 | MASAI: Modular Architecture for Software-engineering AI Agents | 1 | Yes — primary source for MASAI sub-agent breakdown |
| 7 | https://github.com/aorwall/moatless-tools | Moatless Tools GitHub repo | 1 | Partial — README light on FSM details |
| 8 | https://arxiv.org/html/2410.20285v1 | SWE-Search: Enhancing Software Agents with Monte Carlo Tree Search | 1 | Yes — covers SWE-Search/Moatless MCTS |
| 9 | https://arxiv.org/html/2511.03690v1 | The OpenHands Software Agent SDK | 1 | Yes — confirms no pre-loop planning phase |
| 10 | https://arxiv.org/abs/2407.16741 | OpenHands: An Open Platform for AI Software Developers | 1 | Yes |
| 11 | https://arxiv.org/html/2506.17208v2 | Dissecting the SWE-Bench Leaderboards: Profiling Submitters and Architectures | 1 | Yes — taxonomy of architectural patterns |
| 12 | https://github.com/SWE-agent/mini-swe-agent | mini-swe-agent GitHub | 1 | Partial — confirms no planning phase, bash-only |
| 13 | https://www.swebench.com/ | SWE-bench Leaderboards | 2 | Yes — current standings |

## Evaluation

**Confidence**: High

**Satisfactorily Explored**: yes

**Reasoning**: The four requested systems (Agentless, SWE-agent, Moatless Tools, OpenHands/CodeAct) are all well-documented in arXiv papers that were accessible as HTML. The key architectural facts — Agentless's three-step localization pipeline, SWE-agent's ACI-based emergent localization, MASAI's dedicated localizer sub-agent, Moatless's FSM with Plan state, OpenHands's pure action loop — are reliably sourced from primary papers. The main gap is that exact verbatim prompts for Agentless's localization steps are not reproduced in the paper (they're in the source code), and commercial 2025 top-agent architectures are not disclosed. The cross-cutting taxonomy from arXiv 2506.17208 provides a useful framing for the parent question.
