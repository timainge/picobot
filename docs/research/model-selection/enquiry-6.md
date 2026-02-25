# Line of Enquiry 6: Cross-Model Benchmark Comparisons

## JSON Findings

```json
{
  "sub_question": "How do cloud API models compare to local models on major benchmarks as of February 2026?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    "Cloud API models (Claude Opus 4.6, GPT-5.2, Gemini 3 Pro) still lead on most benchmarks, but the gap has narrowed dramatically since 2024.",
    "On SWE-bench Verified, Claude Opus 4.5 leads at 80.9%, GPT-5.2 at 80.0%, while the best open-source models (Qwen 3.5 at 76.4%, Kimi K2.5 at ~70%, DeepSeek V3.1 at 66.0%) trail by 5-15 points.",
    "On the harder SWE-bench Pro, the gap is starker: Claude Opus 4.5 at 45.9%, Qwen3 Coder 480B at 38.7%, Kimi K2 at 27.7%, DeepSeek V3P2 at 15.6%, Llama 3.1 405B at 11.2%.",
    "On MMLU, the gap is nearly closed: Gemini 3 Pro 91.8, Claude Opus 4.6 91.0, DeepSeek V3.2 88.5, Qwen 3.5 88.5, Llama 4 Maverick 85.5.",
    "On GPQA Diamond (graduate-level reasoning), closed models lead significantly: GPT-5.2 93.2%, Gemini 3 Pro 91.9%, Claude Opus 4.6 91.3% vs DeepSeek V3.2 79.9%, Kimi K2.5 87.6, Qwen 3.5 88.4%.",
    "On MATH/AIME, closed reasoning models achieve near-perfect scores (GPT-5.2 100% AIME 2025, Claude Opus 4.6 100%), while open models are competitive but slightly behind (DeepSeek R1 96.6% MATH Level 5, Qwen3-Max 97.1%, DeepSeek V3.2 89.3% AIME 2025).",
    "On Chatbot Arena (human preference), Claude Opus 4.6 leads at 1505 Elo, with the top 5 dominated by closed models. Open models do not appear in the top 5.",
    "On LiveCodeBench (algorithmic coding), GLM-4.7 Thinking scores 89%, comparable to GPT-5.2 ~89%, showing open models can match closed models on pure algorithmic tasks.",
    "Cost advantage of open models is enormous: DeepSeek R1 API costs are a fraction of Claude/GPT pricing, and local deployment eliminates per-token costs entirely."
  ],
  "gaps": [
    "Exact Chatbot Arena Elo scores for open-source models (DeepSeek, Llama, Qwen) were not available in the sources reviewed.",
    "ARC-AGI-2 scores for most open-source models are not widely reported.",
    "GSM8K has become saturated (most models score 95%+) and is no longer a differentiator, so comparable data is limited.",
    "Benchmark scores for quantized local models (e.g., 4-bit Qwen3 or DeepSeek running on consumer hardware) were not found; most reported scores are for full-precision or API-served versions."
  ]
}
```

## Findings (Prose)

### Overall Landscape

As of February 2026, the benchmark gap between cloud API models and top open-source models has narrowed considerably compared to 2024, but meaningful differences remain -- particularly on the hardest reasoning and coding tasks. The top closed-source models are Claude Opus 4.5/4.6, GPT-5.2, and Gemini 3 Pro. The leading open-source contenders are DeepSeek V3.2/R1, Qwen 3/3.5 series, Llama 4 Maverick, GLM-4.7, and Kimi K2.5. On human preference rankings, the LMSYS Chatbot Arena places Claude Opus 4.6 at #1 with 1505 Elo, followed by Claude 4.6 Thinking (1504), Gemini 3.1 Pro (1500), Gemini 3 Pro (1486), and Seed 2.0 Pro (1475). Open-source models do not currently appear in the overall top 5 (Source: aidevdayindia.org Chatbot Arena rankings, Feb 2026).

### General Knowledge (MMLU / MMLU-Pro)

On MMLU, the gap between closed and open models is now very small. Gemini 3 Pro scores 91.8, Claude Opus 4.6 scores 91.0, while DeepSeek V3.2 and Qwen 3.5 both achieve 88.5, and Llama 4 Maverick reaches 85.5 (Source: onyx.app LLM Leaderboard). On the harder MMLU-Pro (12,000 graduate-level questions with 10-way multiple choice), Gemini 3 Pro leads at ~90.1%, with Claude Opus 4.5 (Reasoning) at 89.5%. Open-source models score somewhat lower, with Kimi K2.5 at 87.1 and Qwen3-235B at 84.4 (Sources: artificialanalysis.ai MMLU-Pro leaderboard; Qwen3 technical report). The 3-6 point gap on MMLU-Pro is modest and suggests that for most general knowledge tasks, top open-source models are viable substitutes.

