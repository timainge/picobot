# Line of Enquiry 6: Agent loop architectures compared

## JSON Findings

```json
{
  "sub_question": "Agent loop architectures compared: ReAct vs plan-and-execute vs iterative refinement — what loop structures do top agents use and how do they handle error recovery and self-correction?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "finding": "The dominant loop pattern across top coding agents is a simple ReAct-style loop: think -> act -> observe -> repeat. Claude Code, Cursor, SWE-agent, and OpenHands all use variations of this pattern. The key insight, widely noted, is the 'unreasonable effectiveness' of putting an LLM in a tool-calling loop.",
      "sources": ["https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/", "https://news.ycombinator.com/item?id=43998472", "https://arxiv.org/pdf/2405.15793"],
      "confidence": "high"
    },
    {
      "finding": "Plan-and-execute architectures separate planning from execution: a planner LLM creates a full strategy, then cheaper/smaller models execute each step. This reduces per-step LLM costs and enables strategic replanning. However, most top coding agents (Claude Code, SWE-agent, Cursor) favor inline incremental reasoning over upfront planning, with planning emerging via TODO lists or scratchpads rather than a formal planning phase.",
      "sources": ["https://blog.langchain.com/planning-agents/", "https://byaiteam.com/blog/2025/12/09/ai-agent-planning-react-vs-plan-and-execute-for-reliability/", "https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/"],
      "confidence": "high"
    },
    {
      "finding": "Iterative edit-test-fix loops are the core pattern for coding agents specifically. Agents write code, run linters/tests, receive error output, and retry. SWE-agent's linter integration (rejecting syntactically invalid edits and showing error context) improved resolution rates from 15.0% to 18.0%. Cursor caps lint-fix retries at 3 iterations to prevent infinite loops.",
      "sources": ["https://arxiv.org/pdf/2405.15793", "https://blog.sshh.io/p/how-cursor-ai-ide-works", "https://addyosmani.com/blog/self-improving-agents/"],
      "confidence": "high"
    },
    {
      "finding": "Error recovery mechanisms vary but share common patterns: (1) SWE-agent rejects invalid edits and shows linter output, omitting all but the first error message from history on retries; (2) Cursor separates semantic diff generation from application, using a cheaper model for the apply step with a 'reapply' fallback to a more expensive model; (3) Claude Code uses a compressor at ~92% context usage to summarize and preserve critical info; (4) OpenHands uses event-sourced state for deterministic replay and fault recovery.",
      "sources": ["https://arxiv.org/pdf/2405.15793", "https://blog.sshh.io/p/how-cursor-ai-ide-works", "https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/", "https://arxiv.org/html/2511.03690v1"],
      "confidence": "high"
    },
    {
      "finding": "Loop stuck detection and termination rely on external enforcement rather than agent self-awareness. Common mechanisms include: max iteration limits (hard caps, e.g. 25 turns), repetition detection (identical actions 3+ times), token/time budgets, and semantic completion checks. Claude Code terminates when the model produces text without tool calls. MemGPT used a 'request_heartbeat' flag where agents terminate by default unless they explicitly request continuation.",
      "sources": ["https://www.fixbrokenaiapps.com/blog/ai-agents-infinite-loops", "https://www.letta.com/blog/letta-v1-agent", "https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/"],
      "confidence": "high"
    },
    {
      "finding": "The 'think' tool (explicit scratchpad) significantly improves agent performance in complex multi-step tasks. Anthropic's testing showed a 54% relative improvement on tau-Bench airline tasks and a 1.6% average gain on SWE-Bench. The think tool operates during response generation (unlike extended thinking which occurs before), allowing agents to pause and reason about tool results mid-loop.",
      "sources": ["https://www.anthropic.com/engineering/claude-think-tool"],
      "confidence": "high"
    },
    {
      "finding": "The Agentless approach challenges the assumption that complex agent loops are necessary. Its simple three-phase pipeline (localize -> repair -> validate) achieved 32.00% on SWE-bench Lite at $0.34/issue vs $3.34 for some agent approaches. This suggests that structured non-agentic pipelines can match or exceed agent-based approaches for well-scoped tasks, questioning whether loop complexity is always beneficial.",
      "sources": ["https://arxiv.org/abs/2407.01489", "https://lingming.cs.illinois.edu/publications/fse2025.pdf"],
      "confidence": "high"
    },
    {
      "finding": "Token budget management is a critical loop concern. Aider uses AST-based repo maps to achieve ~98% token reduction vs full codebase dumps, prioritizing structure/signatures over raw code. Claude Code's compressor activates at ~92% context window. Aider allows configurable thinking token budgets. The general pattern is hierarchical context allocation: system instructions > repo structure > relevant files > chat history.",
      "sources": ["https://simranchawla.com/understanding-ai-coding-agents-through-aiders-architecture/", "https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/", "https://aider.chat/docs/config/adv-model-settings.html"],
      "confidence": "high"
    },
    {
      "finding": "Modern architectures increasingly combine patterns. Cursor uses recursive planners that spawn sub-planners and workers on isolated repo copies. Claude Code supports sub-agent spawning with depth limits. The trend is toward hybrid architectures: high-level planning with local ReAct loops for execution, where planners maintain ownership while workers execute in isolation and hand back results.",
      "sources": ["https://blog.sshh.io/p/how-cursor-ai-ide-works", "https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/", "https://servicesground.com/blog/agentic-reasoning-patterns/"],
      "confidence": "medium"
    }
  ],
  "gaps": [
    "Detailed internal architecture of Cursor's new multi-agent system (BugBot, Background Agents) is not fully public",
    "Quantitative comparisons of loop architectures on identical benchmarks are scarce -- most agents are tested on different benchmark versions",
    "Limited public information on how commercial agents (Copilot Workspace, Devin) structure their internal loops",
    "The optimal number of retry iterations before backtracking vs abandoning is not well-studied empirically"
  ]
}
```

