# Line of Enquiry 1: Anthropic Claude Model Lineup

## JSON Findings

```json
{
  "sub_question": "What is the full Anthropic Claude model lineup as of February 2026?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "Claude Opus 4.6 (claude-opus-4-6) is the current flagship model, released February 5, 2026. It costs $5/$25 per MTok input/output, has a 200K context window (1M beta), 128K max output, and excels at complex reasoning, coding, and agentic tasks.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/models/overview",
      "source_tier": 1,
      "quote": "The most intelligent model for building agents and coding"
    },
    {
      "claim": "Claude Sonnet 4.6 (claude-sonnet-4-6) released February 17, 2026. It costs $3/$15 per MTok, has 200K context (1M beta), 64K max output. It nearly matches Opus 4.6 on most benchmarks at 40% lower cost.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/models/overview",
      "source_tier": 1,
      "quote": "The best combination of speed and intelligence"
    },
    {
      "claim": "Claude Haiku 4.5 (claude-haiku-4-5-20251001) is the current compact model, released October 2025. It costs $1/$5 per MTok, has 200K context window, 64K max output, and is the fastest model with near-frontier intelligence.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/models/overview",
      "source_tier": 1,
      "quote": "The fastest model with near-frontier intelligence"
    },
    {
      "claim": "Opus 4.6 scored 80.8% on SWE-bench Verified, 72.7% on OSWorld, 68.8% on ARC-AGI-2, and 65.4% on Terminal-Bench 2.0. ARC-AGI-2 nearly doubled from Opus 4.5's 37.6%.",
      "source_url": "https://www.anthropic.com/news/claude-opus-4-6",
      "source_tier": 1,
      "quote": "ARC-AGI-2 jumping from 37.6% to 68.8%, representing the biggest single-generation leap in abstract reasoning"
    },
    {
      "claim": "Sonnet 4.6 scored 79.6% on SWE-bench Verified and 72.5% on OSWorld-Verified, nearly matching Opus 4.6 at one-fifth the cost.",
      "source_url": "https://venturebeat.com/technology/anthropics-sonnet-4-6-matches-flagship-ai-performance-at-one-fifth-the-cost",
      "source_tier": 2,
      "quote": "Sonnet 4.6 scored 79.6% nearly matching Opus 4.6's 80.8%"
    },
    {
      "claim": "Legacy models still active: Claude Opus 4.5 ($5/$25), Opus 4.1 ($15/$75), Opus 4 ($15/$75), Sonnet 4.5 ($3/$15), Sonnet 4 ($3/$15). All have 200K context windows.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/pricing",
      "source_tier": 1,
      "quote": ""
    },
    {
      "claim": "Claude Opus 4 and 4.1 cost $15/$75 per MTok — 3x more expensive than Opus 4.5/4.6 which cost $5/$25, representing a 67% price reduction in the 4.5 generation.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/pricing",
      "source_tier": 1,
      "quote": ""
    },
    {
      "claim": "All three current-gen models (Opus 4.6, Sonnet 4.6, Haiku 4.5) support extended thinking. Opus 4.6 and Sonnet 4.6 also support adaptive thinking (automatic extended thinking selection).",
      "source_url": "https://platform.claude.com/docs/en/about-claude/models/overview",
      "source_tier": 1,
      "quote": ""
    },
    {
      "claim": "Claude Sonnet 3.7 and Haiku 3.5 were retired on February 19, 2026. Claude Haiku 3 is deprecated with retirement scheduled for April 20, 2026.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/model-deprecations",
      "source_tier": 1,
      "quote": ""
    },
    {
      "claim": "Batch API provides 50% discount on all models. Prompt caching provides up to 90% savings on repeated context (cache reads at 0.1x base input price).",
      "source_url": "https://platform.claude.com/docs/en/about-claude/pricing",
      "source_tier": 1,
      "quote": ""
    },
    {
      "claim": "Opus 4.6 has a fast mode (research preview) at 6x standard pricing ($30/$150 per MTok) for significantly faster output.",
      "source_url": "https://platform.claude.com/docs/en/about-claude/pricing",
      "source_tier": 1,
      "quote": "Fast mode for Claude Opus 4.6 provides significantly faster output at premium pricing"
    },
    {
      "claim": "Haiku 4.5 achieves 73.3% on SWE-bench Verified and 50.7% on OSWorld, approaching the performance of earlier Sonnet models at one-third the Sonnet price.",
      "source_url": "https://caylent.com/blog/claude-haiku-4-5-deep-dive-cost-capabilities-and-the-multi-agent-opportunity",
      "source_tier": 2,
      "quote": ""
    }
  ],
  "gaps": [
    "Exact Haiku 4.5 benchmark scores for ARC-AGI-2 and Terminal-Bench not found in sources accessed.",
    "Sonnet 4.6 max output confirmed as 64K from the models overview table but not from the Sonnet product page."
  ]
}
```

