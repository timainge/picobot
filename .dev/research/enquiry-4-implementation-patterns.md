# Enquiry 4: Implementation Patterns for Pre-Execution Planning

## Key Findings (JSON)

```json
{
  "confidence": "high",
  "findings": [
    {
      "claim": "Structured single-call planning using JSON arrays of steps (with fields like task_description, required_tool, dependencies) is the dominant pattern in Plan-and-Execute architectures. Routine framework uses {step, name, description, tool, type} per node with branch support.",
      "source_url": "https://arxiv.org/html/2507.14447v1",
      "source_tier": 1
    },
    {
      "claim": "A separate planning call before tool execution dramatically improves success rates: Plan-and-Act achieves 57.58% vs 9.85% baseline on WebArena-Lite; Routine framework improves GPT-4o from 41.1% to 96.3% accuracy on enterprise tool-calling benchmarks.",
      "source_url": "https://arxiv.org/html/2503.09572v3",
      "source_tier": 1
    },
    {
      "claim": "Inline progressive planning (Pre-Act) — updating the plan after each tool observation rather than separating planning from execution — achieves strong results: 82% goal completion vs 32% for GPT-4 with standard ReAct on Almita dataset.",
      "source_url": "https://arxiv.org/html/2505.09970v2",
      "source_tier": 1
    },
    {
      "claim": "Plan persistence via file (TODO/SPEC.md re-read each iteration) is the standard pattern for long-horizon coding agents (Claude Code, OpenAI Codex). The Ralph Loop pattern explicitly externalizes plan state to files so fresh agent contexts can resume tasks.",
      "source_url": "https://www.alibabacloud.com/blog/from-react-to-ralph-loop-a-continuous-iteration-paradigm-for-ai-agents_602799",
      "source_tier": 2
    },
    {
      "claim": "Retrieval-Augmented Planning (RAP, 2024) integrates KB lookup into the planning phase itself: on-the-fly retrieval keys are generated from the current situation, top-k relevant past experiences are fetched, and these inform the plan before any tool execution begins.",
      "source_url": "https://arxiv.org/abs/2402.03610",
      "source_tier": 1
    },
    {
      "claim": "LATS (Language Agent Tree Search, ICML 2024) uses MCTS-style structured planning with six operations (select, expand, evaluate, simulate, backpropagate, reflect). Plan representation is a search tree; value functions score nodes; self-reflection text is accumulated per branch.",
      "source_url": "https://arxiv.org/abs/2310.04406",
      "source_tier": 1
    },
    {
      "claim": "Reflexion (NeurIPS 2023) stores verbal reflection text in an episodic memory buffer used at the start of each new trial. Plan representation is natural language; persistence is through an external text buffer, not JSON. The reflection text functions as the per-trial planning context.",
      "source_url": "https://arxiv.org/abs/2303.11366",
      "source_tier": 1
    },
    {
      "claim": "Voyager (2023) uses a three-component planning structure: automatic curriculum (GPT-4 proposes tasks), skill library (code indexed by embedding), and iterative prompting. The plan representation is executable code stored in a retrieval index rather than a JSON task list.",
      "source_url": "https://arxiv.org/abs/2305.16291",
      "source_tier": 1
    },
    {
      "claim": "Claude's extended thinking (interleaved-thinking-2025-05-14 API header) provides model-native inline planning: the model emits thinking blocks between tool calls without any application-level engineering. This is the most transparent form of inline planning but is opaque to the application.",
      "source_url": "https://platform.claude.com/docs/en/build-with-claude/extended-thinking",
      "source_tier": 1
    },
    {
      "claim": "Multi-call pipelines (separate task-ID → plan → risk → execute calls) increase cost and latency but enable specialized models per stage and cleaner auditing. Single-call planning with structured output reduces cost but requires a stronger model to produce reliable schemas.",
      "source_url": "https://arxiv.org/pdf/2509.08646",
      "source_tier": 1
    },
    {
      "claim": "ReWOO (a plan-and-execute variant) pre-generates a plan with variable references (E1, E2 ...) so downstream steps can use prior results without replanning. This eliminates the need for re-calling the planner on tool observation receipt.",
      "source_url": "https://blog.langchain.com/planning-agents/",
      "source_tier": 2
    }
  ],
  "gaps": [
    "No published ablation comparing single-call structured planning vs multi-call planning vs inline planning on the same benchmark with identical models.",
    "Sparse evidence on whether TODO.md-style plan files meaningfully help when the plan fits in context (picobot's context window is large enough to hold most plans inline).",
    "Retrieval-augmented planning literature focuses on embodied/robotics domains; applicability to text-only coding agents is inferred, not directly measured.",
    "No direct comparison of JSON-schema-constrained plan output vs natural-language plan output in terms of executor reliability given the same executor model."
  ]
}
```

