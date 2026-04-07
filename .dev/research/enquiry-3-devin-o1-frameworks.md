# Enquiry 3: Devin, o1/o3, and Framework Decomposition Patterns

## Key Findings (JSON)

```json
{
  "confidence": "medium",
  "findings": [
    {
      "claim": "Devin uses an explicit upfront planning phase as a distinct step before autonomous execution. In Devin 2.0, this is called Interactive Planning: Devin proactively researches the codebase, generates a step-by-step plan, and shows it to the user for modification before execution begins. Internally, the plan is a step-by-step list; the exact representation (markdown, JSON) is not publicly documented.",
      "source_url": "https://cognition.ai/blog/devin-2",
      "source_tier": 2
    },
    {
      "claim": "Devin handles clear upfront scoping well but struggles with mid-task requirement changes. Their 2025 performance review explicitly states it performs worse when given additional instructions after starting. This means their replanning is limited — the plan-execute split is one-directional by design, not a continuous loop.",
      "source_url": "https://cognition.ai/blog/devin-annual-performance-review-2025",
      "source_tier": 1
    },
    {
      "claim": "o1/o3 extended chain-of-thought operates entirely within a single API call as private reasoning tokens. It is not the same as a separate planning phase: it cannot be inspected or modified between generation and execution, and the model does not commit to a persistent plan structure. For multi-stage agent pipelines, a separate planning call is recommended when the plan needs to be inspected, modified, or reused.",
      "source_url": "https://platform.claude.com/docs/en/docs/build-with-claude/extended-thinking",
      "source_tier": 1
    },
    {
      "claim": "Anthropic's interleaved thinking (Claude Sonnet 4.6+) enables thinking blocks between tool calls within a single assistant turn, making it closer to dynamic mid-execution replanning than to upfront planning. It allows reasoning about each tool result before deciding on the next action. This addresses the core limitation of a one-shot planning call for adaptive tasks.",
      "source_url": "https://grokipedia.com/page/Interleaved_thinking_Claude_AI",
      "source_tier": 2
    },
    {
      "claim": "LangChain/LangGraph's Plan-and-Execute pattern uses a dedicated LLM call to generate a multi-step plan upfront. The plan is a list of natural language steps. A separate executor then handles each step, optionally using a smaller/cheaper model. After execution, a re-planning prompt assesses results and can generate follow-up plans. This is explicitly contrasted with ReAct, which calls the LLM for each tool invocation.",
      "source_url": "https://blog.langchain.com/planning-agents/",
      "source_tier": 1
    },
    {
      "claim": "LangGraph supports both plan-and-execute and ReAct via graph nodes. The preferred production pattern by 2025 is a layered multi-agent system where a planner node (large model) and executor node (lighter model) are separate graph nodes. Scatter-gather and pipeline parallelism are additional decomposition patterns for multi-agent workflows.",
      "source_url": "https://latenode.com/blog/langgraph-ai-framework-2025-complete-architecture-guide-multi-agent-orchestration-analysis",
      "source_tier": 2
    },
    {
      "claim": "LlamaIndex's Sub Question Query Engine decomposes a complex query into sub-questions via an LLM call, routes each sub-question to the relevant tool/data source, and synthesizes responses. For agents, LlamaIndex provides FunctionAgent (for function-calling LLMs) and ReActAgent, plus event-driven Workflows. They do not mandate a separate pre-execution planning call; planning is embedded in the ReAct loop or the Sub Question engine depending on the use case.",
      "source_url": "https://developers.llamaindex.ai/python/examples/query_engine/sub_question_query_engine/",
      "source_tier": 1
    },
    {
      "claim": "AutoGPT uses a TaskManagerLLM that takes the user objective and generates up to 7 prioritized tasks with dependency links before any execution begins. Tasks are stored in a queue; the executor picks the first task with all dependencies complete. This is architecturally equivalent to plan-and-execute with a separate planning LLM.",
      "source_url": "https://github.com/Significant-Gravitas/AutoGPT/issues/3593",
      "source_tier": 2
    },
    {
      "claim": "Pre-Act (2025 paper) shows that generating a multi-step plan before action execution improves action recall by 70% over ReAct on out-of-domain datasets, and fine-tuned Pre-Act achieves 69.5% higher action accuracy and 28% better goal completion than GPT-4 with ReAct. The gains are largest when earlier steps produce unexpected outcomes, where dynamic plan revision is needed.",
      "source_url": "https://arxiv.org/html/2505.09970v2",
      "source_tier": 1
    },
    {
      "claim": "Plan-and-Act (2025 paper) demonstrates that separating high-level planning from low-level execution allows each tier to specialize: the Planner maintains strategic coherence without execution distractions, and the Executor grounds abstract steps into concrete actions. Even with an untrained executor, a good plan achieves 44.24% accuracy vs. 9.85% baseline. Dynamic replanning (adapting the plan based on observed state) added 10.31 percentage points on WebArena-Lite.",
      "source_url": "https://arxiv.org/html/2503.09572v3",
      "source_tier": 1
    },
    {
      "claim": "Empirically measured overhead of adding a separate planning call: approximately 50% more API calls (3-5 to 5-8) and 50% more cost ($0.06-0.09 to $0.09-0.14 per task), but ~7 percentage point accuracy improvement on complex tasks. For simple single-objective tasks, ReAct without a separate planning call is faster and cheaper.",
      "source_url": "https://dev.to/jamesli/react-vs-plan-and-execute-a-practical-comparison-of-llm-agent-patterns-4gh9",
      "source_tier": 2
    }
  ],
  "gaps": [
    "Devin's internal plan representation format (markdown list, JSON, structured schema) is not publicly documented — Cognition has not published architectural papers.",
    "How Devin detects when mid-task replanning is needed (if at all) is undocumented. The 2025 review implies it largely does not replan, shifting that responsibility to the user.",
    "o1/o3's extended thinking token budgets vs. separate planning call tradeoffs are not benchmarked in any published Anthropic or OpenAI study specifically for agentic multi-step tasks.",
    "LlamaIndex's exact mechanism for Sub Question decomposition (which LLM call, which prompt template) is not exposed in their public documentation — requires source code inspection.",
    "No published study directly compares interleaved thinking (Anthropic) with a dedicated plan-and-execute setup on the same benchmark."
  ]
}
```