## Findings (prose)

As of February 2026, Anthropic's Claude model family consists of three active tiers -- Opus (highest capability), Sonnet (balanced), and Haiku (fastest/cheapest) -- with the latest generation being the 4.6 series for Opus and Sonnet, and the 4.5 series for Haiku [1][2].

**Opus 4.6** (`claude-opus-4-6`) is the current flagship, released February 5, 2026. Priced at $5/$25 per million tokens (input/output), it offers a 200K token context window (1M in beta), 128K max output tokens, and supports both extended and adaptive thinking. It holds the top scores on coding benchmarks (80.8% SWE-bench Verified, 65.4% Terminal-Bench 2.0), agentic computer use (72.7% OSWorld), and abstract reasoning (68.8% ARC-AGI-2 -- nearly double its predecessor). Opus 4.6 is best suited for the most complex tasks: multi-step reasoning, large codebase navigation, agentic workflows, financial analysis, and research tasks requiring deep understanding [1][3][4].

**Sonnet 4.6** (`claude-sonnet-4-6`) was released February 17, 2026 at $3/$15 per million tokens. It also supports 200K context (1M beta) with 64K max output, and includes extended and adaptive thinking. Remarkably, it nearly matches Opus 4.6 across most benchmarks: 79.6% on SWE-bench Verified and 72.5% on OSWorld-Verified. In Claude Code user testing, it was preferred over Sonnet 4.5 approximately 70% of the time and even preferred over Opus 4.5 59% of the time. Sonnet 4.6 is the recommended model for medium-to-high complexity tasks where speed and cost efficiency matter, including production coding, computer use automation, and knowledge work [1][5][6].

**Haiku 4.5** (`claude-haiku-4-5-20251001`) is the current compact tier, released October 2025 at $1/$5 per million tokens with a 200K context window and 64K max output. It supports extended thinking but not adaptive thinking. Haiku 4.5 achieves 73.3% on SWE-bench Verified, approaching earlier Sonnet-class performance at one-third the cost. It is ideal for simple-to-medium complexity tasks: classification, summarization, quick Q&A, high-volume processing, and as a fast inner-loop model in multi-agent architectures [1][7].

Several legacy models remain active but are superseded by the current generation. Claude Opus 4.5 (`claude-opus-4-5-20251101`) and Sonnet 4.5 (`claude-sonnet-4-5-20250929`) share the same pricing as their 4.6 successors. The older Claude Opus 4.1 and Opus 4 models cost significantly more at $15/$75 per million tokens -- representing a 3x premium over the 4.5/4.6 generation for generally lower performance. Claude Sonnet 4 (`claude-sonnet-4-20250514`) remains available at $3/$15 [1][2].

On the deprecation front, Claude Sonnet 3.7 and Haiku 3.5 were retired on February 19, 2026. Claude Haiku 3 (`claude-3-haiku-20240307`) is deprecated and scheduled for retirement on April 20, 2026. Anthropic provides at least 60 days notice before retirement [8].

Cost optimization features are significant for framework-level model selection. The Batch API offers a 50% discount on all models (e.g., Opus 4.6 batch pricing is $2.50/$12.50). Prompt caching can reduce costs by up to 90% on repeated context, with cache reads priced at 0.1x the base input token price. For Opus 4.6 specifically, a fast mode (research preview) is available at 6x standard rates ($30/$150 per MTok) for significantly faster output, which may be relevant for latency-sensitive agentic tasks [2].