## Findings (prose)

**The ReAct loop dominates.** Despite the variety of architectures proposed in research literature, the overwhelming pattern among top coding agents is a simple ReAct-style loop: the LLM reasons about the current state, selects and calls a tool, observes the result, and repeats until it either produces a final text response or hits a termination condition. Claude Code operates as a single-threaded master loop (`while(tool_call) -> execute -> feed results -> repeat`) that terminates when the model responds with plain text (https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/). SWE-agent uses an analogous `{thought, command}` loop (https://arxiv.org/pdf/2405.15793). OpenHands structures this as an event stream of action-observation pairs fed to the LLM at each step (https://arxiv.org/html/2511.03690v1). The widespread success of this pattern has been described as the "unreasonable effectiveness" of putting an LLM in a tool-calling loop.

**Plan-and-execute exists but is rarely the primary pattern for coding agents.** While LangChain popularized the plan-and-execute architecture -- where a planner LLM creates a full strategy and cheaper models execute steps -- most production coding agents favor inline incremental reasoning (https://blog.langchain.com/planning-agents/). Planning emerges organically through mechanisms like Claude Code's TodoWrite tool (structured JSON task lists injected as reminders), Cursor's recursive planners that spawn sub-planners, and Aider's upfront file identification before editing. The hybrid approach -- high-level planning with local adaptive ReAct loops -- appears to be converging as the dominant architecture for complex tasks (https://servicesground.com/blog/agentic-reasoning-patterns/).

**The edit-test-fix cycle is the distinguishing feature of coding agent loops.** Beyond generic ReAct, coding agents add a critical validation layer: after generating code changes, they run linters, type checkers, and tests, then feed errors back as observations. SWE-agent's linter integration is particularly well-studied: it automatically rejects syntactically invalid edits, shows error context to the agent, and improved resolution rates by 3 percentage points (https://arxiv.org/pdf/2405.15793). Cursor runs lint checks after every file write and feeds results back, but caps lint-fix retries at 3 iterations to prevent infinite correction loops (https://blog.sshh.io/p/how-cursor-ai-ide-works). The InfCode system takes this further with adversarial multi-agent refinement where test generators and code generators iteratively challenge each other (https://arxiv.org/html/2511.16004v1).

**Error recovery strategies diverge significantly across agents.** SWE-agent omits all but the first error message from history on retries, preventing context pollution from repeated failures. Cursor separates semantic diff generation (by the main LLM) from application (by a cheaper model), with a `reapply` tool that upgrades to a more expensive model when the standard apply fails. Claude Code uses a context compressor that activates at approximately 92% of context window capacity, summarizing conversations while preserving critical information in CLAUDE.md project memory (https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/). OpenHands uses event-sourced state enabling deterministic replay and session recovery as a production-grade fault tolerance mechanism (https://arxiv.org/html/2511.03690v1). A common finding is that self-correction through simple retry can amplify failures rather than resolve them -- structured error categorization (transient vs. invalid input vs. fatal) with different handling per category is more effective.

**Loop termination is best handled externally, not by the agent itself.** Agents are unreliable at detecting when they are stuck. Effective termination mechanisms include hard iteration caps (25 turns is a common recommendation), sliding-window repetition detection (flagging identical action sequences), token/time budget exhaustion, and independent semantic completion checks (https://www.fixbrokenaiapps.com/blog/ai-agents-infinite-loops). MemGPT introduced an elegant approach where agents terminate by default and must explicitly request continuation via a `request_heartbeat` flag, inverting the typical "continue by default" pattern (https://www.letta.com/blog/letta-v1-agent). Claude Code's natural termination -- the model simply stops calling tools -- works because the model is trained to recognize task completion, but external guardrails remain necessary as a safety net.

**The "think" tool and scratchpad mechanisms materially improve loop performance.** Anthropic's dedicated think tool, which provides a non-destructive scratchpad during response generation, showed a 54% relative improvement on tau-Bench airline domain tasks and contributed to SWE-Bench improvements (https://www.anthropic.com/engineering/claude-think-tool). This is distinct from extended thinking (which occurs before generation): the think tool lets agents pause mid-loop to reason about discovered information before taking the next action. This is especially valuable in "policy-heavy environments" and complex multi-step workflows where the agent must reconcile tool outputs with task requirements.

**Token budget management shapes loop behavior fundamentally.** Aider's AST-based repository map achieves roughly 98% token reduction compared to dumping entire codebases, enabling more iterations within the same budget by prioritizing method signatures and structure over implementation details (https://simranchawla.com/understanding-ai-coding-agents-through-aiders-architecture/). The general allocation hierarchy across agents is: system instructions and repo structure first, then relevant file contents, then chat history last. When budgets are exhausted, agents either compress context (Claude Code), truncate history, or terminate the loop -- making budget management an implicit loop termination mechanism.

**The Agentless counterpoint deserves attention.** The Agentless approach (localize -> repair -> validate, with no agent loop at all) achieved competitive SWE-bench results at roughly 10x lower cost than agent-based approaches (https://arxiv.org/abs/2407.01489). This challenges the assumption that increasingly sophisticated loop architectures are always necessary and suggests that for well-scoped tasks, structured pipelines may be more efficient than open-ended agent loops. The implication for agent design is that loop complexity should be proportional to task ambiguity -- simple tasks benefit from deterministic pipelines while genuinely open-ended problems require adaptive agent loops.

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/ | Claude Code: Behind-the-scenes of the master agent loop | Tier 2 - Technical blog | Yes |
| 2 | https://simranchawla.com/understanding-ai-coding-agents-through-aiders-architecture/ | Understanding AI Coding Agents Through Aider's Architecture | Tier 2 - Technical blog | Yes |
| 3 | https://blog.sshh.io/p/how-cursor-ai-ide-works | How Cursor (AI IDE) Works | Tier 2 - Technical blog | Yes |
| 4 | https://www.letta.com/blog/letta-v1-agent | Rearchitecting Letta's Agent Loop: Lessons from ReAct, MemGPT, & Claude Code | Tier 2 - Technical blog | Yes |
| 5 | https://www.fixbrokenaiapps.com/blog/ai-agents-infinite-loops | Why AI Agents Get Stuck in Loops, and How to Prevent It | Tier 2 - Technical blog | Yes |
| 6 | https://addyosmani.com/blog/self-improving-agents/ | Self-Improving Coding Agents | Tier 2 - Technical blog | Yes |
| 7 | https://www.anthropic.com/engineering/claude-think-tool | The "think" tool: Enabling Claude to stop and think | Tier 1 - Primary source | Yes |
| 8 | https://arxiv.org/pdf/2405.15793 | SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering | Tier 1 - Research paper (NeurIPS 2024) | Yes |
| 9 | https://arxiv.org/html/2511.03690v1 | The OpenHands Software Agent SDK | Tier 1 - Research paper | Yes |
| 10 | https://arxiv.org/abs/2407.01489 | Agentless: Demystifying LLM-based Software Engineering Agents | Tier 1 - Research paper (FSE 2025) | Yes |
| 11 | https://blog.langchain.com/planning-agents/ | Plan-and-Execute Agents | Tier 2 - Framework vendor blog | Yes |
| 12 | https://arxiv.org/html/2511.16004v1 | InfCode: Adversarial Iterative Refinement of Tests and Patches | Tier 1 - Research paper | Moderate |
| 13 | https://servicesground.com/blog/agentic-reasoning-patterns/ | Agentic Reasoning Patterns: 5 Powerful Frameworks | Tier 3 - Aggregator blog | Moderate |
| 14 | https://byaiteam.com/blog/2025/12/09/ai-agent-planning-react-vs-plan-and-execute-for-reliability/ | AI Agent Planning: ReAct vs Plan and Execute for Reliability | Tier 3 - Blog | Moderate |
| 15 | https://aider.chat/docs/config/adv-model-settings.html | Aider: Advanced model settings | Tier 1 - Primary documentation | Moderate |
| 16 | https://news.ycombinator.com/item?id=43998472 | The unreasonable effectiveness of an LLM agent loop with tool use | Tier 3 - HN discussion | Moderate |
| 17 | https://lingming.cs.illinois.edu/publications/fse2025.pdf | Demystifying LLM-Based Software Engineering Agents (FSE 2025) | Tier 1 - Research paper | Moderate |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://blog.promptlayer.com/claude-code-behind-the-scenes-of-the-master-agent-loop/ | Claude Code master agent loop | Detailed reverse-engineering of Claude Code's single-threaded loop, TodoWrite planning, compressor, sub-agent architecture |
| 2 | https://arxiv.org/pdf/2405.15793 | SWE-agent paper | Linter integration impact (+3% resolution), thought-command loop, error message handling on retries |
| 3 | https://blog.sshh.io/p/how-cursor-ai-ide-works | How Cursor works | Semantic diff + cheap apply model, lint feedback loop, 3-iteration retry cap, reapply fallback |
| 4 | https://arxiv.org/html/2511.03690v1 | OpenHands SDK paper | Event-stream architecture, event-sourced state, deterministic replay, stateless agent design |
| 5 | https://www.anthropic.com/engineering/claude-think-tool | Claude think tool | 54% improvement on tau-Bench, distinction from extended thinking, scratchpad during generation |
| 6 | https://arxiv.org/abs/2407.01489 | Agentless paper | Three-phase non-agent pipeline matching agent performance at 10x lower cost |
| 7 | https://simranchawla.com/understanding-ai-coding-agents-through-aiders-architecture/ | Aider architecture | AST-based repo maps, 98% token reduction, hierarchical context allocation |
| 8 | https://www.letta.com/blog/letta-v1-agent | Letta/MemGPT agent loop | request_heartbeat termination pattern, evolution from MemGPT to modern patterns |
| 9 | https://www.fixbrokenaiapps.com/blog/ai-agents-infinite-loops | AI agent infinite loops | External enforcement mechanisms, stuck detection, termination best practices |
| 10 | https://blog.langchain.com/planning-agents/ | LangChain plan-and-execute | Plan-and-execute architecture definition, cost advantages of separated planning |
| 11 | https://addyosmani.com/blog/self-improving-agents/ | Self-improving agents | Edit-test-fix cycle, AGENTS.md knowledge persistence, multi-iteration improvement |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Multiple independent sources confirm the core findings across all major patterns (ReAct, plan-and-execute, iterative refinement). Research papers (SWE-agent, OpenHands, Agentless) provide empirical grounding, while detailed reverse-engineering analyses of Claude Code and Cursor provide implementation-level detail. The main gap is limited public information on proprietary systems like Devin and Copilot Workspace.

### Further Research Needed
- Quantitative head-to-head comparisons of loop architectures on identical benchmarks under controlled conditions
- Internal architectures of Devin, Copilot Workspace, and other closed-source agents
- Empirical study of optimal retry/backtrack thresholds before abandoning an approach
- Impact of model-native agentic training (e.g., Claude's tool-use training) on loop architecture requirements
