# Enquiry 5: Failure Modes of Planning Phases and Mitigations

## Key Findings (JSON)

```json
{
  "confidence": "high",
  "findings": [
    {
      "claim": "MAST taxonomy identifies 14 empirically grounded failure modes in multi-agent systems across 3 categories: specification/system design failures, inter-agent misalignment, and task verification failures. FM-2.2 ('Fail to ask for clarification') and FM-1.1 ('Disobey task specification') are the closest analogs to upfront planning failure.",
      "source_url": "https://arxiv.org/html/2503.13657v1",
      "source_tier": 1
    },
    {
      "claim": "AgentErrorTaxonomy (2509.25370) decomposes failures across five modules: memory, reflection, planning, action, and system-level operations. Planning is an explicit root failure category. Iterative recovery from planning failures yielded up to 26% relative improvement in task success.",
      "source_url": "https://arxiv.org/abs/2509.25370",
      "source_tier": 1
    },
    {
      "claim": "Planning generation hallucinations occur when agents produce logically flawed or unsupported plans. Sources: misinterpreting operable objects, overconfidence beyond knowledge boundaries, and lack of solvability awareness (claiming a tool is usable when no suitable tool exists).",
      "source_url": "https://arxiv.org/html/2509.18970v1",
      "source_tier": 1
    },
    {
      "claim": "Tool-calling hallucinations — calling non-existent tools or fabricating API parameters — increase with the number of available tools. This is a specific form of plan hallucination that grows worse with larger tool sets.",
      "source_url": "https://arxiv.org/html/2509.18970v1",
      "source_tier": 1
    },
    {
      "claim": "Standard ReAct-style step-by-step reasoning is a greedy policy that cannot reshape early decisions based on long-term consequences. This structural property causes plan-execution mismatch: locally optimal early steps become catastrophic at longer horizons.",
      "source_url": "https://arxiv.org/html/2601.22311v1",
      "source_tier": 1
    },
    {
      "claim": "Plan drift via context loss: when context windows are exceeded mid-task, agents lose critical planning context and begin reasoning from a partial snapshot. This is identified as a major driver of 'plan drift' in multi-agent systems.",
      "source_url": "https://arxiv.org/html/2503.13657v1",
      "source_tier": 1
    },
    {
      "claim": "Reflexion (Shinn et al., NeurIPS 2023) shows that self-reflection after failures — converting environment feedback into verbal summaries stored in episodic memory — allows agents to revise plans in subsequent attempts. ReAct + Reflexion completed 130/134 tasks vs ReAct alone, demonstrating that post-hoc plan revision is highly effective.",
      "source_url": "https://arxiv.org/abs/2303.11366",
      "source_tier": 1
    },
    {
      "claim": "Plan-and-Act (2503.09572) shows that static plans fail on dynamic content. Their solution: dynamic replanning after each executor step, integrating observations into the remaining plan. The planner uses simple hierarchical step decomposition — high-level objectives only — without detailed pre-specification.",
      "source_url": "https://arxiv.org/html/2503.09572v3",
      "source_tier": 1
    },
    {
      "claim": "Pre-Act addresses ReAct's myopic single-step reasoning by maintaining a running plan that includes 'steps already executed' and 'steps to be executed next', regenerated at each thinking step from context. This minimum viable plan representation prevents over-planning while maintaining lookahead.",
      "source_url": "https://datasciocean.com/en/paper-intro/pre-act/",
      "source_tier": 2
    },
    {
      "claim": "Three-tier failure taxonomy (2508.13143): Task Planning (improper decomposition, failed self-refinement, unrealistic planning exceeding downstream capabilities), Task Execution (wrong tool use, code errors, environment issues), Response Generation (context overflow, formatting). The planner's output 'directly guides subsequent agents and largely determines the success of the overall framework.'",
      "source_url": "https://arxiv.org/html/2508.13143v1",
      "source_tier": 1
    },
    {
      "claim": "WebArena analysis found that jump from 14% to ~60% success rates came from adopting a modular Planner + Executor + Memory architecture, not from a single model improvement. Specific error types identified: 'Fail to Recover', 'Get Stuck Midway', 'Stop at Wrong Page', 'Fail to Make Reasonable Attempt'.",
      "source_url": "https://www.emergentmind.com/topics/webarena-benchmark",
      "source_tier": 2
    },
    {
      "claim": "LHAW research (2602.10525) directly targets underspecification in long-horizon tasks. Agents reliably fail when tasks are ambiguous and the agent does not seek clarification. A Clarifier Module that produces context through critical question-answer pairs (EMNLP 2025) resolves underspecification before execution begins.",
      "source_url": "https://arxiv.org/html/2602.10525v1",
      "source_tier": 1
    },
    {
      "claim": "In underspecified problems, LLMs frequently commit to a single interpretation without acknowledging ambiguity or requesting clarification. Confident commitment without justification leads to incompatible answers and task failure.",
      "source_url": "https://arxiv.org/html/2503.13657v1",
      "source_tier": 1
    }
  ],
  "gaps": [
    "No published study specifically uses the term 'planning theater' — the concept exists in practitioner writing but lacks formal empirical treatment",
    "Minimum viable plan representation is discussed implicitly in Pre-Act and Plan-and-Act but neither paper provides a formal definition or ablation comparing plan granularity levels",
    "METR's long-horizon task failure analysis focuses on time-horizon metrics rather than a diagnostic taxonomy — the specific failure modes causing long-horizon collapse are not enumerated by METR",
    "The question of whether upfront clarification specifically (rather than mid-execution reflection) provides measurable benefit is underexplored; most evidence is indirect from underspecification studies"
  ]
}
```