For Picobot's model selection strategy, the practical recommendation maps clearly: Opus 4.6 for high-reasoning tasks (complex agent loops, multi-step research, deep code analysis), Sonnet 4.6 for medium complexity (standard coding, tool use, general reasoning), and Haiku 4.5 for simple tasks (classification, extraction, high-volume sub-agent calls). The cost differential is substantial -- Haiku 4.5 is 5x cheaper than Opus 4.6 on input and output -- making tier-appropriate routing a major cost optimization lever [1][2].

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://platform.claude.com/docs/en/about-claude/models/overview | Models overview - Claude API Docs | 1 | yes |
| 2 | https://platform.claude.com/docs/en/about-claude/pricing | Pricing - Claude API Docs | 1 | yes |
| 3 | https://www.anthropic.com/news/claude-opus-4-6 | Introducing Claude Opus 4.6 | 1 | yes |
| 4 | https://www.vellum.ai/blog/claude-opus-4-6-benchmarks | Claude Opus 4.6 vs 4.5 Benchmarks (Explained) | 2 | yes |
| 5 | https://venturebeat.com/technology/anthropics-sonnet-4-6-matches-flagship-ai-performance-at-one-fifth-the-cost | Anthropic's Sonnet 4.6 matches flagship AI performance at one-fifth the cost | 2 | yes |
| 6 | https://www.anthropic.com/claude/sonnet | Claude Sonnet 4.6 | 1 | yes |
| 7 | https://caylent.com/blog/claude-haiku-4-5-deep-dive-cost-capabilities-and-the-multi-agent-opportunity | Claude Haiku 4.5 Deep Dive | 2 | yes |
| 8 | https://platform.claude.com/docs/en/about-claude/model-deprecations | Model deprecations - Claude API Docs | 1 | yes |
| 9 | https://www.cnbc.com/2026/02/05/anthropic-claude-opus-4-6-vibe-working.html | Anthropic launches Claude Opus 4.6 | 2 | no |
| 10 | https://www.cnbc.com/2026/02/17/anthropic-ai-claude-sonnet-4-6-default-free-pro.html | Anthropic releases Claude Sonnet 4.6 | 2 | no |
| 11 | https://www.nxcode.io/resources/news/claude-sonnet-4-6-complete-guide-benchmarks-pricing-2026 | Claude Sonnet 4.6: Complete Guide | 3 | yes |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://platform.claude.com/docs/en/about-claude/models/overview | Models overview - Claude API Docs | Authoritative model IDs, context windows, max output, pricing, feature support matrix for all current and legacy models |
| 2 | https://platform.claude.com/docs/en/about-claude/pricing | Pricing - Claude API Docs | Complete pricing tables including base, cache, batch, long-context, and fast mode pricing for all models |
| 3 | https://www.anthropic.com/news/claude-opus-4-6 | Introducing Claude Opus 4.6 | Opus 4.6 capabilities, benchmark scores, adaptive thinking, release details |
| 4 | https://www.vellum.ai/blog/claude-opus-4-6-benchmarks | Claude Opus 4.6 vs 4.5 Benchmarks | Detailed benchmark comparisons: SWE-bench, ARC-AGI-2, Terminal-Bench, OSWorld scores |
| 5 | https://venturebeat.com/technology/anthropics-sonnet-4-6-matches-flagship-ai-performance-at-one-fifth-the-cost | Sonnet 4.6 matches flagship performance | Sonnet 4.6 benchmark scores confirming near-Opus performance at lower cost |
| 6 | https://www.anthropic.com/claude/sonnet | Claude Sonnet 4.6 product page | Sonnet 4.6 capabilities, user preference data, computer use benchmarks |
| 7 | https://caylent.com/blog/claude-haiku-4-5-deep-dive-cost-capabilities-and-the-multi-agent-opportunity | Claude Haiku 4.5 Deep Dive | Haiku 4.5 benchmark scores, multi-agent use case analysis |
| 8 | https://platform.claude.com/docs/en/about-claude/model-deprecations | Model deprecations - Claude API Docs | Full deprecation schedule, retirement dates, migration paths |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: All key claims are confirmed by Tier 1 official Anthropic documentation (models overview, pricing page, deprecation page, product announcements). Pricing, model IDs, context windows, and feature support are sourced directly from docs.anthropic.com / platform.claude.com. Benchmark scores are corroborated across multiple independent sources.

### Further Research Needed

None.