## Findings (prose)

### 1. Structured single-call planning: schemas and prompts

The dominant pattern in deployed systems (2023–2025) is a single LLM call that produces a structured plan before any tool execution. LangChain's plan-and-execute agents, the Routine framework, and Plan-and-Act all use variants of this approach. The minimal viable schema is a JSON array of steps, where each step carries at minimum `task_description` and `required_tool`. Routine adds richer node metadata — `{step, name, description, tool, type}` — and supports branching via a `type: "branch"` node that generates conditional sub-steps labeled `x-n_i`. The prompt template for Routine's planning call takes a user-written procedure draft and instructs the model to "refine details and transform into a well-formatted natural language Routine," which is then passed as a block to the executor's system prompt alongside a variable memory dictionary. Plan-and-Act uses a hierarchical format with numbered steps and chain-of-thought reasoning per step, then a separate executor turn that translates the abstract step into a concrete, environment-specific action (e.g., `do(action="Type", argument="...", element="13")`). The empirical payoff is large: Plan-and-Act's full pipeline achieves 57.58% on WebArena-Lite vs 9.85% baseline; even with an untrained base executor it reaches 44.24%, demonstrating that planning quality has independent value. Routine similarly shows GPT-4o jumping from 41.1% to 96.3% on enterprise tool-calling benchmarks.

### 2. Multi-call pipeline vs single-call

The architectural tradeoff between a single planning call and a multi-call pipeline (separate calls for task interpretation, planning, risk assessment, and execution) has no definitive published answer from controlled ablations. In practice, multi-call pipelines are used when: (a) specialized or differently-sized models are assigned per stage (a smaller executor, a larger planner), (b) human-in-the-loop gates are needed between stages, or (c) the planning problem itself is complex enough to require iterative refinement. ReWOO mitigates the cost of multi-call by generating a complete plan with forward references (variable tokens E1, E2 …) in a single pass, so the executor never needs to call back to the planner on intermediate results. LLMCompiler goes further by streaming a DAG of tasks with explicit dependency edges, enabling parallel execution. The consensus from LangChain's comparative analysis is that single-call planning with variable references (ReWOO-style) is the best cost–capability tradeoff for most tasks; multi-call pipelines with separate risk assessment calls are reserved for high-stakes enterprise scenarios.

### 3. Inline planning vs separate call: does the first-iteration scratchpad work?

Pre-Act (arXiv 2505.09970, 2025) is the most direct evidence for inline progressive planning. Rather than a pre-execution planning call, Pre-Act generates a full n-step plan inline with the first action and updates it after each tool observation: `C_t = {(a₁,o₁), …, (aᵢ,oᵢ)}`. Results are strong — 82% goal completion on Almita vs 32% for standard ReAct — but the study fine-tuned the model specifically for this format rather than testing it zero-shot. The model-native analogue for Claude is extended thinking (interleaved-thinking-2025-05-14 API header), where the model emits opaque thinking blocks between tool calls. This provides inference-time planning without any application-layer engineering, but the content of thinking blocks is not accessible to the application for structured extraction or persistence. For picobot, which assembles its own system prompt and controls the loop, an application-layer first-iteration structured output (requiring the LLM to emit a JSON plan before any `<tool_call>` elements) gives the same benefit as inline planning while remaining auditable. The key practical difference: a separate call guarantees the plan is produced before any tool side-effects; an inline first-iteration approach risks the model emitting a tool call before the plan if the prompt constraint is imperfect.

### 4. Plan persistence: file (TODO.md) vs one-time prefix

Plan persistence via an external file (TODO.md, SPEC.md, PLAN.md) is the pattern used by all long-horizon coding agents: OpenAI Codex reads AGENTS.md before each task, Claude Code uses TODO.md, and the Ralph Loop pattern explicitly externalizes all plan state to files so context resets do not lose progress. The key advantage is fault tolerance across context boundaries: when the context window fills or an agent session is restarted, the file-based plan survives and can be injected into a fresh context. The disadvantage is overhead — every iteration must re-read the file (or it must be included in the system prompt). For picobot, which already injects TODO.md into the system prompt at every iteration, the infrastructure is already in place. A one-time prefix (plan injected once at the start of `process_direct()` and not persisted to disk) works for short sessions but is lost if the agent's context is truncated or if a sub-agent is spawned. The empirical recommendation from coding-agent practice is: write the plan to a file at the start of the session; inject it into the system prompt; update it as steps complete. This is functionally equivalent to picobot's existing TODO.md mechanism if that mechanism is populated by the planning phase.

### 5. Retrieval-augmented planning (RAP)

