# Line of Enquiry 1: OpenHands agent architecture

## JSON Findings

```json
{
  "sub_question": "OpenHands (formerly OpenDevin): How does its agent loop work, what goes into its system prompts, and what architectural patterns enable multi-file task completion?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "OpenHands uses a CodeAct action space where the agent emits executable Python code and bash commands instead of JSON-structured actions, achieving up to 20% higher success rates and 30% fewer steps than JSON-based alternatives.",
      "source_url": "https://arxiv.org/html/2402.01030v4",
      "source_tier": 1,
      "quote": "CodeAct outperforms widely used alternatives with up to 20% higher success rate... code actions require 30% fewer steps than JSON"
    },
    {
      "claim": "The agent loop follows a step-function pattern: each iteration the agent reads a State object (containing a chronological event stream of actions and observations), calls the LLM, parses the response into an action, executes it in a sandboxed runtime, and appends the observation back to the event stream.",
      "source_url": "https://arxiv.org/html/2407.16741v3",
      "source_tier": 1,
      "quote": "Each agent implements a step function that takes the current state as input and generates an appropriate action based on the agent's logic"
    },
    {
      "claim": "The sandbox runtime runs inside a Docker container with three execution backends: a bash shell for OS commands, a Jupyter IPython server for Python execution, and a Chromium browser via Playwright. A FastAPI server inside the container receives actions and returns observations.",
      "source_url": "https://arxiv.org/html/2407.16741v3",
      "source_tier": 1,
      "quote": "a securely isolated docker container sandbox, where all the actions from the event stream are executed"
    },
    {
      "claim": "The system prompt (Jinja2 template) defines the agent as 'OpenHands agent, a helpful AI assistant that can interact with a computer to solve tasks' and includes structured sections: ROLE, EFFICIENCY, FILE_SYSTEM_GUIDELINES, CODE_QUALITY, VERSION_CONTROL, PROBLEM_SOLVING_WORKFLOW (with EXPLORATION, ANALYSIS, IMPLEMENTATION, VERIFICATION phases), SECURITY, and TROUBLESHOOTING.",
      "source_url": "https://github.com/All-Hands-AI/OpenHands/blob/main/openhands/agenthub/codeact_agent/prompts/system_prompt.j2",
      "source_tier": 1,
      "quote": "You are OpenHands agent, a helpful AI assistant that can interact with a computer to solve tasks"
    },
    {
      "claim": "OpenHands uses AgentDelegateAction to enable multi-agent delegation, where a generalist CodeActAgent can delegate subtasks (e.g., web browsing) to specialized agents like BrowsingAgent. In V1, sub-agents run in parallel threads with independent conversation contexts but shared workspace and LLM config.",
      "source_url": "https://docs.openhands.dev/sdk/guides/agent-delegation",
      "source_tier": 1,
      "quote": "Sub-agents operate as independent conversations that inherit the parent's model configuration and workspace context"
    },
    {
      "claim": "A stuck detector monitors the event stream for five unproductive patterns: repeating action-observation cycles (4+ times), repeating action-error cycles (3+ times), agent monologue (3+ consecutive messages without user input), alternating action pairs (6+ cycles), and context window errors. It is enabled by default.",
      "source_url": "https://docs.openhands.dev/sdk/guides/agent-stuck-detector",
      "source_tier": 1,
      "quote": "The same action produces the same observation repeatedly (4+ times)"
    },
    {
      "claim": "The V1 SDK introduces a Condenser system for context window management that drops older events and replaces them with LLM-generated summaries (CondensationEvents), reducing API costs by up to 2x with no degradation in agent performance.",
      "source_url": "https://arxiv.org/html/2511.03690v1",
      "source_tier": 1,
      "quote": "LLMSummarizingCondenser has been shown to reduce API costs by up to 2x with no degradation in agent performance"
    },
    {
      "claim": "All state is event-sourced: an append-only EventLog stores immutable events, with ConversationState as the single source of truth. Sessions can be deterministically replayed by loading base_state.json and replaying events, enabling pause/resume and crash recovery.",
      "source_url": "https://arxiv.org/html/2511.03690v1",
      "source_tier": 1,
      "quote": "loading base_state.json and replaying events from the directory, with agents automatically detecting incomplete conversations and continuing from the last processed event"
    },
    {
      "claim": "Code actions enable self-debugging: when execution fails, Python error tracebacks serve as automated feedback that the agent uses to revise its approach in subsequent turns. The CodeActInstruct training dataset specifically preserves trajectories where the model initially errors but self-corrects.",
      "source_url": "https://arxiv.org/html/2402.01030v4",
      "source_tier": 1,
      "quote": "enables it to rectify errors autonomously through self-debugging in multi-turn interaction"
    },
    {
      "claim": "The V1 SDK introduces a security layer with SecurityAnalyzer (rates actions as LOW/MEDIUM/HIGH/UNKNOWN risk) and ConfirmationPolicy (determines if user approval is needed). Agents pause in WAITING_FOR_CONFIRMATION state for risky actions.",
      "source_url": "https://arxiv.org/html/2511.03690v1",
      "source_tier": 1,
      "quote": "a security_risk field to tool calls"
    }
  ],
  "gaps": [
    "Exact content of the full system prompt template (only section headings were accessible, not full text of each section)",
    "Detailed implementation of the V0 AgentController _step() function internals (budget checks, loop detection specifics)",
    "Quantitative data on multi-file task completion rates specifically (benchmarks report overall task success, not multi-file metrics)",
    "How the agent decides when to use bash vs IPython vs browser actions (action selection heuristics)"
  ]
}
```

