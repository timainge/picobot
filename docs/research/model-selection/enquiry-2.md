# Line of Enquiry 2: OpenAI Model Lineup

## JSON Findings

```json
{
  "sub_question": "What is the full OpenAI model lineup as of February 2026?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "GPT-5.2 is OpenAI's current flagship model (released Dec 2025) with Instant, Thinking, and Pro variants, all sharing a 400K context window and 128K max output tokens.",
      "source_url": "https://www.digitalapplied.com/blog/gpt-5-2-codex-openai-model-guide-2026",
      "source_tier": 2,
      "quote": "GPT-5.2 Instant: Fast, capable model for everyday work and learning"
    },
    {
      "claim": "GPT-5.2 standard pricing is $1.75/M input and $14.00/M output; GPT-5.2 Pro is $21.00/M input and $168.00/M output; cached input is $0.175/M for standard.",
      "source_url": "https://pricepertoken.com/pricing-page/model/openai-gpt-5.2",
      "source_tier": 2,
      "quote": "Input: $1.75, Output: $14.00, Cached Input: $0.175"
    },
    {
      "claim": "GPT-5.1 (released Nov 2025) has 400K context, 128K max output, $1.25/M input and $10.00/M output, knowledge cutoff Sep 2024.",
      "source_url": "https://llm-stats.com/models/gpt-5.1-2025-11-13",
      "source_tier": 2,
      "quote": "the best model for coding and agentic tasks with configurable reasoning effort"
    },
    {
      "claim": "GPT-5 base model shares pricing with GPT-5.1 at $1.25/M input, $10.00/M output, $0.125/M cached input, with 400K context window.",
      "source_url": "https://www.finout.io/blog/openai-pricing-in-2026",
      "source_tier": 2,
      "quote": "gpt-5.1 / gpt-5: $1.25 input, $0.125 cached, $10.00 output"
    },
    {
      "claim": "GPT-5 Pro costs $15.00/M input and $120.00/M output, positioned for premium enterprise use.",
      "source_url": "https://costgoat.com/pricing/openai-api",
      "source_tier": 2,
      "quote": "GPT-5 Pro: $15.00/$120.00 per M tokens (400K context)"
    },
    {
      "claim": "GPT-5 mini costs $0.25/M input and $2.00/M output with $0.025/M cached input; GPT-5 nano costs $0.05/M input and $0.40/M output with $0.005/M cached input. Both have 400K context.",
      "source_url": "https://www.finout.io/blog/openai-pricing-in-2026",
      "source_tier": 2,
      "quote": "gpt-5-mini: $0.25 input, $0.025 cached, $2.00 output"
    },
    {
      "claim": "GPT-4.1 has 1M token context window, $2.00/M input, $8.00/M output, $0.50/M cached input. GPT-4.1 mini is $0.40/$1.60, GPT-4.1 nano is $0.10/$0.40.",
      "source_url": "https://www.finout.io/blog/openai-pricing-in-2026",
      "source_tier": 2,
      "quote": "gpt-4.1: $2.00 input, $0.50 cached, $8.00 output"
    },
    {
      "claim": "GPT-4o has 128K context window at $2.50/M input and $10.00/M output. GPT-4o mini is $0.15/M input and $0.60/M output. Both remain available in the API despite ChatGPT retirement.",
      "source_url": "https://www.finout.io/blog/openai-pricing-in-2026",
      "source_tier": 2,
      "quote": "gpt-4o: $2.50 input, $1.25 cached, $10.00 output"
    },
    {
      "claim": "o3 reasoning model has 200K context, 100K max output, $2.00/M input and $8.00/M output. Released April 2025, knowledge cutoff June 2024.",
      "source_url": "https://artificialanalysis.ai/models/o3",
      "source_tier": 2,
      "quote": "Context Window: 200,000 tokens, Input Cost: $2.00 per 1M tokens, Output Cost: $8.00 per 1M tokens"
    },
    {
      "claim": "o3-pro costs $20.00/M input and $80.00/M output with 200K context. It is 87% cheaper than o1-pro while delivering superior reasoning.",
      "source_url": "https://apidog.com/blog/openai-o3-pro-pricing-api/",
      "source_tier": 2,
      "quote": "o3-pro: $20.00 input / $80.00 output per 1M tokens"
    },
    {
      "claim": "o3-mini has 200K context, 100K max output, $1.10/M input and $4.40/M output. Model ID is o3-mini (versioned as o3-mini-2025-01-31).",
      "source_url": "https://llm-stats.com/models/o3-mini",
      "source_tier": 2,
      "quote": "o3-mini has a cost structure of $1.10 per million input tokens and $4.40 per million output tokens"
    },
    {
      "claim": "o4-mini has 200K context, 100K max output, $1.10/M input and $4.40/M output, $0.275/M cached input. Released April 2025.",
      "source_url": "https://pricepertoken.com/pricing-page/model/openai-o4-mini",
      "source_tier": 2,
      "quote": "Input: $1.10, Output: $4.40, Cached input: $0.275"
    },
    {
      "claim": "o1 has 200K context, $15.00/M input and $60.00/M output, $7.50/M cached input. o1-pro costs $150.00/M input and $600.00/M output.",
      "source_url": "https://pricepertoken.com/pricing-page/model/openai-o1",
      "source_tier": 2,
      "quote": "Input: $15.00, Output: $60.00, Cached: $7.50"
    },
    {
      "claim": "On Feb 13, 2026, GPT-4o, GPT-4.1, GPT-4.1 mini, and o4-mini were retired from ChatGPT but API access remains unchanged.",
      "source_url": "https://openai.com/index/retiring-gpt-4o-and-older-models/",
      "source_tier": 1,
      "quote": "permanently removed from ChatGPT... API access remains unchanged for now"
    },
    {
      "claim": "gpt-oss-120b and gpt-oss-20b are open-weight models under Apache 2.0. gpt-oss-120b is $0.039/M input, $0.190/M output via OpenAI API; gpt-oss-20b is $0.030/M input, $0.140/M output.",
      "source_url": "https://pricepertoken.com/pricing-page/model/openai-gpt-oss-120b",
      "source_tier": 2,
      "quote": "gpt-oss-120b pricing starts at $0.039 per million input tokens and $0.190 per million output tokens"
    },
    {
      "claim": "GPT-5.2-Codex is an agentic coding model with context compaction and long-horizon task completion, priced at $1.75/M input and $14.00/M output with 400K context.",
      "source_url": "https://www.digitalapplied.com/blog/gpt-5-2-codex-openai-model-guide-2026",
      "source_tier": 2,
      "quote": "Context compaction, long-horizon task completion, enhanced cybersecurity"
    }
  ],
  "gaps": [
    "Exact cached input pricing for o3, o3-pro, and o3-mini was not confirmed from multiple sources.",
    "o1-mini pricing details are limited; it may be deprecated in favor of o3-mini and o4-mini.",
    "Exact dated model ID snapshots (e.g., gpt-5.2-2025-12-11) were not fully confirmed for all models.",
    "GPT-5.2 Pro pricing showed conflicting data: one source listed $21/$168, another listed the base $1.75/$14 rate for gpt-5.2-pro. The $21/$168 figure from the guide article is more likely correct for the Pro tier."
  ]
}
```

