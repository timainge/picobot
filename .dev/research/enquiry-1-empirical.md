# Enquiry 1: Empirical Evidence — Planning Phase vs. Direct ReAct

## Key Findings (JSON)

```json
{
  "confidence": "high",
  "findings": [
    {
      "claim": "Plan-and-Act (2025) shows adding an explicit planning module improved WebArena-Lite success from 36.97% (no planner) to 53.94% with dynamic replanning — a +17 pp gain. A quality planner alone paired with an untrained executor achieved 44.24%, a +34.39 pp gain over the unplanned baseline.",
      "source_url": "https://arxiv.org/html/2503.09572v3",
      "source_tier": 1
    },
    {
      "claim": "LATS (Language Agent Tree Search, ICML 2024) outperforms plain ReAct by +26.9 pp on HumanEval (GPT-3.5: 83.8% vs 56.9%), +14.1 pp on MBPP (81.1% vs 67.0%), +6 pp success on WebShop (38.0% vs 32.0%), and +31 pp on HotPotQA (63% vs 32%). LATS wraps search/planning around ReAct-style execution.",
      "source_url": "https://arxiv.org/html/2310.04406v3",
      "source_tier": 1
    },
    {
      "claim": "Pre-Act (2025) shows multi-step pre-execution planning improves goal completion from 32% (GPT-4 + ReAct) to 64% (GPT-4 + Pre-Act) on conversational function-calling tasks, and improves action recall by 102% on proprietary complex tool-use dataset and 70% on Almita. Gains largest on multi-turn, consecutive tool-call scenarios.",
      "source_url": "https://arxiv.org/html/2505.09970v2",
      "source_tier": 1
    },
    {
      "claim": "ReWOO (2023) achieves ~5x token reduction over ReAct (HotpotQA: ~2,000 tokens vs 9,795) with +4% accuracy improvement (42.4% vs 40.8%) by decoupling full upfront plan generation from tool execution. Advantage is primarily efficiency, not accuracy.",
      "source_url": "https://arxiv.org/abs/2305.18323",
      "source_tier": 1
    },
    {
      "claim": "Plan-and-Solve (Wang et al., ACL 2023) shows PS+ prompting ('devise a plan first') consistently outperforms Zero-shot-CoT across 10 datasets covering math, commonsense, and symbolic reasoning 'by a large margin,' reducing missing-step errors (~12% of CoT errors) and calculation errors (~7%).",
      "source_url": "https://aclanthology.org/2023.acl-long.147/",
      "source_tier": 1
    },
    {
      "claim": "METR's time-horizon data shows AI agents achieve near-100% success on tasks taking humans <4 minutes but <10% success on tasks taking >4 hours. Claude 3.7 Sonnet hits ~50% on 1-hour tasks. The primary bottleneck identified is 'stringing together longer sequences of actions' — not knowledge gaps — which is exactly the failure mode planning addresses.",
      "source_url": "https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/",
      "source_tier": 1
    },
    {
      "claim": "A 2025 empirical study of 7 agent frameworks on SWE-bench-style tasks found that multi-agent architectures with explicit planning agents underperformed single-agent systems despite higher planning token spend (AgentOrchestra's Planning agent consumed 67.2% of tokens). Root causes: information overload, overthinking, inter-agent hallucination propagation.",
      "source_url": "https://arxiv.org/html/2511.00872v1",
      "source_tier": 1
    },
    {
      "claim": "Tree of Thoughts (NeurIPS 2023) and LATS demonstrate that tree-search over thought/action candidates improves complex reasoning, but the gains primarily come from exploring multiple paths (backtracking, not just pre-planning). ToT achieves 20% on Game of 24 vs LATS's 44%, suggesting tree search over plans beats pre-set linear plans.",
      "source_url": "https://arxiv.org/html/2310.04406v3",
      "source_tier": 1
    }
  ],
  "gaps": [
    "No published direct A/B ablation on a single agent isolating only the pre-execution planning prompt vs plain ReAct on SWE-bench verified (most SWE-bench top agents don't publish planning ablations)",
    "METR HCAST does not publish task-by-task planning strategy data — time-horizon correlation is observed but causal mechanism (planning vs other) is not isolated",
    "Plan-and-Solve tested only reasoning tasks (math, commonsense, symbolic), not interactive tool-use agents — generalizability to agentic loops is inferred, not proven",
    "The negative result (multi-agent planning overhead hurting performance) is from only one study; more systematic ablations across task types are needed",
    "No published evidence for picobot-class short-horizon tasks (single message, minutes of work) — most planning gains observed on 30-minute to multi-hour task horizons"
  ]
}
```