## Findings (prose)

OpenHands (formerly OpenDevin) is built on the CodeAct paradigm, which represents a fundamental design choice: instead of having the LLM emit structured JSON actions, the agent generates executable Python code and bash commands directly [1]. This approach was validated in the CodeAct paper (ICML 2024), which demonstrated up to 20% higher success rates and 30% fewer steps compared to JSON-based action formats across 17 LLMs [1]. The key insight is that code natively supports control flow, data flow, and composition -- an agent can use for-loops to apply the same operation across multiple files, store intermediate results in variables, and import existing software packages, all within a single action. This composability is directly relevant to multi-file task completion: rather than issuing separate tool calls for each file operation, the agent can write a single code block that reads, modifies, and writes across an entire project.

The agent loop follows a step-function architecture. At each iteration, the agent receives a State object containing a chronological event stream of all past actions and observations [2]. The CodeActAgent constructs an LLM prompt from this history (system prompt + formatted action/observation pairs), calls the model, parses the response to identify the action type (CmdRunAction for bash, IPythonRunCellAction for Python, BrowseInteractiveAction for browser, or AgentFinishAction to complete), and returns the action [2]. The runtime executes the action inside a sandboxed Docker container equipped with three backends: a bash shell, a Jupyter IPython kernel, and a Chromium browser via Playwright [2]. A FastAPI server running inside the container receives action requests and returns structured observations, which are appended to the event stream for the next iteration.

The system prompt is a Jinja2 template that defines the agent as "OpenHands agent, a helpful AI assistant that can interact with a computer to solve tasks" [3]. It contains structured behavioral sections including ROLE (prioritizing quality over speed), EFFICIENCY (combining multiple operations into single commands), FILE_SYSTEM_GUIDELINES (prohibiting creation of multiple file versions, mandating direct modifications), CODE_QUALITY (exploring the codebase before making changes), VERSION_CONTROL (git workflows), and critically, a PROBLEM_SOLVING_WORKFLOW that structures tasks through EXPLORATION, ANALYSIS, IMPLEMENTATION, and VERIFICATION phases [3]. This structured workflow is a key architectural pattern for multi-file tasks -- it explicitly instructs the agent to understand context before making changes and to verify results afterward. The V1 SDK extends this with an AgentContext system and Skills (markdown-based prompt augmentations that can be always-active or conditionally activated via keyword matching) [5].

Error recovery operates at multiple levels. At the code level, Python tracebacks serve as natural feedback -- when an action fails, the error message is appended to the event stream and the agent can reason about what went wrong and revise its approach [1]. The CodeActInstruct training dataset specifically preserves trajectories where the model initially fails but self-corrects, reinforcing this capability [1]. At the system level, OpenHands implements a stuck detector that monitors five unproductive patterns: repeating the same action-observation pair (4+ times), repeating action-error cycles (3+ times), agent monologue without user input (3+ messages), alternating action pairs in a ping-pong pattern (6+ cycles), and context window errors [6]. When triggered, execution halts gracefully, and the agent can recover when receiving new user messages rather than crashing permanently [6].

For long-running tasks, the V1 SDK introduces a Condenser system that manages the context window by replacing older events with LLM-generated summaries (CondensationEvents), achieving up to 2x cost reduction with no performance degradation [5]. All state is event-sourced: an append-only EventLog maintains immutable events, and sessions can be deterministically replayed from disk for pause/resume and crash recovery [5]. This is essential for complex multi-file tasks that may span many iterations.