## Findings (prose)

### Devin: Explicit Plan-Execute Split with Limited Replanning

Devin is the clearest example of a hard plan-vs-execute split among the systems surveyed. When a session starts, Devin researches the codebase, generates a step-by-step plan (presented as a human-readable list), and shows it to the user before any code is written. In Devin 2.0, this became the "Interactive Planning" feature: users can modify the plan before autonomous execution proceeds. Cognition does not publish internal architecture details, so the exact plan representation (whether it is markdown, a JSON array, or some structured schema maintained across tool calls) is unknown. What is documented behaviorally is that Devin's plan is relatively static once execution begins. Cognition's own 2025 performance review acknowledges the limitation: Devin handles clear upfront scoping well but performs *worse* when given additional mid-task instructions. This suggests the plan is consumed as a linear sequence rather than re-evaluated against a live environment model. The replanning responsibility has effectively been shifted to the human user — they are expected to scope tasks precisely before handing them off.

### o1/o3 Extended Chain-of-Thought: Not a Substitute for a Separate Planning Call

OpenAI's o1 and o3 models use a private chain-of-thought (extended thinking tokens) that runs entirely within a single API call before the visible response is generated. This is structurally different from a separate planning phase: the thinking tokens are not exposed to the developer mid-generation, cannot be modified or validated before execution proceeds, and do not produce a persistent artifact that can be reused across calls. The thinking happens in one pass and then the model acts. For agent pipelines, this means o1/o3 extended thinking is best understood as *better single-turn reasoning*, not as a replacement for an explicit multi-call plan-then-execute architecture. Anthropic's interleaved thinking for Claude (available in Sonnet 4.6+) is architecturally closer to dynamic planning: thinking blocks are emitted between tool calls within a single assistant turn, allowing the model to reason about each tool result before deciding the next step. This is still not a separate planning call — it is adaptive in-loop reasoning. The Anthropic documentation recommends separate planning calls specifically when the plan needs to be inspected by the developer, modified before execution, or cost-efficiently reused across multiple runs.