## Findings (prose)

### Planning phase improvements are real but task-horizon-dependent

The strongest empirical evidence comes from Plan-and-Act (arxiv 2503.09572, 2025), which directly ablated the planner module on WebArena-Lite. Removing the planner entirely dropped success from 53.94% to 36.97% — a 17 percentage point gap on a 165-task real-world web navigation benchmark. More strikingly, swapping in a quality planner with a completely untrained executor still achieved 44.24%, suggesting the plan itself carries substantial informational value independent of executor fine-tuning. This is one of the cleanest plan-vs-no-plan ablations in the recent literature.

### LATS quantifies the ceiling of planning-augmented ReAct

The Language Agent Tree Search paper (ICML 2024, arxiv 2310.04406) provides the largest cross-benchmark dataset for this comparison. LATS wraps Monte Carlo Tree Search around ReAct-style reasoning, effectively running structured planning over possible action sequences rather than committing to a single chain. Against plain ReAct using the same GPT-3.5 model: HumanEval went from 56.9% to 83.8% (+26.9 pp), MBPP from 67.0% to 81.1% (+14.1 pp), HotPotQA from 32% to 63% (+31 pp), and WebShop success from 32% to 38% (+6 pp). The pattern is consistent — the gains are largest on tasks requiring multi-step reasoning with intermediate dependencies (HotPotQA, programming), and smallest on tasks requiring real-world action efficiency (WebShop). Importantly, LATS beats ReAct "even when sampling the same number of trajectories," confirming the gain comes from structured exploration, not just more compute.

### Pre-Act shows the largest per-task planning gains on tool-calling tasks

Pre-Act (arxiv 2505.09970, 2025) is closest to the picobot use case: a conversational agent making sequential tool calls. Adding pre-execution multi-step planning raised goal completion from 32% (GPT-4 + ReAct baseline) to 64% (GPT-4 + Pre-Act) — a doubling on end-to-end task success. Action recall improved 102% on complex scenarios involving exception handling and consecutive tool calls. The paper explicitly identifies multi-turn, chained tool calls as the condition where planning helps most. Single-step or independent tool-call tasks show smaller gains.

### ReWOO and Plan-and-Solve: efficiency and reasoning gains at lower compute cost

ReWOO (arxiv 2305.18323, 2023) demonstrated that generating the full plan upfront (rather than interleaving thought with observation) reduces token consumption ~5x with a modest +4% accuracy improvement on HotpotQA. This positions planning not just as an accuracy lever but as an efficiency lever — particularly relevant when tool calls are expensive or context window is a constraint. Plan-and-Solve (Wang et al., ACL 2023) found that adding "devise a plan" to zero-shot CoT reduced missing-step errors and calculation errors across 10 reasoning benchmarks, showing consistent but smaller gains (the paper does not directly test interactive agents, only reasoning chains).

### METR time-horizon data points to sequencing, not knowledge, as the bottleneck

METR's HCAST evaluation of frontier models (metr.org/time-horizons) shows success falls from near-100% on sub-4-minute tasks to under 10% on tasks taking humans more than 4 hours. METR explicitly notes that "AI agents often seem to struggle with stringing together longer sequences of actions more than they lack skills or knowledge needed to solve single steps." This is precisely the failure mode that pre-execution planning addresses — establishing an explicit action sequence before committing reduces the compounding error rate from greedy one-step-at-a-time decisions. The time-horizon data does not isolate planning as a causal factor, but it corroborates the mechanism.