## Findings (prose)

### 1. Over-Planning and Planning Theater

The term "planning theater" does not appear in the formal literature, but the phenomenon is well-documented under related labels. The core failure is that static, detailed upfront plans are "unequipped to handle dynamic content interpretation" (Plan-and-Act, 2503.09572). Once execution begins, the agent acquires observations that the plan could not have anticipated, but rigid adherence to the pre-specified plan prevents adaptation. The parallel failure — producing a plan then ignoring it — is documented in the MAST taxonomy as FM-2.3 ("task derailment"): agents deviate from intended objectives into unproductive directions despite having a stated plan. The structural cause identified by the "Why Reasoning Fails to Plan" paper (2601.22311) is that standard step-by-step reasoning is a greedy policy optimizing local scores; once a plan is set aside during execution, each step reverts to myopic next-action prediction. The implication for minimum viable plans: over-specification is actively harmful because it creates a brittleness that encourages abandonment, whereas lightweight plans with dynamic replanning produce better outcomes.

### 2. Plan Hallucination

This is one of the best-documented failure modes. The LLM agent hallucinations survey (2509.18970) identifies "planning generation hallucinations" as a distinct category: agents produce "seemingly plausible plans which are in fact logically flawed or unsupported." Root causes include misinterpreting operable objects/relationships, overconfidence beyond knowledge boundaries, and "lack of solvability awareness" — claiming a plan is executable when no suitable tool exists. Tool-calling hallucinations are a specific subtype: agents call non-existent tools or fabricate API parameters, and this problem scales with the number of available tools (larger tool sets increase hallucination rates). Code generation tools regularly fabricate API endpoints that sound logical but do not exist. The most effective mitigations are: (a) grounding via RAG — retrieve actual API/tool definitions before asking the model to plan; (b) constraint-based prompting that lists available tools explicitly; (c) post-hoc verification against real tool schemas before executing the plan.

### 3. Plan-Execution Mismatch and Plan Drift