### Coding Benchmarks (SWE-bench, HumanEval, LiveCodeBench)

Coding is where the picture is most nuanced. On SWE-bench Verified (real-world GitHub bug fixing), Claude Opus 4.5 leads at 80.9% and GPT-5.2 at 80.0%. Among open-source models, Qwen 3.5 scores 76.4%, Kimi K2.5 ~70%, and DeepSeek V3.1 66.0% (Sources: tolearn.blog coding benchmark comparison; onyx.app). On the substantially harder SWE-bench Pro, the gap becomes much more pronounced: Claude Opus 4.5 scores 45.9%, Qwen3 Coder 480B at 38.7%, Kimi K2 Instruct at 27.7%, while DeepSeek V3P2 drops to 15.6% and Llama 3.1 405B to 11.2% (Source: Scale AI SWE-bench Pro leaderboard). This indicates that while open models handle routine coding well, they struggle with complex multi-file software engineering tasks that require deep codebase understanding. On LiveCodeBench (competitive programming), the gap narrows or disappears: GLM-4.7 Thinking achieves 89%, matching GPT-5.2 at ~89%, and Claude Opus 4.5 scores 85%+ (Source: tolearn.blog). For HumanEval (function-level code generation), Kimi K2.5 reaches 99.0 and many top models score above 90%, making it largely saturated as a differentiator.

### Mathematical Reasoning (MATH, AIME, GSM8K)

Mathematics is an area where both closed and open reasoning models have made enormous strides. On AIME 2025, GPT-5.2 achieves a perfect 100% and Claude Opus 4.6 also hits 100%, while DeepSeek V3.2 scores 89.3% (Source: onyx.app). On MATH Level 5, GPT-5 (high) scores 98.1%, Claude Sonnet 4.5 at 97.7%, DeepSeek R1 at 96.6%, and Qwen3-Max at 97.1% (Source: lmcouncil.ai benchmarks). The gap on math is now very small among reasoning-focused models. DeepSeek R1 originally gained fame for scoring 87.5% on AIME math problems, and the subsequent generation of open reasoning models has maintained this competitiveness. GSM8K, the earlier grade-school math benchmark, is effectively saturated with most strong models scoring 95%+, making it no longer useful for differentiation.

### Graduate-Level Reasoning (GPQA Diamond)

GPQA Diamond, which tests doctoral-level scientific reasoning, reveals one of the larger remaining gaps. GPT-5.2 leads at 93.2%, followed by Gemini 3 Pro at 91.9% and Claude Opus 4.6 at 91.3%. Among open-source models, Qwen 3.5 scores 88.4% and Kimi K2.5 reaches 87.6%, while DeepSeek V3.2 trails at 79.9% (Sources: atoms.dev 2025 LLM review; onyx.app). The roughly 3-13 point gap depending on the open model suggests that for tasks requiring the deepest scientific reasoning, closed models retain a meaningful advantage, though models like Qwen 3.5 and Kimi K2.5 are approaching parity.

### Specialized Coding and Agentic Tasks

On the coding-specific Chatbot Arena, Claude 4.6 leads at 1561 Elo, with Claude Opus 4.5 and GPT-5.2-high close behind (Source: aidevdayindia.org). On Terminal-Bench (command-line proficiency), Claude Opus 4.5 scores 59.3% vs GPT-5.2 at 47.6% (Source: tolearn.blog). On agentic benchmarks like METR Time Horizons, Claude Opus 4.5 achieves 288.9 minutes, indicating superior long-horizon task completion. These agentic and real-world software engineering benchmarks show the largest remaining gaps between closed and open models, which is particularly relevant for Picobot since agent loop reliability requires strong performance on complex, multi-step coding tasks.

### Practical Implications for Model Selection

The data paints a clear tiering picture for Picobot. For the most demanding tasks -- complex multi-file code editing, deep scientific reasoning, and long-horizon agentic execution -- closed frontier models (Claude Opus 4.5/4.6, GPT-5.2) remain clearly superior. For medium-complexity tasks -- routine coding, general knowledge Q&A, standard math problems -- top open-source models (Qwen 3.5, DeepSeek V3.2, Kimi K2.5) are within 3-6 points on most benchmarks and may offer acceptable quality at dramatically lower cost. For simple tasks -- text classification, summarization, basic extraction, template filling -- even smaller open models (Qwen3-14B, Llama 4 Maverick, DeepSeek V3 base) perform well enough, with the cost and latency advantages of local execution being the primary drivers. The SWE-bench Pro results are especially instructive: a 30+ point gap between Claude Opus 4.5 (45.9%) and DeepSeek V3P2 (15.6%) means that for the kind of complex software engineering that Picobot's agent loop might attempt, API models remain significantly more capable.

