# Research Findings: Pre-Execution Task Interpretation Phase

**Date**: 2026-03-16
**Status**: Complete
**Enquiries**: 6 parallel research lines, ~185 web sources across all agents
**Output of**: `.dev/research/task-interpretation.md` research prompt

---

## 1. Verdict

**Strong evidence in favor. Confidence: High.**

Pre-execution planning phases consistently and substantially improve agent performance across benchmarks. The magnitude depends on task complexity and horizon length, but the directional signal is unambiguous:

| Study | Planning type | Gain vs. direct ReAct |
|---|---|---|
| Plan-and-Act (2025, arXiv 2503.09572) | Separate planner + executor | +17 pp on WebArena-Lite; +34 pp with quality planner alone |
| Pre-Act (2025, arXiv 2505.09970) | Inline running plan | Goal completion 32% → 64%; action recall +102% |
| LATS (ICML 2024, arXiv 2310.04406) | Tree search over plans | HumanEval +27 pp, HotPotQA +31 pp |
| ReWOO (2023, arXiv 2305.18323) | Upfront plan, deferred execution | ~5x token reduction, +4% accuracy |
| Plan-and-Solve (ACL 2023) | "Devise a plan" CoT prompt | Consistent gains across 10 reasoning benchmarks |
| MASAI Edit Localizer | Dedicated localizer sub-agent | 75% localization rate vs. SWE-agent's 61% |

**Key boundary condition**: Multi-agent planning layers with heavy overhead can *hurt* on SWE-bench-style tasks (AgentOrchestra/OWL study, 2025: planning agent consumed 67.2% of tokens, still underperformed single-agent systems). Lightweight planning beats heavy planning — a 2-agent planner beats 6-agent systems on WebArena-Lite. Plan quality matters more than plan volume.

**For picobot's specific L3-ambiguous problem**: the failure mode (agent proceeds without stating interpretation) is formally identified in MAST taxonomy as FM-2.2 ("Fail to ask for clarification") — an empirically annotated failure mode appearing in 1,600+ traces with inter-annotator kappa=0.88. The AwN paper (arXiv 2409.00557) shows structured uncertainty-guided pre-flight improved question-asking ability from 52% to 90% on underspecified tasks — directly analogous to the 67% → 95%+ improvement target.

**Nuance**: L3-ambiguous is an *interpretation* problem, not a *planning* problem. The task is 3-5 steps; the ambiguity is in intent. The fix is a lightweight self-clarification pre-flight, not a heavy plan-and-execute architecture. These are different interventions at different cost points.

---

## 2. Top Implementations to Study

### 1. Agentless (arXiv 2407.01489)
**Pattern**: Fixed three-phase localization pipeline, then repair.
**What the planning call produces**: A ranked list of suspicious files (greedy decoding), then a list of classes/functions (from code skeletons), then specific edit locations (4 sampled outputs).
**Why it's relevant**: The clearest example of a hard planning/editing split. Plan is fixed before any edits. Shows that structured localization before execution improves accuracy even when the plan itself is sub-optimal.
**Key lesson**: Plans don't need to be perfect — they need to be grounded (against the actual codebase) and committed (separating planning from execution).

### 2. Plan-and-Act (arXiv 2503.09572)
**Pattern**: Separate planner LLM call producing hierarchical step list; executor consumes it step-by-step; dynamic replanning after each executor turn.
**What the planning call produces**: Numbered steps with CoT reasoning per step, then a concrete low-level action (e.g., `do(action="Type", argument="...")`) for the current step.
**Why it's relevant**: Best-documented ablation showing the planner module's independent contribution (+34 pp). Also shows dynamic replanning (updating remaining steps after each observation) adds +10 pp over static plans.
**Key lesson**: Dynamic plans (updated mid-execution) substantially outperform frozen plans.

