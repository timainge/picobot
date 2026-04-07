# Research: Pre-Execution Task Interpretation Phase

**Status:** Deferred — capture research now, incorporate into roadmap later
**Motivation:** L3-ambiguous eval revealed that prompting alone (AGENTS.md) achieves ~67% assumption-transparency. A structured pre-execution phase may be the higher-leverage fix, and may also improve planning quality broadly.

---

## Research Prompt

You are researching whether a dedicated **task interpretation / pre-execution planning phase** would meaningfully improve agent reliability and output quality in picobot — a tool-using ReAct agent built on Claude.

The hypothesis is: rather than sending a task instruction directly into the ReAct loop, first run one or more focused LLM calls that decompose and clarify the task, then execute with the enriched context. This is analogous to the plan/code split in Cursor, Devin, and similar coding agents.

Conduct a thorough literature and implementation review covering the questions below.

---

## Research Questions

### 1. Empirical evidence: does a planning phase help?

- What do published benchmarks say about agents that use explicit planning vs. single-pass ReAct?
- In SWE-bench, SWE-bench Pro, GAIA, AgentBench, and similar: do the highest-scoring agents share a planning/decomposition step before tool use? What does that step look like?
- Is there a performance delta between "plan then act" and "react directly" that's been isolated and measured? Under what task conditions is it largest?
- What's the evidence from METR's HCAST work on long-horizon tasks — does planning phase length correlate with success on 4+ hour tasks?

### 2. What do high-scoring agent implementations actually do?

Review the architectures of agents that score highly on major benchmarks as of early 2026:

- **SWE-bench top agents** (e.g. Agentless, SWE-agent, Moatless Tools, OpenHands): Do they have a separate planning/localization phase before editing? What does the planning LLM call look like — what is it asked to produce?
- **Devin / similar autonomous coding agents**: What is the plan-vs-execute split? How is the plan represented? Is it re-evaluated during execution?
- **OpenAI's o1/o3 "thinking" models**: Does extended chain-of-thought within a single call serve the same function as a separate planning phase? When is a separate call better than longer CoT?
- **Anthropic's computer use agent**: Any published details on pre-execution phase?
- **AutoGPT / LangGraph / LlamaIndex agent frameworks**: How do they handle task decomposition — is it a separate LLM call, a structured prompt, or embedded in the ReAct loop?

### 3. What should a pre-execution phase extract?

The hypothesis is that a focused pre-execution call should extract some or all of:

- **Task identification**: What is actually being asked? (disambiguate from surface wording)
- **Success criteria**: What does "done" look like? What outputs/side effects are expected?
- **Output format/location**: Files to create, formats, naming conventions
- **Values / constraints**: What must NOT be changed? What are the hard limits?
- **Dependencies**: What inputs/context does the task require? What needs to be read first?
- **Knowledge gaps**: What does the agent NOT know that it needs to find out?
- **Tool selection**: Which tools are likely needed? In what order?
- **Risk assessment**: What interpretations could go wrong, and what would the recovery cost be?

Research question: Which of these dimensions are most predictive of task success when correctly identified upfront? Is there empirical evidence ranking their importance? Are there published taxonomies of "what agents get wrong" that map back to missing upfront clarification?

### 4. Implementation patterns

- **Single structured call**: One LLM call with a prompt that extracts all the above as a JSON or structured document, then passes it as a preamble to the ReAct loop. What prompts work well? What output schemas?
- **Multi-call pipeline**: Separate calls for task identification, planning, risk assessment — more focused but more latency/cost. When is this worth it?
- **Inline planning token**: Extended thinking / scratchpad within the first ReAct iteration before any tool calls. Does this work as well as a separate call?
- **Retrieval-augmented planning**: Use the planning phase to trigger KB/memory lookups that inform execution. Any evidence this helps?
- **Plan persistence**: Should the plan be written to a file (like TODO.md) that the agent re-reads each iteration? Or is it a one-time prefix? Evidence on plan persistence vs. single-use?
- **Plan re-evaluation**: Should the plan be re-checked mid-execution (e.g. every N iterations) and updated if circumstances changed? How do high-scoring agents handle plan drift?

### 5. Cost/latency tradeoffs

- What is the typical token cost of a planning phase relative to execution? Is there a "planning tax" that's acceptable for complex tasks but wasteful for simple ones?
- How do top agents decide whether to invoke a planning phase? Is it based on task complexity, task type, or always-on?
- Is there evidence that lightweight planning (e.g. a 200-token structured summary) captures most of the benefit of heavy planning (e.g. a 2000-token detailed spec)?

### 6. Specific relevance to picobot's architecture

Review picobot's specific context and assess:

- picobot uses a ReAct loop (`process_direct()` in `loop.py`). The system prompt is assembled by `ContextBuilder` and includes AGENTS.md, workspace tree, tool listings, KB summary, etc.
- The L3-ambiguous eval shows the agent fails to state assumptions ~33% of the time even with explicit AGENTS.md instructions. A pre-execution phase might solve this structurally rather than via prompting.
- picobot has sub-agent infrastructure (`spawn` tool, `SubagentManager`). A planning sub-agent could be spawned before execution, or the planning phase could be a synchronous LLM call without a full agent loop.
- Consider: should the planning phase be a sub-agent, a standalone LLM call in the loop setup, or injected as a synthetic "first turn" before user instruction reaches the ReAct loop?
- What's the right interface? Options:
  a. Pre-execution hook in `process_direct()` that runs a planning call and prepends results to the instruction
  b. A `plan` tool the agent can voluntarily invoke (like how it can voluntarily use TODO.md)
  c. A mandatory first-iteration structured output before any tool calls
  d. A separate "interpretation agent" that the user's message is routed through first

### 7. Known failure modes and mitigations

- What are the documented failure modes of planning phases? (over-planning, plan hallucination, plan-execution mismatch, plan becoming stale)
- How do high-scoring agents mitigate "plan drift" — where execution reveals new information that invalidates the original plan?
- Is there evidence of "planning theater" — agents that produce detailed plans but then ignore them during execution?
- What's the minimum viable plan representation that provides real benefit without introducing fragility?

---

## Expected Output

Produce a research report at `.dev/research/task-interpretation-findings.md` covering:

1. **Verdict**: Is there strong evidence that a pre-execution planning phase improves agent reliability? What's the confidence level?
2. **Top implementations to study**: 3-5 specific agent architectures with the most relevant and well-documented planning phases
3. **Recommended approach for picobot**: Given the architecture and constraints, what is the lowest-cost intervention that would capture most of the benefit? Include:
   - Where in the code it would hook in
   - What the planning LLM call would ask for (prompt sketch)
   - What the output schema would look like
   - How it would integrate with the existing ReAct loop and TODO.md system
4. **Task complexity threshold**: At what point is a planning phase worth the cost? (e.g., always, for tasks with >N steps, for tasks involving code changes, etc.)
5. **Risks and mitigations**: What could go wrong with this approach and how to guard against it
6. **Estimated implementation effort**: Rough LOC estimate and which files would change

---

## Context files to read before researching

- `/Users/tim/Projects/picobot/picobot/agent/loop.py` — ReAct loop, `process_direct()` entry point
- `/Users/tim/Projects/picobot/picobot/agent/context.py` — system prompt assembly, see how AGENTS.md is injected
- `/Users/tim/Projects/picobot/picobot/agent/subagent.py` — sub-agent infrastructure
- `/Users/tim/Projects/picobot/docs/architecture.md` — full module map
- `/Users/tim/Projects/picobot/docs/roadmap.md` — current phase plan
- `/Users/tim/Projects/picobot/.dev/research/task-interpretation.md` — this file (context for the research)
- `/Users/tim/Projects/picobot/picobot/eval/tasks/level3.yaml` — see L3-ambiguous for the concrete failure this is meant to address

---

## Background: what prompted this

During eval development (March 2026), the `L3-ambiguous` eval revealed that the agent
silently proceeds on underspecified instructions without stating its interpretation.
Multiple rounds of AGENTS.md prompt engineering improved this from 0% → 67% but couldn't
reach reliable behavior.

The hypothesis is that a structural intervention — a dedicated pre-execution phase — would
solve this more robustly than prompting, and would also improve performance on complex
multi-step tasks (L4+, L5, L6) where upfront task decomposition is valuable.

The analogy is Cursor's plan/code mode: before writing code, the model is asked to
describe what it will do. This serves both transparency (user can correct before work
starts) and quality (forces explicit reasoning about dependencies and approach).

---

## Related work to check

- Agentless (2024) — two-phase: localization then editing. SWE-bench top performer.
- ReAct paper (Yao et al., 2023) — original formulation; limitations noted
- Tree of Thoughts (Yao et al., 2023) — planning as tree search
- Plan-and-Solve (Wang et al., 2023) — explicit "devise a plan" step before solving
- OpenDevin/OpenHands architecture docs — CodeAct agent with planning
- SWE-agent (Yang et al., 2024) — ACI (agent-computer interface) design
- LATS (Liu et al., 2023) — language agent tree search
- Voyager (Wang et al., 2023) — skill library + planning in Minecraft agent
- Reflexion (Shinn et al., 2023) — self-reflection after failure; adjacent to planning
- METR task complexity research (2025) — time-horizon vs. success rate
- Claude's extended thinking / interleaved thinking — within-call planning vs. separate call
