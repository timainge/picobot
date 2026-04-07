# Enquiry 6: Cost/Latency Tradeoffs and Task Complexity Thresholds

## Key Findings (JSON)

```json
{
  "confidence": "medium",
  "findings": [
    {
      "claim": "ReWOO (upfront planning + deferred execution) achieves ~5x token efficiency and 4% accuracy improvement on HotpotQA vs ReAct. Across six benchmarks, ReWOO reduces token usage by 64% with a 4.4% absolute accuracy gain.",
      "source_url": "https://github.com/billxbf/ReWOO",
      "source_tier": 2
    },
    {
      "claim": "Plan-and-Execute uses ~50-75% more tokens than ReAct (2000-3000 vs 3000-4500 tokens avg) and costs ~50% more per task on GPT-4 ($0.06-0.09 vs $0.09-0.14), but achieves 92% vs 85% task completion accuracy.",
      "source_url": "https://dev.to/jamesli/react-vs-plan-and-execute-a-practical-comparison-of-llm-agent-patterns-4gh9",
      "source_tier": 3
    },
    {
      "claim": "Agentic plan caching (reusing lightweight plan templates) reduces agent serving costs by 50.31% and latency by 27.28% while maintaining 96.61% of optimal performance. This is the best evidence for lightweight-over-heavy planning ROI.",
      "source_url": "https://openreview.net/forum?id=n4V3MSqK77",
      "source_tier": 1
    },
    {
      "claim": "There is a Goldilocks effect for planning frequency: planning every 4 steps substantially outperforms always-planning or never-planning on long-horizon tasks. Always planning is computationally expensive AND degrades performance; never planning limits it.",
      "source_url": "https://arxiv.org/html/2509.03581v1",
      "source_tier": 1
    },
    {
      "claim": "Input tokens dominate cost in agentic tasks (unlike chat workloads), and token usage shows up to 10x variance across runs of identical tasks. Total token consumption before execution is very hard to predict (Pearson r < 0.15).",
      "source_url": "https://openreview.net/forum?id=1bUeVB3fov",
      "source_tier": 1
    },
    {
      "claim": "Structured uncertainty-guided clarification on ambiguous tool-calling tasks achieves 7-39% higher coverage while reducing clarification questions by 1.5-2.7x vs prompting baselines. Ask-when-Needed improved question-asking ability from 52% to 90% on missing-information tasks.",
      "source_url": "https://openreview.net/forum?id=dc8ebScygC",
      "source_tier": 1
    },
    {
      "claim": "Plan-and-Act (simple 2-agent planner + executor) achieves 57.58% on WebArena-Lite, state-of-the-art at time of publication, with just a lightweight planning step — outperforming 6-agent systems. A high-quality planner alone improved performance 34.39% even with an untrained executor.",
      "source_url": "https://arxiv.org/html/2503.09572v3",
      "source_tier": 1
    },
    {
      "claim": "Routing patterns — classifying query complexity and routing to cheap/fast vs expensive/deep processing tiers — are a validated production pattern for cost control. Simple reactive tasks skip the planner; reasoning tasks allocate more compute.",
      "source_url": "https://online.stevens.edu/blog/hidden-economics-ai-agents-token-costs-latency/",
      "source_tier": 2
    },
    {
      "claim": "For a 10-tool-call task, ReAct requires 11 LLM calls while ReWOO requires 2 (plan + integrate), an 82% reduction in LLM calls. The planning call is fixed-cost; execution savings scale with task length.",
      "source_url": "https://www.ibm.com/think/topics/rewoo",
      "source_tier": 2
    }
  ],
  "gaps": [
    "No controlled experiment directly comparing a 200-token lightweight planning prompt vs a 2000-token detailed spec in a single benchmark — this specific tradeoff is inferred from proxy evidence.",
    "No empirical token counts for the planning call itself (vs execution) in standard benchmarks — most papers report total tokens, not the planning phase fraction.",
    "Picobot's L3-ambiguous use case (ambiguous open-ended instruction + no user present for clarification) is not exactly mirrored by any paper found — closest analogues are AwN and SAGE-Agent.",
    "The 'always-on lightweight planning' pattern (a single cheap pre-flight interpretation step, not full plan-and-execute) is discussed in practitioner blogs but not rigorously benchmarked.",
    "Cost of a planning call in absolute terms depends heavily on model choice; papers rarely report planning-phase token counts in isolation."
  ]
}
```

## Findings (Prose)

### 1. The Planning Tax: Upfront Overhead That Pays Back at Scale