These two failure modes have distinct causes but related remedies. Plan-execution mismatch stems from the structural property of ReAct-style reasoning: early steps are committed to before later observations are available. The "Why Reasoning Fails to Plan" paper formalizes this as "myopic commitment" — early decisions get "systematically amplified over time and difficult to recover from." Their proposed mitigation, FLARE, adds explicit lookahead and backward value propagation so early decisions account for downstream consequences; LLaMA-8B + FLARE frequently outperforms GPT-4o with standard reasoning on planning benchmarks. Plan drift is distinct: even a well-formed plan becomes stale during execution because the agent accumulates new information (or loses old information via context truncation). The MAST taxonomy identifies context loss as a major driver — when context windows are exceeded, agents begin reasoning from a partial snapshot, causing FM-1.4 ("loss of conversation history"). The canonical mitigation is dynamic replanning: re-generate the remaining plan from current observations at each major step, rather than executing a frozen upfront specification. Pre-Act implements a minimal version of this: at each thinking step, the agent maintains a running list of "steps already executed" and "steps to be executed next," regenerated from current context, at low representational cost.

### 4. Published Taxonomies of Agent Failure

Three empirically grounded taxonomies are now available:

**MAST** (Cemri et al., 2503.13657, 2025): 14 failure modes across 150 annotated traces (inter-annotator kappa = 0.88), organized into Specification/System Design (5), Inter-Agent Misalignment (6), and Task Verification (3). The taxonomy identifies FM-2.2 ("Fail to ask for clarification") and FM-1.1 ("Disobey task specification") as the primary failure modes attributable to missing upfront task interpretation. This directly supports the hypothesis that a pre-execution clarification phase would eliminate a concrete failure category.

**AgentErrorTaxonomy** (2509.25370, 2025): modular decomposition across memory, reflection, planning, action, and system-level operations. Planning is an explicit root category. Iterative debugging targeting planning errors specifically yielded up to 26% relative improvement in task success, establishing a quantified benefit from diagnosing and fixing planning failures.

**Three-tier taxonomy** (2508.13143, 2025): Task Planning / Task Execution / Response Generation. The paper notes that "the planner's output directly guides subsequent agents and largely determines the success of the overall framework," making planning failures the highest-leverage point for intervention. Key planning failure modes: improper decomposition generating logically flawed steps; failed self-refinement (agents repeating past errors); unrealistic planning exceeding downstream agent capabilities.

### 5. Minimum Viable Plan Representation

The empirical evidence converges on a clear answer: the minimum viable plan is a high-level step decomposition with explicit lookahead, maintained dynamically rather than frozen. Reflexion's approach (storing verbal self-reflections in episodic memory after failure) demonstrates that plan information does not need to be formally structured to be effective — natural language summaries of "what went wrong and what to try instead" are sufficient to recover. Pre-Act's running plan structure — two lists (completed steps, remaining steps) regenerated at each reasoning step — is the most parsimonious representation found in the literature that provides real benefit. Plan-and-Act uses a similar structure with explicit grounding: each plan step maps to executable low-level actions, preventing mismatch between the plan and what the executor can actually do. The consensus is that plans should be: (a) short — 3-7 high-level steps, not exhaustive specifications; (b) dynamically updated — regenerated from current observations, not frozen; (c) grounded — verified against actual available tools/files before commitment; (d) accompanied by explicit acknowledgment of assumptions that could be invalidated.

### 6. Upfront Clarification as Mitigation

Multiple recent papers target the underspecification problem directly. The LHAW benchmark (2602.10525) shows that agents reliably fail when tasks contain hidden ambiguity and the agent does not seek clarification. The EMNLP 2025 Clarifier Module paper introduces a pre-execution phase that resolves ambiguous task specifications through structured question-answer pairs before the agent begins acting. The MAST taxonomy data shows that FM-2.2 ("Fail to ask for clarification") is a distinct, annotated failure mode appearing empirically across 1,600+ traces — not a theoretical concern. The implication is that a pre-execution task interpretation phase that (a) surfaces ambiguities, (b) verifies tool/file availability, and (c) produces a grounded step decomposition addresses the highest-yield planning failures (hallucination, specification drift, premature commitment) at the point of lowest cost.