## Sources

### All Sources Accessed

| # | Source | URL | Date Accessed |
|---|--------|-----|---------------|
| 1 | Artificial Analysis - LLM Leaderboard | https://artificialanalysis.ai/leaderboards/models | 2026-02-25 |
| 2 | LLM Stats - Benchmarks | https://llm-stats.com/benchmarks | 2026-02-25 |
| 3 | LLM Stats - LLM Leaderboard | https://llm-stats.com/leaderboards/llm-leaderboard | 2026-02-25 |
| 4 | VERTU - Open Source LLM Leaderboard 2026 | https://vertu.com/lifestyle/open-source-llm-leaderboard-2026-rankings-benchmarks-the-best-models-right-now/ | 2026-02-25 |
| 5 | Atoms.dev - 2025 LLM Review | https://atoms.dev/blog/2025-llm-review-gpt-5-2-gemini-3-pro-claude-4-5 | 2026-02-25 |
| 6 | ToLearn Blog - LLM Coding Benchmark Comparison 2026 | https://tolearn.blog/blog/llm-coding-benchmark-comparison-2026 | 2026-02-25 |
| 7 | AI Dev Day India - LMSYS Chatbot Arena Rankings | https://aidevdayindia.org/blogs/lmsys-chatbot-arena-current-rankings/lmsys-chatbot-arena-current-rankings.html | 2026-02-25 |
| 8 | LM Council - AI Model Benchmarks Feb 2026 | https://lmcouncil.ai/benchmarks | 2026-02-25 |
| 9 | Scale AI - SWE-Bench Pro Leaderboard | https://scale.com/leaderboard/swe_bench_pro_public | 2026-02-25 |
| 10 | Onyx AI - LLM Leaderboard | https://www.onyx.app/llm-leaderboard | 2026-02-25 |
| 11 | Qwen3 Technical Report (arXiv) | https://arxiv.org/html/2505.09388v1 | 2026-02-25 |
| 12 | GetPassionfruit - GPT 5.1 vs Claude 4.5 vs Gemini 3 | https://www.getpassionfruit.com/blog/gpt-5-1-vs-claude-4-5-sonnet-vs-gemini-3-pro-vs-deepseek-v3-2-the-definitive-2025-ai-model-comparison | 2026-02-25 |
| 13 | Epoch AI - SWE-bench Verified | https://epoch.ai/benchmarks/swe-bench-verified | 2026-02-25 |

### Sources Cited in Findings

| # | Source | Used For |
|---|--------|----------|
| 5 | Atoms.dev 2025 LLM Review | GPT-5.2 GPQA Diamond score (93.2%), Gemini 3 Pro AIME score |
| 6 | ToLearn Blog Coding Benchmarks | SWE-bench Verified scores, LiveCodeBench scores, Terminal-Bench scores, AIME scores |
| 7 | AI Dev Day India - Chatbot Arena | Chatbot Arena Elo rankings (top 5), coding arena Elo |
| 8 | LM Council Benchmarks | MATH Level 5 scores for GPT-5, Claude 4.5, DeepSeek R1, Qwen3-Max |
| 9 | Scale AI SWE-bench Pro | SWE-bench Pro scores for all models |
| 10 | Onyx AI LLM Leaderboard | MMLU scores, SWE-bench Verified scores, AIME scores, GPQA Diamond scores |
| 11 | Qwen3 Technical Report | Qwen3 MMLU-Pro score (84.4), MATH-500 scores |

## Evaluation

**Confidence: High.** Multiple independent sources corroborate the core finding that closed models lead but open models are closing the gap, with specific numbers generally consistent across sources (e.g., Claude Opus 4.5 at ~80-81% SWE-bench Verified appears in multiple leaderboards). Minor discrepancies exist (e.g., slightly different SWE-bench Verified scores across sources due to different evaluation scaffolding), but the relative ordering is stable.

**Key limitation:** Most benchmark scores are for full-precision models served via API or on large GPU clusters. Performance of quantized models running on consumer hardware (which is the actual local deployment scenario for Picobot) will be lower, potentially by 2-5+ points depending on quantization level. The practical gap between cloud API models and locally-run models is therefore likely larger than the benchmark numbers suggest.

**Benchmark saturation note:** Several older benchmarks (GSM8K, HumanEval, MMLU) are becoming saturated, with top models all scoring 90%+. Harder benchmarks (SWE-bench Pro, ARC-AGI-2, GPQA Diamond, FrontierMath) are now the primary differentiators and show larger gaps between model tiers.