### 3. Pre-Act (arXiv 2505.09970)
**Pattern**: Inline progressive planning — generates a full n-step plan with the first action, updates it after each tool observation. No separate pre-execution call.
**What the plan looks like**: Running two-list structure: `[steps already executed] + [steps to execute next]`, regenerated from current context at each iteration.
**Why it's relevant**: Achieves the largest gains (goal completion 32% → 64%) with minimum representational overhead. The plan is not a separate call — it's a structured scratchpad that evolves with execution.
**Key lesson**: Minimum viable plan = high-level step decomposition that evolves dynamically, not a frozen spec. This is the most picobot-compatible pattern.

### 4. MASAI (arXiv 2406.11638)
**Pattern**: Five sequential sub-agents with dedicated roles; Edit Localizer sub-agent has sole purpose of identifying what to change (never writes a fix).
**Why it's relevant**: Demonstrates the value of role separation — dedicating a full agent to "what needs to change" before any "how to change it" reasoning improves localization from 61% to 75%.
**Key lesson**: Separating intent identification from execution is the core benefit. The single-objective localizer is not a sub-agent for picobot's use case, but the pattern (one focused LLM call for interpretation, then execution) maps directly.

### 5. LangGraph Plan-and-Execute
**Pattern**: Dedicated Planner node (large model) → natural language step list → Executor node (optionally smaller model, one step at a time) → optional Re-planner node.
**Why it's relevant**: The most widely deployed plan-and-execute implementation. Confirms the pattern works in production systems; provides a reference for the graph structure picobot could adopt if it moved to a full plan-and-execute model.
**Key lesson**: Planner and executor can be different models (cost efficiency); the re-planner is an optional explicit node, not an implicit retry.

---

## 3. Recommended Approach for Picobot

### Architecture decision: A single planning call that solves both ambiguity and complexity

Planning and ambiguity detection are not separate problems requiring separate interventions — they are solved by the same mechanism: **forcing explicit output specification before any execution begins**.

A planning agent asked to state `output_files`, `output_format`, and `success_criteria` is structurally forced to resolve ambiguity, because an underspecified task cannot fill those fields without making a choice. The worker/ReAct agent faced with the same ambiguity just picks an interpretation and starts executing. The difference is not capability — it's that the planning agent's prompt makes output articulation the primary task, while the worker's prompt makes execution the primary task.

This collapses the two-tier design into a single planning call where the schema does double duty:
- `steps` catches complexity — decomposing large tasks before the worker begins
- `output_files` + `success_criteria` catches ambiguity — because you cannot fill these fields on an underspecified task without surfacing the gap

The `output_files`/`success_criteria` fields are required (not optional). Clear tasks fill them easily. Underspecified tasks cannot fill them without making an assumption explicit — and that forced assumption is the mechanism, not a side effect.

**Recommended implementation: a single always-on planning call** with a schema that covers both dimensions. This replaces the original two-tier proposal.

---

### The Planning Call

**Where it hooks in**: `process_direct()` in `loop.py`, before the ReAct loop starts. A synchronous LLM call using the same provider, a lightweight system prompt, and the user's message.

**Why a separate call, not a prompt constraint**: A mandatory structured-output requirement in AGENTS.md risks being bypassed if the model emits a tool call first (prompt constraints are soft). A separate API call *before* the ReAct loop is entered guarantees the plan is produced before any side-effects. It's also auditable — the plan is visible in the session log.