### Counter-evidence: planning can hurt in multi-agent, token-rich settings

A 2025 study of 7 frameworks on code-centric SWE tasks (arxiv 2511.00872) found that multi-agent systems with dedicated planning agents (AgentOrchestra, OWL) underperformed single-agent systems despite the planning agent consuming 67.2% of tokens. Failure modes were overthinking (decision errors from information overload) and hallucination propagation across agent boundaries. This is an important boundary condition: planning overhead degrades performance when the planning agent itself is operating near context limits or when plan quality cannot be verified before execution commits. The implication for picobot is that a lightweight planning step is more likely to help than a heavy multi-agent planning layer.

## Sources

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://arxiv.org/html/2503.09572v3 | Plan-and-Act: Improving Planning of Agents for Long-Horizon Tasks | 1 | Yes — direct planning ablation, WebArena-Lite numbers |
| 2 | https://arxiv.org/html/2310.04406v3 | Language Agent Tree Search (LATS) Unifies Reasoning, Acting, and Planning | 1 | Yes — cross-benchmark comparison vs ReAct |
| 3 | https://arxiv.org/html/2505.09970v2 | Pre-Act: Multi-Step Planning and Reasoning Improves Acting in LLM Agents | 1 | Yes — goal completion doubling, tool-call scenarios |
| 4 | https://arxiv.org/abs/2305.18323 | ReWOO: Decoupling Reasoning from Observations for Efficient Augmented Language Models | 1 | Yes — token efficiency, HotpotQA accuracy delta |
| 5 | https://aclanthology.org/2023.acl-long.147/ | Plan-and-Solve Prompting (Wang et al., ACL 2023) | 1 | Yes — reasoning benchmark improvements, error analysis |
| 6 | https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/ | METR: Measuring AI Ability to Complete Long Tasks | 1 | Yes — time-horizon vs success correlation, bottleneck diagnosis |
| 7 | https://arxiv.org/html/2511.00872v1 | Comprehensive Empirical Evaluation of Agent Frameworks on Code-centric Tasks | 1 | Yes — negative result: multi-agent planning hurts |
| 8 | https://arxiv.org/abs/2310.04406 | LATS arxiv abstract | 1 | Redundant (see #2) |
| 9 | https://metr.org/blog/2025-07-14-how-does-time-horizon-vary-across-domains/ | METR: How Does Time Horizon Vary Across Domains? | 1 | Partial — domain variation, OSWorld execution vs planning |
| 10 | https://proceedings.neurips.ch/paper_files/paper/2023/file/271db9922b8d1f4dd7aaef84ed5ac703-Paper-Conference.pdf | Tree of Thoughts: Deliberate Problem Solving (NeurIPS 2023) | 1 | Partial — ToT benchmarks cited via LATS comparison |
| 11 | https://arxiv.org/abs/2308.03688 | AgentBench: Evaluating LLMs as Agents | 1 | Low — benchmark description, no planning ablation |
| 12 | https://github.com/AGI-Edgerunners/Plan-and-Solve-Prompting | Plan-and-Solve GitHub | 2 | Low — code only, results in paper |

## Evaluation

**Confidence**: High

**Satisfactorily Explored**: yes

**Reasoning**: Seven tier-1 sources (published papers or METR technical reports) provide direct empirical comparisons. The most important question — is there a measurable delta between plan-then-act and direct ReAct? — is answered affirmatively by Plan-and-Act (+17 pp), LATS (+14 to +31 pp depending on benchmark), Pre-Act (+32 pp goal completion), and ReWOO (+4% accuracy, +5x token efficiency). The conditions under which planning helps most are well-characterized: multi-step tasks requiring sequential dependent actions, longer time horizons, tool-chaining scenarios. The counter-evidence (multi-agent planning overhead hurting on SWE-bench) is also documented and represents a genuine boundary condition. The main gap is the absence of a direct ablation on picobot's exact task distribution (short-horizon, single-session, code + tool use), but the preponderance of evidence from related settings strongly supports a benefit from pre-execution planning on tasks of moderate to high complexity.