RAP (Kagaya et al., arXiv 2402.03610, 2024) establishes a formal architecture where retrieval of past experiences happens as a sub-step of planning, before tool execution. The mechanism: (1) the agent receives a task, (2) an on-the-fly retrieval key is generated from the current situation context, (3) top-k relevant past trajectories are fetched from a contextual memory store, (4) retrieved context is combined with the task description to generate the plan. The memory store uses selective windowing — only the most situation-relevant steps from past trajectories, not full histories — to keep the context window tight. ExRAP extends this to continual embodied agents in non-stationary environments. RaDA (ACL Findings 2024) applies a two-stage variant for web navigation: Retrieval-augmented Task Decomposition (RaD) decomposes tasks into subtasks using retrieved exemplars, then Retrieval-augmented Action Generation (RaA) iterates over the subtask trajectory with dynamically retrieved examples per action. For picobot, this suggests the planning phase should trigger a `search` tool call (or equivalent) to fetch relevant KB entries before emitting the plan, rather than relying solely on the KB README already in the system prompt. This is a meaningful change: the current system injects static KB summaries, while RAP-style planning generates a retrieval query specific to the incoming task.

## Sources

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://arxiv.org/html/2507.14447v1 | Routine: A Structural Planning Framework for LLM Agent System in Enterprise | 1 | High — concrete JSON schema, 96.3% result |
| 2 | https://arxiv.org/html/2503.09572v3 | Plan-and-Act: Improving Planning of Agents for Long-Horizon Tasks | 1 | High — planner/executor split, 57.58% result |
| 3 | https://arxiv.org/html/2505.09970v2 | Pre-Act: Multi-Step Planning and Reasoning Improves Acting in LLM Agents | 1 | High — inline progressive planning pattern |
| 4 | https://arxiv.org/abs/2402.03610 | RAP: Retrieval-Augmented Planning with Contextual Memory | 1 | High — defines RAP architecture and memory structure |
| 5 | https://arxiv.org/abs/2310.04406 | LATS: Language Agent Tree Search | 1 | Medium — relevant for tree-search plan representation |
| 6 | https://arxiv.org/abs/2303.11366 | Reflexion: Language Agents with Verbal Reinforcement Learning | 1 | Medium — episodic memory buffer as plan persistence |
| 7 | https://arxiv.org/abs/2305.16291 | Voyager: An Open-Ended Embodied Agent with Large Language Models | 1 | Medium — skill library as retrieval-indexed plan representation |
| 8 | https://blog.langchain.com/planning-agents/ | Plan-and-Execute Agents (LangChain blog) | 2 | High — ReWOO variable references, LLMCompiler DAG |
| 9 | https://platform.claude.com/docs/en/build-with-claude/extended-thinking | Building with Extended Thinking — Claude API Docs | 1 | Medium — interleaved thinking as inline planning |
| 10 | https://arxiv.org/pdf/2509.08646 | Architecting Resilient LLM Agents: Secure Plan-then-Execute | 1 | Medium — security/resilience framing of plan-then-execute |
| 11 | https://www.alibabacloud.com/blog/from-react-to-ralph-loop-a-continuous-iteration-paradigm-for-ai-agents_602799 | From ReAct to Ralph Loop (Alibaba Cloud) | 2 | High — Ralph Loop pattern for file-based plan persistence |
| 12 | https://aclanthology.org/2024.findings-acl.802.pdf | RaDA: Retrieval-augmented Web Agent Planning with LLMs | 1 | High — two-stage retrieval-augmented planning |
| 13 | https://developers.openai.com/codex/guides/agents-md/ | Custom instructions with AGENTS.md (OpenAI Codex) | 2 | Medium — AGENTS.md as persistent plan/instruction file |
| 14 | https://cursor.com/blog/agent-best-practices | Best practices for coding with agents (Cursor) | 3 | Low — practitioner advice, confirms file-write-first pattern |

## Evaluation

**Confidence**: High

**Satisfactorily Explored**: yes

**Reasoning**: All five sub-questions have direct evidence from peer-reviewed papers (2023–2025) plus practitioner sources. Sub-question (1) has concrete JSON schemas and prompt patterns from Routine and Plan-and-Act. Sub-question (2) has LangChain's comparative analysis of ReWOO/LLMCompiler vs plan-and-execute; the gap is a controlled ablation on equal footing, which does not exist in the literature. Sub-question (3) has Pre-Act as a direct analogue to picobot's case; the key caveat (fine-tuned model) is noted. Sub-question (4) has strong practitioner evidence from coding agents plus Ralph Loop formal description. Sub-question (5) has RAP and RaDA as direct implementations. The main gap is that no published work directly tests whether a structured pre-execution planning call helps a ReAct agent operating on a text-only coding/tool-use domain with a large context window — most evidence comes from web navigation (WebArena) or embodied agents. Picobot's case (text tools, large context, existing TODO.md) is close to the web-navigation setting.