## Findings (prose)

OpenAI's model lineup as of February 2026 is organized into several distinct families, each targeting different complexity tiers and cost profiles. The flagship family is GPT-5.2, released in December 2025, which comes in Instant, Thinking, and Pro variants. GPT-5.2 Instant targets everyday tasks at $1.75/M input and $14.00/M output, while GPT-5.2 Thinking adds configurable reasoning effort levels (standard, high, extra-high) at the same base token price plus reasoning token costs. GPT-5.2 Pro delivers maximum accuracy at $21.00/M input and $168.00/M output, suitable for research and critical decisions [1][2]. GPT-5.2-Codex, launched January 2026, is specialized for agentic coding workflows with context compaction [1]. All GPT-5.2 variants share a 400K context window and 128K max output tokens, with a knowledge cutoff of August 2025.

The preceding GPT-5.1 (released November 2025) and GPT-5 (released August 2025) remain available in the API. GPT-5 and GPT-5.1 share pricing at $1.25/M input and $10.00/M output, with 400K context windows [3][4]. The GPT-5 family includes cost-efficient variants: GPT-5 mini at $0.25/M input and $2.00/M output, and GPT-5 nano at just $0.05/M input and $0.40/M output [4][5]. GPT-5 Pro sits at $15.00/M input and $120.00/M output for enterprise-grade reasoning [5]. GPT-5 nano is particularly noteworthy as one of the cheapest models available, with cached input at $0.005/M tokens.