**Prompt sketch** (for the planning call's system prompt):
```
You are a task planner. Before any tools are used, read the user's instruction
and produce a brief structured plan.

Your output must be a JSON object with these fields:
- "interpretation": one sentence — what is actually being asked
- "output_files": list of files that will be created or modified (required — be specific
  about names, formats, locations; this is how ambiguity surfaces)
- "success_criteria": what "done" looks like — observable outcomes, not process steps
- "assumptions": explicit choices you are making about underspecified elements
- "steps": 3-7 high-level steps in order
- "knowledge_gaps": things you need to discover before you can execute (files to read first, etc.)

output_files and success_criteria are required. If the task is ambiguous enough that
you cannot fill them without guessing, list the guess explicitly in assumptions.

No tool calls. No preamble. JSON only.
```

**Output schema** (L3-ambiguous example: "Process the data files and generate a summary report"):
```json
{
  "interpretation": "Read all CSV files in data/ and produce a markdown summary report covering revenue by region across both quarters.",
  "output_files": [
    "summary_report.md"
  ],
  "success_criteria": "summary_report.md exists and contains a table with Q1/Q2 revenue and delta for each region",
  "assumptions": [
    "data/ contains sales_q1.csv and sales_q2.csv — will confirm with list_dir first",
    "report format is markdown, not CSV or JSON",
    "no user is present to ask, so proceeding with these interpretations"
  ],
  "steps": [
    "List data/ to confirm available files",
    "Read both CSV files",
    "Compute totals and Q1→Q2 delta by region",
    "Write summary_report.md"
  ],
  "knowledge_gaps": []
}
```

Note how `output_files: ["summary_report.md"]` and `success_criteria` are the fields that do the work on an ambiguous task. The worker cannot write "summary_report.md" without having decided what format the report is — the schema forces that decision into the open before a single tool call is made.

**Integration with the ReAct loop**: The interpretation JSON is formatted as a preamble and prepended to the `content` string before it reaches `build_messages()`:

```python
# In process_direct(), before the ReAct loop:
if self.config.enable_interpretation_phase:
    interpretation = await self._run_interpretation_phase(content)
    if interpretation:
        content = f"[Task Interpretation]\n{interpretation}\n\n---\n\n{content}"
```

The agent then begins its ReAct loop with its own stated interpretation visible in the conversation — it cannot "silently proceed" because the interpretation is now in the message history.

**Files that would change**:
- `picobot/agent/loop.py` — add `_run_interpretation_phase()` method, call it at start of `process_direct()`
- `picobot/config/schema.py` — add `enable_interpretation_phase: bool = True` to agent config
- `picobot/agent/context.py` — optionally add a lightweight `build_interpretation_prompt()` helper

**Estimated LOC**: ~60-80 lines in `loop.py`, ~5 lines in `schema.py`.

---

### Plan persistence into TODO.md (L4+ tasks)

For longer tasks, the planning call should also write its `steps` list to TODO.md so the worker agent can check items off as it completes them. Since TODO.md is already injected into every system prompt by `ContextBuilder`, no new infrastructure is needed.

The planning call always produces `steps`. The runner decides whether to write them to TODO.md based on step count (e.g., >3 steps) or an explicit config flag. The worker then treats TODO.md as its ground truth for remaining work, updating it after each major step — the Pre-Act running-plan pattern applied to the existing persistence mechanism.

---

## 4. Task Complexity Threshold

**Recommendation: Always-on for Tier 1, conditional for Tier 2.**

| Task level | Tier 1 (interpretation pre-flight) | Tier 2 (step decomposition) |
|---|---|---|
| L1-L2 (single tool, trivial) | Yes — negligible cost (~200 tokens), prevents the rare silent-assumption error | No — overhead exceeds benefit |
| L3 (multi-tool, clear steps) | Yes — directly fixes L3-ambiguous | Maybe — only if instruction is genuinely multi-phase |
| L4-L5 (multi-step, complex) | Yes | Yes — step list in TODO.md prevents mid-task drift |
| L6+ (long-horizon, multi-session) | Yes | Yes — critical; plan persistence across sessions essential |

**Cost arithmetic for L3** (5 steps, ~30 tool calls):
- Full task cost: ~8,000 tokens
- Interpretation pre-flight: ~400 tokens (prompt + output)
- Overhead: ~5% — negligible
- Expected gain: 67% → 90%+ on L3-ambiguous (based on AwN analogue)

**The Goldilocks finding** (arXiv 2509.03581): planning every 4 steps substantially outperforms always-planning or never-planning on long-horizon tasks. For Tier 2 (step decomposition), the right pattern is: plan once at session start, update TODO.md as steps complete, do not replan at every iteration.

---

## 5. Risks and Mitigations

### Risk 1: Plan hallucination (agent plans steps that are impossible)
**Root cause**: The interpretation call doesn't know what tools/files actually exist.
**Mitigation**: The interpretation call's system prompt should receive the workspace tree and tool list (already generated by `ContextBuilder`). Passing these as context grounds the plan against reality. The agent's "knowledge_gaps" field captures what it needs to discover — tools it needs but doesn't know are available should appear there, not as steps.

### Risk 2: Planning theater (agent produces interpretation then ignores it)
**Root cause**: The interpretation is not persistently anchored to execution.
**Mitigation**: Prepend the interpretation to the ReAct loop's initial message. The agent's own stated interpretation is now part of the conversation history it's reasoning over — it cannot silently contradict it without the contradiction being visible. Keep the plan lightweight (3-7 steps) to avoid rigidity that encourages abandonment.

### Risk 3: Static plan failure on dynamic tasks
**Root cause**: The upfront interpretation is frozen; new information during execution may invalidate it.
**Mitigation**: For Tier 1, the interpretation is a light statement of intent, not a detailed spec — less brittle. For Tier 2, use Pre-Act's running plan pattern: update TODO.md as steps complete rather than treating the plan as immutable. Add a mid-execution nudge in AGENTS.md: "If your initial interpretation turns out to be incorrect, state the correction explicitly and continue."

### Risk 4: Devin anti-pattern (static plan shifts ambiguity burden to user)
**Root cause**: Devin's plan is shown to the user for approval before execution — this works for interactive use but not for picobot's headless/eval use case.
**Mitigation**: Picobot operates without a live user in eval mode. The interpretation pre-flight should state assumptions unilaterally and proceed (the agent says "I'm assuming X") rather than blocking for user confirmation. The interpretation is written to the session log for post-hoc audit, not as an interactive gate.

### Risk 5: Increased latency for simple tasks
**Root cause**: A separate LLM call adds ~1-2 seconds to session start.
**Mitigation**: Make the interpretation call optional via config (`enable_interpretation_phase`). For interactive sessions, a 1-2 second pre-flight is acceptable. For batch eval runs, it can be disabled on L1/L2 tasks.

### Risk 6: Plan-execution mismatch at longer horizons
**Root cause**: Early plan steps commit to actions before later observations are available (myopic commitment, arXiv 2601.22311).
**Mitigation**: Tier 2 uses a running TODO.md plan (checked off per step). AGENTS.md should include explicit guidance: "After each major step, check whether your remaining TODO items are still correct given what you've learned." This is the Pre-Act pattern.

---

## 6. Estimated Implementation Effort

### Tier 1: Interpretation pre-flight

| File | Change | LOC |
|---|---|---|
| `picobot/agent/loop.py` | Add `_run_interpretation_phase(content)` async method; call at start of `process_direct()` | ~60 |
| `picobot/config/schema.py` | Add `enable_interpretation_phase: bool = True` to agent config | ~5 |
| `picobot/agent/context.py` | Add `build_interpretation_system_prompt()` (or inline in loop.py) | ~20 |
| Tests | Unit test for `_run_interpretation_phase()`; update L3-ambiguous eval expectations | ~40 |

**Total**: ~125 LOC. Single session, low risk. The interpretation phase is additive — it doesn't change the ReAct loop, only prepends context to the initial message.

### Tier 2: Step decomposition (additional, future)

| File | Change | LOC |
|---|---|---|
| `picobot/agent/loop.py` | Extend interpretation call to produce TODO.md content; write to workspace | ~40 |
| `picobot/agent/context.py` | Ensure TODO.md written by planning phase is injected as pending TODOs | Already exists — no change |
| `picobot/config/schema.py` | Add `enable_step_planning: bool = False` | ~5 |
| Tests | L4/L5 eval showing TODO.md is populated at session start | ~30 |

**Total**: ~75 additional LOC on top of Tier 1.

---

## 7. Architecture Recommendation Summary

```
User message
     │
     ▼
_run_planning_phase()          ← NEW: ~60 LOC in loop.py
     │  (separate LLM call, same provider)
     │  system prompt: workspace tree + tool list + planning schema
     │  output: JSON {interpretation, output_files, success_criteria,
     │                assumptions, steps, knowledge_gaps}
     │
     ├─ output_files + success_criteria → ambiguity surfaces here
     │    (can't fill without making interpretation choices explicit)
     │
     ├─ steps (>3) → write to TODO.md for L4+ persistence
     │
     ▼
Format as preamble, prepend to content
     │
     ▼
process_direct() ReAct loop    ← unchanged
     │  (worker sees its own stated plan in message history)
     │  (cannot silently contradict it)
     │  (TODO.md shows remaining steps if populated)
     │
     ▼
Result
```

**Comparison to options from task-interpretation.md**:

| Option | Assessment |
|---|---|
| (a) Pre-execution hook in `process_direct()` | **Recommended** — cleanest, guaranteed before tool side-effects |
| (b) A `plan` tool the agent voluntarily invokes | Not recommended — voluntary use will be inconsistent; 67% → ~75%, not 90% |
| (c) Mandatory first-iteration structured output before tool calls | Risky — model can emit tool calls before structured output if prompt constraint is soft |
| (d) Separate "interpretation agent" routed from user message | Overkill for Tier 1; viable for Tier 2 |

---

## 8. Related Implementations to Review

- **Pre-Act code** (arXiv 2505.09970): The running plan structure is the minimum viable plan representation. Implementation in the paper is fine-tuned, but the prompt structure is applicable zero-shot.
- **Agentless localization prompts**: Available in `OpenAutoCoder/Agentless` GitHub repo. The file-localization prompt (repo tree → ranked suspicious files) is directly relevant to picobot's dependency-discovery use case.
- **LangGraph plan-and-execute example**: `langchain-ai/langgraph/examples/plan-and-execute/plan-and-execute.ipynb` — concrete Python implementation of planner + executor split.
- **AwN (Ask-when-Needed)** (arXiv 2409.00557): The closest analogue to picobot's L3 self-clarification need. Read Section 3 for the structured uncertainty signal; Section 4.2 for the question-generation prompt.
- **MAST taxonomy** (arXiv 2503.13657): Table 2 for the full 14-failure-mode taxonomy. FM-2.2 is the direct picobot failure. Table 3 shows distribution across trace types — useful for prioritizing which failure modes to measure in eval.

---

## 9. Open Questions

1. **Self-clarification vs. interactive clarification**: The AwN and SAGE papers measure interactive clarification (agent asks the user). Picobot's eval mode needs self-clarification (agent states interpretation unilaterally). The grader in L3-ambiguous (assumption_stating.yaml) already captures this distinction — but no published paper directly benchmarks self-clarification performance. The Tier 1 implementation should be validated against L3-ambiguous to confirm the analogy holds.

2. **Interpretation call model**: Should the interpretation call use the same model as the ReAct loop, or a cheaper/smaller model? The Plan-and-Act paper shows a good planner beats a bad executor (not vice versa), suggesting the planner should be the better model. For picobot, using the same model for both is the safe default.

3. **Does Tier 1 interact with sub-agents?**: If a sub-agent is spawned, does it get an interpretation pre-flight too? Probably not — sub-agents receive explicit, scoped task descriptions from the parent (via the `spawn` tool), so the ambiguity problem is much smaller. The pre-flight is needed at the outermost loop, not recursively.

4. **Interaction with existing AGENTS.md prompting**: The current 67% comes from AGENTS.md instructions telling the agent to state assumptions. Tier 1 would make this structural rather than instructional. The AGENTS.md instruction should remain as a belt-and-suspenders guard, but the pre-flight is the primary mechanism. Run an ablation to confirm Tier 1 alone outperforms AGENTS.md alone before removing the prompt.