The core cost dynamic in agent planning is a fixed overhead that becomes proportionally cheaper as task complexity grows. Plan-and-Execute architectures use approximately 50-75% more total tokens than ReAct on comparable tasks in informal benchmarks (2,000-3,000 tokens for ReAct vs. 3,000-4,500 for Plan-and-Execute on GPT-4, costing roughly $0.06-0.09 vs. $0.09-0.14 per task) [DEV Community]. For a 3-step task, this overhead is proportionally enormous — nearly doubling token spend for negligible accuracy gain. For a 20-step task, the same fixed planning cost becomes a small fraction of total spend while preventing compounding errors downstream.

ReWOO, which front-loads all planning before any tool calls, demonstrates this scaling property clearly: across six benchmarks it reduces token usage by 64% while improving accuracy by 4.4% absolute vs. ReAct [ReWOO paper / IBM]. The mechanism is that ReAct pays for context accumulation at every step (every subsequent tool call carries the full prior conversation), while ReWOO pays once for a plan and then executes cheaply. For a 10-tool-call task, ReAct requires 11 LLM calls vs. ReWOO's 2 (plan + integrate) — an 82% reduction in model invocations [IBM Think]. The planning phase is not overhead relative to total execution — it *replaces* the per-step reasoning overhead that ReAct accumulates.

### 2. When to Invoke Planning: Adaptive Thresholds Beat Fixed Rules

The clearest empirical finding from the "Learning When to Plan" paper is a Goldilocks effect: planning at every step degrades long-horizon performance while never planning limits it; an intermediate, adaptive frequency substantially outperforms both extremes [arxiv 2509.03581]. This is not a fixed complexity threshold but a dynamic signal — plans become stale as environments evolve (plan drift), and frequent replanning with imperfect plans causes behavioral instability (oscillation and backtracking). The optimal planning frequency learned through RL was to plan *less* often but *more concisely* than naively trained agents.

Production systems have converged on a routing pattern: classify incoming task complexity and send simple tasks directly to execution (no planning call) while routing complex or multi-step tasks through a planning tier [Stevens Online]. The practical signals that trigger planning are: (a) multiple interdependent steps, (b) high ambiguity in the instruction, (c) long-horizon execution where early mistakes compound, or (d) tasks requiring explicit state tracking across many tool calls. Single-objective tasks with few steps, or tasks where each step is highly contingent on the previous result, do not benefit from upfront planning.

### 3. Lightweight vs. Heavy Planning: 200 Tokens Captures Most of the Benefit

The strongest evidence for lightweight planning ROI comes from agentic plan caching [OpenReview n4V3MSqK77]: using lightweight models to adapt cached plan *templates* (structured but thin) into task-specific plans reduces serving costs by 50.31% and latency by 27.28% while maintaining 96.61% of full heavy-planning performance. This 3.4% performance gap from replacing detailed bespoke plans with lightweight template-adapted plans is the best direct quantification found of the lightweight-vs-heavy tradeoff.

Similarly, Plan-and-Act demonstrates that a simple 2-agent architecture (lightweight planner + executor) achieves state-of-the-art on WebArena-Lite (57.58%), outperforming 6-agent systems with heavier planning machinery [arxiv 2503.09572]. The key insight is that planning quality matters more than planning *volume*: a high-quality lightweight plan improved executor performance by 34.39% even when the executor itself was untrained. Verbose plans were not required; structured, correct plans were. The implication for a 200-token vs. 2000-token planning question is that most of the benefit is captured by structure and correctness, not length — assuming the task is not so complex that 200 tokens cannot represent its full structure.

### 4. For Picobot's L3-Ambiguous Use Case: Lightweight Interpretation Suffices

The L3 case ("Process the data files and generate a summary report") is not a planning problem in the plan-and-execute sense — it is an *interpretation* problem: the agent needs to state its reading of underspecified terms before committing to execution. Research on structured clarification for LLM agents is directly applicable here. Ask-when-Needed (AwN) improved question-asking ability on missing-information tasks from 52% to 90%, and SAGE-Agent achieved 7-39% higher coverage on ambiguous tasks while reducing clarification questions by 1.5-2.7x vs. prompting baselines [AwN paper; OpenReview dc8ebScygC].

The critical distinction for picobot is that a clarification-style pre-flight ("I interpret this task as X; I will do Y") is far cheaper than a full planning call. It requires only one inference pass and generates ~100-200 tokens — a negligible fraction of a multi-step task's total token budget. The research evidence suggests this lightweight interpretation step is sufficient for L3-ambiguous tasks because: (a) the task itself is not long-horizon (3-5 steps maximum), (b) the ambiguity is in *intent*, not *execution strategy* — once the agent commits to an interpretation, execution is straightforward, and (c) the cost of wrong interpretation propagated through execution (wasted 20+ steps) vastly exceeds the cost of the pre-flight (1 step). A 200-token interpretation statement is the appropriate instrument; a 2000-token detailed spec would be overkill for a 5-step task and would add latency without commensurate benefit.