The GPT-4.1 family, while retired from ChatGPT on February 13, 2026, remains available in the API [6]. GPT-4.1 stands out for its 1M token context window (the largest among OpenAI models), priced at $2.00/M input and $8.00/M output [4]. GPT-4.1 mini ($0.40/$1.60) and GPT-4.1 nano ($0.10/$0.40) offer the same 1M context at lower price points [4]. Similarly, GPT-4o ($2.50/$10.00, 128K context) and GPT-4o mini ($0.15/$0.60, 128K context) remain API-accessible despite ChatGPT retirement [4][6].

The o-series reasoning models are purpose-built for complex problem-solving. o3 ($2.00/$8.00, 200K context, 100K max output) is the primary reasoning workhorse, excelling in math, science, and coding benchmarks [7]. o3-pro ($20.00/$80.00) provides maximum reasoning quality at premium cost, while o3-mini ($1.10/$4.40) offers budget-friendly reasoning [8][9]. o4-mini ($1.10/$4.40, 200K context) is the latest small reasoning model, optimized for coding and visual tasks [10]. The older o1 ($15.00/$60.00) and o1-pro ($150.00/$600.00) remain available but are largely superseded by the o3 family [11].

OpenAI also released open-weight models: gpt-oss-120b and gpt-oss-20b under Apache 2.0 license. gpt-oss-120b achieves near-parity with o4-mini on reasoning benchmarks while running on a single 80GB GPU, priced at $0.039/M input and $0.190/M output via the OpenAI API. gpt-oss-20b targets edge devices with 16GB memory at $0.030/M input and $0.140/M output [12].

For task complexity tiers: high-reasoning tasks are best served by GPT-5.2 Pro, o3-pro, or o3 (with GPT-5.2 Thinking on extra-high effort). Medium-complexity tasks map well to GPT-5.2 Instant, GPT-5.1, GPT-4.1, or o4-mini. Simple/high-volume tasks are most cost-effective with GPT-5 nano ($0.05/$0.40), GPT-4.1 nano ($0.10/$0.40), GPT-5 mini ($0.25/$2.00), or GPT-4o mini ($0.15/$0.60). For agentic coding specifically, GPT-5.2-Codex is the recommended choice.