### LangGraph: Plan-and-Execute as First-Class Architecture

LangChain published a dedicated "Planning Agents" post describing their plan-and-execute pattern as a distinct alternative to ReAct. In this pattern, a Planner node (typically a large, capable model) is called once to generate a multi-step plan as a natural language list. An Executor node (optionally a smaller, cheaper model or a simpler ReAct sub-agent) then handles each plan step without consulting the Planner between steps. After execution, a re-planning prompt evaluates results and can generate additional plan steps if needed. By 2025, LangGraph's recommended production architecture for complex tasks is a graph of specialized nodes: planner, executor(s), evaluator — with scatter-gather for parallel subtasks and explicit re-planning edges. This is markedly more structured than picobot's current approach of embedding all reasoning in a single ReAct loop with no upfront planning phase.

### LlamaIndex: Decomposition via Sub-Question Engine or Agent Tools

LlamaIndex takes a more modular, use-case-driven approach. For retrieval-heavy tasks, the Sub Question Query Engine uses an LLM call to decompose a complex query into targeted sub-questions, each routed to a specific data source or tool, with responses synthesized afterward. This is decomposition-via-rewriting rather than plan-and-execute. For agentic workflows, LlamaIndex provides FunctionAgent (which uses native function-calling to implicitly plan tool use) and ReActAgent (which embeds planning in the ReAct loop via chain-of-thought). Their newer AgentWorkflow is event-driven and graph-based, similar to LangGraph. Crucially, LlamaIndex does not mandate a separate pre-execution planning call for their agents — planning is either embedded in tool selection (FunctionAgent) or chain-of-thought (ReActAgent). A separate planning step is only present when the developer explicitly composes a planner node into the workflow graph.

### When Separate Planning Calls Are Better Than Longer CoT

The academic evidence is now fairly consistent: a separate planning phase outperforms embedded ReAct planning for complex multi-step tasks, with 70% better action recall (Pre-Act paper, 2025) and ~7 percentage point accuracy improvement measured empirically. The tradeoffs are well-characterized. Separate planning is superior when: (a) tasks have many steps with dependencies that benefit from global ordering before any execution; (b) a smaller/cheaper model can execute individual steps while only the planner needs a frontier model; (c) the plan can be validated or shown to a user before high-cost execution; (d) tasks are predictable enough that upfront enumeration is feasible. Embedded ReAct is superior when: (a) tasks are short or single-objective; (b) the environment is highly dynamic and each observation meaningfully changes what the next action should be; (c) replanning overhead exceeds the cost of reactive adjustment. Interleaved thinking (Anthropic) offers a middle path — it adds reasoning between tool calls without the overhead of a separate API call — but does not provide the human-inspectable plan artifact that makes plan-and-execute valuable for long-horizon or delegated tasks.

### Implications for Picobot

Picobot currently runs a pure ReAct loop (`loop.py`) with no distinct planning phase. The evidence from Devin, LangGraph, Pre-Act, and Plan-and-Act suggests that for sufficiently complex tasks (multi-file refactors, multi-phase implementations), a pre-execution interpretation phase would improve task completion accuracy and reduce wasted tool calls. The clearest benefit would be for tasks that arrive with ambiguous scope — where a planning pass could surface clarifying questions, identify required files, and produce a step list that can be validated before expensive execution begins. The cost is approximately 50% more LLM calls for the planning step. The Devin lesson is also important as a risk: if the plan is static and replanning is not supported mid-execution, the system shifts complexity onto the human to scope tasks precisely upfront.