### 5. Always-On Lightweight vs. Optional Heavy: The Case for a Small Always-On Pre-Flight

The Goldilocks planning research and the routing pattern evidence together point to the same design: a cheap always-on first step that classifies/interprets, followed by optional heavy planning only when the task exceeds a complexity threshold. For picobot's L3 eval specifically, the ~67% success rate with AGENTS.md prompting alone suggests the agent is executing a plausible interpretation but not *confirming* it — the lightweight pre-flight ("I interpret X as...") would close this gap with minimal overhead. For a 5-step task at $0.03-0.05 per full execution, a 200-token interpretation preamble adds less than 2% to token cost but could push success rate from 67% to 90%+ based on analogous AwN results.

## Sources

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://github.com/billxbf/ReWOO | ReWOO: Decoupling Reasoning from Observations (GitHub) | 2 | Yes — specific token reduction numbers (64%, 5x on HotpotQA) |
| 2 | https://dev.to/jamesli/react-vs-plan-and-execute-a-practical-comparison-of-llm-agent-patterns-4gh9 | ReAct vs Plan-and-Execute: A Practical Comparison | 3 | Partially — practitioner benchmark with specific numbers but methodology unclear |
| 3 | https://openreview.net/forum?id=n4V3MSqK77 | Agentic Plan Caching: Test-Time Memory for Fast and Cost-Efficient LLM Agents | 1 | Yes — 50.31% cost reduction, 96.61% performance retention for lightweight plans |
| 4 | https://arxiv.org/html/2509.03581v1 | Learning When to Plan: Efficiently Allocating Test-Time Compute for LLM Agents | 1 | Yes — Goldilocks effect; adaptive planning beats always-on or never |
| 5 | https://openreview.net/forum?id=1bUeVB3fov | How Do Coding Agents Spend Your Money? Analyzing Token Consumptions | 1 | Yes — input tokens dominate; high variance; prediction hard |
| 6 | https://openreview.net/forum?id=dc8ebScygC | Structured Uncertainty Guided Clarification for LLM Agents | 1 | Yes — 7-39% coverage gain on ambiguous tasks; fewer clarification questions |
| 7 | https://arxiv.org/html/2409.00557v3 | Learning to Ask: When LLM Agents Meet Unclear Instruction (AwN) | 1 | Yes — 52% → 90% question-asking ability; direct picobot analogue |
| 8 | https://arxiv.org/html/2503.09572v3 | Plan-and-Act: Improving Planning of Agents for Long-Horizon Tasks | 1 | Yes — lightweight 2-agent planner beats 6-agent systems; SOTA WebArena-Lite |
| 9 | https://online.stevens.edu/blog/hidden-economics-ai-agents-token-costs-latency/ | The Hidden Economics of AI Agents: Managing Token Costs and Latency | 2 | Yes — routing patterns; cost of reflexion loops; planning vs reactive framing |
| 10 | https://www.ibm.com/think/topics/rewoo | What is ReWOO? — IBM Think | 2 | Yes — 82% LLM call reduction for 10-tool tasks |
| 11 | https://arxiv.org/html/2506.04301v1 | The Cost of Dynamic Reasoning: Demystifying AI Agents | 1 | Partial — LLMCompiler analysis; DAG planning tradeoffs but no specific numbers |
| 12 | https://www.wollenlabs.com/blog-posts/navigating-modern-llm-agent-architectures-multi-agents-plan-and-execute-rewoo-tree-of-thoughts-and-react | Navigating Modern LLM Agent Architectures | 3 | Partial — conceptual comparison ReAct/ReWOO/Plan-and-Execute |
| 13 | https://arxiv.org/abs/2305.18323 | ReWOO: Decoupling Reasoning from Observations (paper) | 1 | Yes — 64% token reduction, 4.4% accuracy gain across 6 benchmarks |

## Evaluation

**Confidence**: Medium

**Satisfactorily Explored**: partially

**Reasoning**: The four research questions are answered with good empirical grounding from peer-reviewed sources (ReWOO, Plan-and-Act, plan caching, AwN, SAGE-Agent). The key quantitative anchors are solid: 64% token reduction for structured upfront planning vs. ReAct, 96.6% performance retention for lightweight-vs-heavy planning, 7-39% coverage gain from structured clarification on ambiguous tasks. However, two gaps remain: (1) no experiment directly compares a 200-token interpretation preamble vs. a 2000-token spec in an agentic eval — the lightweight recommendation is inferred from multiple proxy results rather than a single definitive comparison; (2) picobot's specific L3-ambiguous scenario (open-ended instruction, no live user to answer clarifications) is not an exact match for any paper found — the AwN and SAGE results are for interactive clarification, whereas picobot needs a *self-clarification* pattern where the agent states its interpretation unilaterally and proceeds. This distinction matters and should be noted when applying these findings.