## Sources

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://arxiv.org/html/2503.13657v1 | Why Do Multi-Agent LLM Systems Fail? (MAST taxonomy) | 1 | Yes — core taxonomy, 14 failure modes, FM-2.2 |
| 2 | https://arxiv.org/abs/2509.25370 | Where LLM Agents Fail and How They Can Learn From Failures (AgentErrorTaxonomy) | 1 | Yes — modular failure taxonomy, 26% improvement from fixing planning |
| 3 | https://arxiv.org/html/2509.18970v1 | LLM-based Agents Suffer from Hallucinations: A Survey of Taxonomy, Methods, and Directions | 1 | Yes — 5-type hallucination taxonomy, planning generation hallucinations |
| 4 | https://arxiv.org/html/2601.22311v1 | Why Reasoning Fails to Plan: A Planning-Centric Analysis | 1 | Yes — myopic commitment, greedy policy failure, FLARE mitigation |
| 5 | https://arxiv.org/abs/2303.11366 | Reflexion: Language Agents with Verbal Reinforcement Learning (Shinn 2023) | 1 | Yes — self-reflection after failure, episodic memory, 130/134 tasks |
| 6 | https://arxiv.org/html/2503.09572v3 | Plan-and-Act: Improving Planning of Agents for Long-Horizon Tasks | 1 | Yes — static plan failure, dynamic replanning, grounded plan generation |
| 7 | https://arxiv.org/html/2508.13143v1 | Exploring Autonomous Agents: A Closer Look at Why They Fail When Completing Tasks | 1 | Yes — three-tier taxonomy, planner as root failure point |
| 8 | https://arxiv.org/html/2602.10525v1 | LHAW: Controllable Underspecification for Long-Horizon Tasks | 1 | Yes — clarification failure on ambiguous tasks |
| 9 | https://datasciocean.com/en/paper-intro/pre-act/ | Pre-Act: Multi-Step Planning and Reasoning Improves Acting in LLM Agents | 2 | Yes — minimum viable running plan representation |
| 10 | https://arxiv.org/abs/2402.02716 | Understanding the Planning of LLM Agents: A Survey | 1 | Partial — abstract only accessible; confirms task decomposition / reflection as key sub-topics |
| 11 | https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/ | METR: Measuring AI Ability to Complete Long Tasks | 2 | Partial — time-horizon metrics only, no detailed failure taxonomy |
| 12 | https://www.emergentmind.com/topics/webarena-benchmark | WebArena Benchmark: Evaluating Web Agents | 2 | Yes — Planner+Executor+Memory architecture jump from 14% to 60% success |
| 13 | https://arxiv.org/abs/2305.04091 | Plan-and-Solve Prompting: Improving Zero-Shot CoT Reasoning | 1 | Partial — addresses missing-step errors in CoT, relevant to plan representation |

## Evaluation

**Confidence**: High

**Satisfactorily Explored**: yes

**Reasoning**: The five specific failure modes asked about are all documented in the recent empirical literature (2023-2025), with formal taxonomies (MAST, AgentErrorTaxonomy, the hallucination survey) providing grounded evidence. The key gaps are: (1) "planning theater" as a term is practitioner vocabulary without a matching formal study — the underlying phenomenon is documented as FM-2.3/task derailment and plan abandonment under dynamic content; (2) the minimum viable plan representation question is answered implicitly through Pre-Act and Plan-and-Act rather than by an ablation study that explicitly varies plan granularity. The connection from upfront clarification to planning failure prevention is strongly supported by MAST FM-2.2 and the LHAW/Clarifier Module work, providing direct empirical backing for adding a pre-execution task interpretation phase to picobot.