## Sources

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://cognition.ai/blog/devin-2 | Cognition \| Devin 2.0 | 2 | Yes — describes Interactive Planning feature |
| 2 | https://cognition.ai/blog/devin-annual-performance-review-2025 | Cognition \| Devin's 2025 Performance Review | 1 | Yes — reveals planning limitations and mid-task replanning failure |
| 3 | https://blog.langchain.com/planning-agents/ | Plan-and-Execute Agents — LangChain Blog | 1 | Yes — primary source for LangGraph plan-and-execute pattern |
| 4 | https://platform.claude.com/docs/en/docs/build-with-claude/extended-thinking | Building with extended thinking — Anthropic | 1 | Yes — when separate planning calls vs. extended thinking |
| 5 | https://grokipedia.com/page/Interleaved_thinking_Claude_AI | Interleaved thinking (Claude AI) — Grokipedia | 2 | Yes — explains how interleaved thinking works in tool use |
| 6 | https://arxiv.org/html/2505.09970v2 | Pre-Act: Multi-Step Planning and Reasoning Improves Acting in LLM Agents | 1 | Yes — 70% action recall improvement over ReAct |
| 7 | https://arxiv.org/html/2503.09572v3 | Plan-and-Act: Improving Planning of Agents for Long-Horizon Tasks | 1 | Yes — structured plan representation, dynamic replanning +10% |
| 8 | https://dev.to/jamesli/react-vs-plan-and-execute-a-practical-comparison-of-llm-agent-patterns-4gh9 | ReAct vs Plan-and-Execute: A Practical Comparison | 2 | Yes — empirical cost/accuracy tradeoffs |
| 9 | https://developers.llamaindex.ai/python/examples/query_engine/sub_question_query_engine/ | Sub Question Query Engine \| LlamaIndex | 1 | Partial — shows what the engine does but not implementation details |
| 10 | https://developers.llamaindex.ai/python/framework/optimizing/agentic_strategies/agentic_strategies/ | Agentic strategies \| LlamaIndex | 1 | Partial — confirms modular approach, no mandatory planning call |
| 11 | https://www.wollenlabs.com/blog-posts/navigating-modern-llm-agent-architectures-multi-agents-plan-and-execute-rewoo-tree-of-thoughts-and-react | Navigating Modern LLM Agent Architectures | 2 | Yes — clear comparison table of ReWOO vs ReAct tradeoffs |
| 12 | https://www.analyticsvidhya.com/blog/2024/11/agentic-ai-planning-pattern/ | What is Agentic AI Planning Pattern? | 2 | Yes — decomposition-first vs interleaved patterns |
| 13 | https://www.decodingai.com/p/ai-agents-planning | Writing AI Agents From Scratch: Planning Is The Key | 2 | Yes — ReAct limitations and plan-and-execute advantages |
| 14 | https://github.com/Significant-Gravitas/AutoGPT/issues/3593 | Separation of execution and planning into different agents — AutoGPT GitHub | 2 | Yes — AutoGPT's TaskManagerLLM architecture description |
| 15 | https://cognition.ai/blog/swe-bench-technical-report | Cognition \| SWE-bench technical report | 1 | Partial — confirms iterative execution but no plan format details |
| 16 | https://latenode.com/blog/langgraph-ai-framework-2025-complete-architecture-guide-multi-agent-orchestration-analysis | LangGraph AI Framework 2025: Complete Architecture Guide | 2 | Yes — multi-agent node patterns in LangGraph |

## Evaluation

**Confidence**: Medium

**Satisfactorily Explored**: partially

**Reasoning**: The research surfaced strong evidence for the LangGraph, LlamaIndex, and academic (Pre-Act, Plan-and-Act) angles. The o1/o3 vs. separate planning call question is answered well from Anthropic's interleaved thinking documentation, but OpenAI has not published equivalent architectural guidance. The Devin gap is significant: Cognition does not publish internal architecture papers, so the plan representation format and replanning mechanism are inferred from product announcements and behavioral reports rather than technical documentation. The core question — whether picobot should add a pre-execution planning phase — is well-supported: the evidence uniformly favors it for complex multi-step tasks, with the Devin experience providing a concrete lesson about the risk of overly static planning (shifts replanning burden to the user).