Multi-agent delegation enables task decomposition. The AgentDelegateAction allows a generalist CodeActAgent to spawn specialized sub-agents (like BrowsingAgent for web tasks) [2][7]. In the V1 SDK, sub-agents run in parallel threads with independent conversation contexts but shared workspace and LLM configuration [7]. The parent blocks until sub-agents complete, receiving a consolidated observation with all results (or per-agent error reports) [7]. This pattern allows complex tasks to be broken into independent subtasks that execute concurrently.

The security architecture adds a confirmation layer where a SecurityAnalyzer rates each tool call's risk level, and a ConfirmationPolicy can pause execution for user approval before high-risk actions proceed [5]. This is particularly relevant for multi-file tasks involving destructive operations like file deletion or git force-pushes.

Overall, OpenHands' effectiveness on multi-file tasks stems from the convergence of several patterns: (1) code as the action space enables natural composition across files, (2) the structured system prompt enforces an explore-then-implement workflow, (3) the event-sourced state with condensation supports long task horizons, (4) the stuck detector prevents wasted iterations, and (5) multi-agent delegation enables parallel subtask execution.

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://arxiv.org/html/2402.01030v4 | CodeAct: Executable Code Actions Elicit Better LLM Agents | 1 | Yes |
| 2 | https://arxiv.org/html/2407.16741v3 | OpenHands: An Open Platform for AI Software Developers as Generalist Agents (ICLR 2025) | 1 | Yes |
| 3 | https://github.com/All-Hands-AI/OpenHands/blob/main/openhands/agenthub/codeact_agent/prompts/system_prompt.j2 | CodeActAgent System Prompt Template | 1 | Yes |
| 4 | https://deepwiki.com/All-Hands-AI/OpenHands | DeepWiki: OpenHands Overview | 2 | Partially |
| 5 | https://arxiv.org/html/2511.03690v1 | The OpenHands Software Agent SDK paper | 1 | Yes |
| 6 | https://docs.openhands.dev/sdk/guides/agent-stuck-detector | Stuck Detector Documentation | 1 | Yes |
| 7 | https://docs.openhands.dev/sdk/guides/agent-delegation | Sub-Agent Delegation Documentation | 1 | Yes |
| 8 | https://deepwiki.com/All-Hands-AI/OpenHands/6-configuration-system | DeepWiki: Agent System V0 | 2 | Partially |
| 9 | https://www.emergentmind.com/topics/openhands-agent-framework | EmergentMind: OpenHands Agent Framework | 2 | Partially |
| 10 | https://openreview.net/pdf/95990590797cff8b93c33af989ecf4ac58bde9bb.pdf | OpenHands ICLR 2025 Camera-Ready | 1 | Not fetched (duplicate of [2]) |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://arxiv.org/html/2402.01030v4 | CodeAct paper (ICML 2024) | Code-as-action-space design, performance comparison vs JSON, self-debugging mechanism |
| 2 | https://arxiv.org/html/2407.16741v3 | OpenHands platform paper (ICLR 2025) | Agent loop architecture, event stream, sandbox runtime, multi-agent delegation |
| 3 | https://github.com/All-Hands-AI/OpenHands/blob/main/openhands/agenthub/codeact_agent/prompts/system_prompt.j2 | System prompt template | Structured prompt sections, behavioral guidelines, workflow phases |
| 5 | https://arxiv.org/html/2511.03690v1 | Software Agent SDK paper | V1 event-sourced architecture, condenser system, security layer, skills system |
| 6 | https://docs.openhands.dev/sdk/guides/agent-stuck-detector | Stuck detector docs | Five detection patterns, configuration, graceful recovery |
| 7 | https://docs.openhands.dev/sdk/guides/agent-delegation | Delegation docs | Sub-agent spawn/delegate pattern, parallel execution, result consolidation |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Multiple Tier 1 sources (two peer-reviewed papers, official documentation, and the actual source code) provide consistent and detailed information about the agent loop, system prompts, and architectural patterns. The CodeAct paper, OpenHands platform paper, and V1 SDK paper together cover the full system from action-space design through runtime architecture to production deployment patterns.

### Further Research Needed

- The full text of each system prompt section (the Jinja2 template was summarized but not fully rendered; reading the raw file from the repo would give exact wording)
- How the agent selects between bash, IPython, and browser action types in practice (the selection heuristic is embedded in LLM behavior, not explicitly documented)
- Detailed comparison of V0 AgentController vs V1 Conversation loop internals (V0 is being deprecated, so this may be less relevant going forward)
- Quantitative analysis of how the stuck detector and condenser interact during long multi-file tasks