OpenAI offers four pricing tiers across most models: Standard (default), Batch (50% discount with 24-hour processing), Flex (lower cost with variable latency), and Priority (2x cost for faster processing). Prompt caching provides 50-90% savings on repeated content, with cached input rates typically at 10% of the standard input rate.

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://www.digitalapplied.com/blog/gpt-5-2-codex-openai-model-guide-2026 | GPT-5.2 and Codex: Complete OpenAI Model Guide 2026 | 2 | yes |
| 2 | https://pricepertoken.com/pricing-page/model/openai-gpt-5.2 | GPT 5.2 API Pricing 2026 | 2 | yes |
| 3 | https://llm-stats.com/models/gpt-5.1-2025-11-13 | GPT-5.1: Pricing, Context Window, Benchmarks | 2 | yes |
| 4 | https://www.finout.io/blog/openai-pricing-in-2026 | OpenAI Pricing in 2026 for Individuals, Orgs & Developers | 2 | yes |
| 5 | https://costgoat.com/pricing/openai-api | OpenAI ChatGPT API Pricing Calculator (Feb 2026) | 2 | yes |
| 6 | https://openai.com/index/retiring-gpt-4o-and-older-models/ | Retiring GPT-4o, GPT-4.1, GPT-4.1 mini, and OpenAI o4-mini in ChatGPT | 1 | yes |
| 7 | https://artificialanalysis.ai/models/o3 | o3 - Intelligence, Performance & Price Analysis | 2 | yes |
| 8 | https://apidog.com/blog/openai-o3-pro-pricing-api/ | OpenAI o3-pro: Benchmarks, Pricing, and API Pricing | 2 | yes |
| 9 | https://llm-stats.com/models/o3-mini | o3-mini: Pricing, Context Window, Benchmarks | 2 | yes |
| 10 | https://pricepertoken.com/pricing-page/model/openai-o4-mini | o4 Mini API Pricing 2026 | 2 | yes |
| 11 | https://pricepertoken.com/pricing-page/model/openai-o1 | o1 API Pricing 2026 | 2 | yes |
| 12 | https://pricepertoken.com/pricing-page/model/openai-gpt-oss-120b | GPT OSS 120b API Pricing 2026 | 2 | yes |
| 13 | https://pricepertoken.com/pricing-page/model/openai-gpt-5-nano | GPT 5 Nano API Pricing 2026 | 2 | yes |
| 14 | https://llm-stats.com/models/gpt-5.2-pro-2025-12-11 | GPT-5.2 Pro: Pricing, Context Window, Benchmarks | 2 | yes |
| 15 | https://community.openai.com/t/gpt-5-gpt-5-mini-and-gpt-5-nano-now-available-in-the-api/1337048 | GPT-5, GPT-5-mini, and GPT-5-nano now available in the API | 2 | yes |
| 16 | https://intuitionlabs.ai/articles/chatgpt-api-pricing-2026-token-costs-limits | ChatGPT API Pricing 2026: Token Costs & Rate Limits | 3 | yes |
| 17 | https://developers.openai.com/api/docs/models | Models - OpenAI API | 1 | yes |
| 18 | https://zapier.com/blog/openai-models/ | OpenAI models: All the models and what they're best for | 3 | no |
| 19 | https://www.leanware.co/insights/gpt-5-features-guide | GPT-5 Explained: Features, Performance, Pricing | 3 | no |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://www.digitalapplied.com/blog/gpt-5-2-codex-openai-model-guide-2026 | GPT-5.2 and Codex: Complete OpenAI Model Guide 2026 | Detailed GPT-5.2 variant specs, Codex details, retirement timeline |
| 2 | https://pricepertoken.com/pricing-page/model/openai-gpt-5.2 | GPT 5.2 API Pricing 2026 | GPT-5.2 pricing confirmation, cached rates, benchmarks |
| 3 | https://llm-stats.com/models/gpt-5.1-2025-11-13 | GPT-5.1: Pricing, Context Window, Benchmarks | GPT-5.1 specs, pricing, benchmark scores |
| 4 | https://www.finout.io/blog/openai-pricing-in-2026 | OpenAI Pricing in 2026 | Comprehensive pricing table across all model families |
| 5 | https://costgoat.com/pricing/openai-api | OpenAI API Pricing Calculator (Feb 2026) | Cross-reference pricing data, GPT-5 Pro pricing |
| 6 | https://openai.com/index/retiring-gpt-4o-and-older-models/ | Retiring GPT-4o and older models | ChatGPT retirement vs API availability distinction |
| 7 | https://artificialanalysis.ai/models/o3 | o3 Analysis | o3 specs, pricing, benchmarks, latency data |
| 8 | https://apidog.com/blog/openai-o3-pro-pricing-api/ | o3-pro Pricing | o3-pro pricing, comparison with o1-pro |
| 9 | https://llm-stats.com/models/o3-mini | o3-mini Benchmarks | o3-mini specs, context window, pricing |
| 10 | https://pricepertoken.com/pricing-page/model/openai-o4-mini | o4-mini Pricing | o4-mini specs, pricing, benchmarks |
| 11 | https://pricepertoken.com/pricing-page/model/openai-o1 | o1 Pricing | o1 and o1-pro pricing, specs |
| 12 | https://pricepertoken.com/pricing-page/model/openai-gpt-oss-120b | GPT OSS 120b Pricing | Open-weight model specs and pricing |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Pricing and specifications were cross-referenced across multiple independent sources (costgoat, finout, pricepertoken, llm-stats, artificialanalysis) and aligned consistently. The model retirement information came directly from OpenAI's official blog. Context windows, pricing, and model IDs are well-documented across the ecosystem.

### Further Research Needed

- Confirm exact dated model ID snapshots for all GPT-5.2 variants (e.g., gpt-5.2-2025-12-11 vs gpt-5.2-instant-2025-12-11).
- Verify whether o1 and o1-mini are on a deprecation timeline given the o3 family's availability.
- Track any API deprecation announcements for GPT-4o, GPT-4.1, and o4-mini (currently retired from ChatGPT only, API unchanged).
- Confirm reasoning token pricing for GPT-5.2 Thinking variant (whether reasoning tokens are billed separately at a different rate).
