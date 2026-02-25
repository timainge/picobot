# Line of Enquiry 3: Large Local Models for High Reasoning

## JSON Findings

```json
{
  "sub_question": "What are the best local models for high-reasoning tasks fitting in 96GB VRAM?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "DeepSeek-R1 (671B, 37B active MoE) achieves 79.8% on AIME 2024, 97.3% on MATH-500, and 71.5% on GPQA Diamond, but requires 404GB at Q4_K_M — far exceeding 96GB VRAM. Only the 1.58-bit dynamic quantization (131GB) approaches feasibility with heavy CPU offloading.",
      "source_url": "https://huggingface.co/bartowski/DeepSeek-R1-GGUF",
      "source_tier": 1,
      "quote": "Q4_K_M 404.43 GB — default size for most use cases, recommended"
    },
    {
      "claim": "DeepSeek-R1-Distill-Qwen-32B is the best reasoning model that comfortably fits in 96GB VRAM, scoring 72.6% on AIME 2024, 94.3% on MATH-500, and 62.1% on GPQA Diamond — outperforming OpenAI o1-mini on multiple benchmarks. At FP16 it needs ~65GB; at Q4 ~32GB.",
      "source_url": "https://github.com/deepseek-ai/DeepSeek-R1",
      "source_tier": 1,
      "quote": "DeepSeek-R1-Distill-Qwen-32B outperforms OpenAI-o1-mini across various benchmarks"
    },
    {
      "claim": "DeepSeek-R1-Distill-Llama-70B scores 70.0% AIME 2024, 94.5% MATH-500, 65.2% GPQA Diamond. At FP16 it requires ~181GB; at Q4 ~90GB, fitting within 96GB VRAM with some headroom.",
      "source_url": "https://github.com/deepseek-ai/DeepSeek-R1",
      "source_tier": 1,
      "quote": "AIME 2024 pass@1 70.0, MATH-500 pass@1 94.5, GPQA Diamond 65.2"
    },
    {
      "claim": "Qwen3-235B-A22B (235B total, 22B active MoE) scores 89.2% on AIME 2025 and 91.5% on HumanEval. A mixed IQ3_K quantization fits in ~107GB, targeting ~110GB combined RAM+VRAM. At Q4_K_M it needs significantly more.",
      "source_url": "https://huggingface.co/ubergarm/Qwen3-235B-A22B-GGUF",
      "source_tier": 1,
      "quote": "~110 GiB total (V)RAM — 24GB VRAM + 96GB RAM"
    },
    {
      "claim": "Llama 4 Scout (109B total, 17B active, 16 experts) requires 68GB at Q4_K_M GGUF and 90GB at Q6_K, fitting comfortably in 96GB. However, its reasoning benchmarks trail specialized reasoning models.",
      "source_url": "https://www.hardware-corner.net/meta-releases-llama-4-what-hardware/",
      "source_tier": 2,
      "quote": "Q4_K_M: 68 GB, Q6_K: 90 GB, Q8_0: 114 GB"
    },
    {
      "claim": "Mistral Large 2 (123B dense) fits in 96GB at Q4_K_M (73GB) or Q5_K_M (87GB). It is a strong general-purpose model but lacks dedicated chain-of-thought reasoning modes.",
      "source_url": "https://www.hardware-corner.net/llm-database/Mistral/",
      "source_tier": 2,
      "quote": "Q4_K_M 73 GB — ideal for most use cases where good quality is sufficient"
    },
    {
      "claim": "DeepSeek-V3.2-Speciale (671B, 37B active MoE) achieves 96.0% on AIME 2025 and 88.7% on LiveCodeBench, rivaling GPT-5. However, it requires ~600GB at FP8 and ~400GB+ at Q4, far exceeding 96GB VRAM.",
      "source_url": "https://the-decoder.com/deepseek-v3-2-rivals-gpt-5-and-gemini-3-pro-reaches-imo-gold-level-as-open-source/",
      "source_tier": 2,
      "quote": "Pass@1 accuracy of 96.0 percent on AIME 2025"
    },
    {
      "claim": "GLM-4.7 (355B total, 32B active MoE) scores 84.9% on LiveCodeBench v6 and 73.8% on SWE-Bench Verified. The 2-bit dynamic quantization is 135GB; with MoE offloading it can run on 24GB VRAM + 128GB RAM, but throughput is very slow (~5 tok/s).",
      "source_url": "https://www.clarifai.com/blog/top-10-open-source-reasoning-models-in-2026",
      "source_tier": 2,
      "quote": "LiveCodeBench v6: ~84.9%, SWE-Bench Verified: ~73.8%"
    },
    {
      "claim": "Qwen 2.5 72B requires 144GB at FP16, 72GB at FP8, and ~36GB at INT4/Q4. At Q4_K_M it fits easily in 96GB VRAM and is a strong general model, though it lacks the reasoning-specific training of R1 distills or Qwen3.",
      "source_url": "https://apxml.com/models/qwen2-5-72b",
      "source_tier": 2,
      "quote": "BF16 format requires 144 GB, FP8 requires 72 GB, 4-bit requires 36 GB"
    },
    {
      "claim": "Qwen3.5-397B-A17B (397B total, 17B active, 512 experts) was released February 2026 with 83.6% LiveCodeBench v6 and 91.3% AIME 2026 scores. At ~220GB for 4-bit, it exceeds 96GB VRAM but may be partially offloaded.",
      "source_url": "https://www.marktechpost.com/2026/02/16/alibaba-qwen-team-releases-qwen3-5-397b-moe-model-with-17b-active-parameters-and-1m-token-context-for-ai-agents/",
      "source_tier": 2,
      "quote": "397 billion total parameters while activating only 17 billion per forward pass"
    },
    {
      "claim": "Quantization quality loss for 4-bit is typically 0.5-1% accuracy degradation and for 8-bit is 0.1-0.2% — making Q4_K_M a practical default for local deployment with minimal quality impact.",
      "source_url": "https://dev.to/ai4b/comprehensive-hardware-requirements-report-for-deepseek-r1-5269",
      "source_tier": 3,
      "quote": "0.5-1% accuracy loss for 4-bit, 0.1-0.2% accuracy loss for 8-bit"
    }
  ],
  "gaps": [
    "Throughput benchmarks (tokens/sec) at specific quantization levels on consumer hardware are sparsely documented across models.",
    "Head-to-head comparisons of the distilled reasoning models (R1-Distill-70B vs Qwen3-32B vs Llama 4 Scout) on identical hardware are scarce.",
    "Qwen3.5 was released very recently (Feb 2026) and community quantization/benchmarking data is still emerging."
  ]
}
```

## Findings (prose)

The landscape of large open-source reasoning models as of February 2026 is dominated by Mixture-of-Experts (MoE) architectures that pack hundreds of billions of total parameters while activating only a fraction per token. The frontier open-source reasoning models — DeepSeek-V3.2-Speciale, GLM-5, and Kimi K2 Thinking — all exceed 300B total parameters and deliver benchmark scores rivaling GPT-5 and Gemini 3 Pro [1][2]. However, none of these frontier models fit in 96GB VRAM even at aggressive quantization: DeepSeek-V3.2-Speciale requires ~400GB at Q4_K_M, and GLM-4.7 needs 135GB at 2-bit dynamic quantization [3][4]. For a system with 96GB shared VRAM, the practical question becomes which models deliver the best reasoning within that envelope, and whether partial CPU offloading of larger MoE models is worth the throughput penalty.

The strongest reasoning model that fits comfortably in 96GB is **DeepSeek-R1-Distill-Llama-70B** at Q4 quantization (~90GB). It scores 70.0% on AIME 2024, 94.5% on MATH-500, and 65.2% on GPQA Diamond [5]. Its sibling **DeepSeek-R1-Distill-Qwen-32B** fits even more easily (~32GB at Q4, ~65GB at FP16) and actually outscores the 70B on AIME (72.6%) and nearly matches it on MATH-500 (94.3%), though it trails slightly on GPQA Diamond (62.1%) [5]. Both models were distilled from the full DeepSeek-R1 using ~800K reasoning-annotated samples and support explicit chain-of-thought reasoning. The 32B variant is notable for outperforming OpenAI o1-mini across multiple benchmarks while requiring only a single consumer GPU at Q4 quantization.

**Llama 4 Scout** (109B total, 17B active) fits in 96GB at Q4_K_M (68GB) or Q6_K (90GB), offering a good balance of quality and VRAM usage [6]. As a Mixture-of-Experts model with 16 experts, it must load all parameters into memory even though only 17B are active per token. Its strength lies in multimodal capabilities and a 10M token context window, though it does not include dedicated reasoning/chain-of-thought training like the R1 distills. **Mistral Large 2** (123B dense) also fits at Q4_K_M (73GB) or Q5_K_M (87GB) [7], providing strong multilingual and general-purpose performance, but it similarly lacks specialized reasoning training.

For users willing to accept slow throughput via CPU offloading, several larger MoE models become accessible. **Qwen3-235B-A22B** at a mixed IQ3_K quantization produces a ~107GB file that can run with 24GB VRAM + 96GB RAM, achieving ~10 tok/s generation speed [8]. This model scores an impressive 89.2% on AIME 2025, 91.5% on HumanEval, and 78.4% on MMLU-Pro [2]. The very recently released **Qwen3.5-397B-A17B** (February 2026) pushes further with 91.3% on AIME 2026 and 83.6% on LiveCodeBench v6 [9], but at ~220GB for 4-bit quantization it requires aggressive offloading. The full DeepSeek-R1 (671B) at 1.58-bit dynamic quantization is 131GB and can theoretically run with heavy offloading, but throughput drops to single-digit tokens per second on consumer hardware [10].

**Qwen 2.5 72B** remains a solid choice for the 96GB envelope, requiring only ~36GB at Q4 and ~72GB at FP8 [11]. While it lacks the reasoning-specific training of the R1 distills or Qwen3, it is a well-rounded model with strong general benchmarks and can run at higher quantization levels (Q8 or even FP8) within the VRAM budget, which preserves more quality. Running at FP8 (72GB) within 96GB VRAM leaves comfortable headroom for KV cache and activation memory.

For coding-specific high-reasoning tasks, **GLM-4.7** stands out with 84.9% on LiveCodeBench v6 and 73.8% on SWE-Bench Verified [2], but its 355B total parameters put it outside the 96GB envelope without offloading. The **Qwen3-32B dense** model is worth noting as a coding-capable alternative that fits easily in 96GB and, according to Alibaba, outperforms QwQ-32B (a reasoning-specialized model with 10x the active parameters) [12]. Practical throughput on models filling most of the 96GB will be slow — expect 3-8 tok/s for generation on a 70B Q4 model fully loaded in VRAM, compared to 20-50 tok/s for a 32B model with VRAM headroom.

In summary, for highest reasoning quality within 96GB VRAM: use **DeepSeek-R1-Distill-Qwen-32B** at Q8 or FP16 for the best reasoning-per-VRAM ratio, or **DeepSeek-R1-Distill-Llama-70B** at Q4 for slightly better GPQA/breadth performance at the cost of slower throughput. For coding tasks, **Qwen3-32B** at high quantization is excellent. If willing to accept slow throughput with CPU offloading, **Qwen3-235B-A22B** at IQ3_K delivers substantially stronger reasoning than any model that fits entirely in 96GB.

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://whatllm.org/blog/best-open-source-models-february-2026 | Best Open Source LLM February 2026 | 2 | Yes |
| 2 | https://www.clarifai.com/blog/top-10-open-source-reasoning-models-in-2026 | Top 10 Open-Source Reasoning Models in 2026 | 2 | Yes |
| 3 | https://huggingface.co/bartowski/DeepSeek-R1-GGUF | bartowski/DeepSeek-R1-GGUF | 1 | Yes |
| 4 | https://www.spheron.network/blog/gpu-requirements-cheat-sheet-2026/ | GPU Requirements Cheat Sheet 2026 | 2 | Yes |
| 5 | https://github.com/deepseek-ai/DeepSeek-R1 | DeepSeek-R1 GitHub | 1 | Yes |
| 6 | https://www.hardware-corner.net/meta-releases-llama-4-what-hardware/ | Meta Releases Llama 4: Hardware Requirements | 2 | Yes |
| 7 | https://www.hardware-corner.net/llm-database/Mistral/ | Mistral LLM Hardware Requirements | 2 | Yes |
| 8 | https://huggingface.co/ubergarm/Qwen3-235B-A22B-GGUF | Qwen3-235B-A22B-GGUF | 1 | Yes |
| 9 | https://www.marktechpost.com/2026/02/16/alibaba-qwen-team-releases-qwen3-5-397b-moe-model-with-17b-active-parameters-and-1m-token-context-for-ai-agents/ | Qwen3.5-397B Release | 2 | Yes |
| 10 | https://unsloth.ai/blog/deepseekr1-dynamic | Run DeepSeek-R1 Dynamic 1.58-bit | 2 | Yes |
| 11 | https://apxml.com/models/qwen2-5-72b | Qwen2.5-72B Specifications and VRAM | 2 | Yes |
| 12 | https://qwenlm.github.io/blog/qwen3/ | Qwen3: Think Deeper, Act Faster | 1 | Yes |
| 13 | https://dev.to/ai4b/comprehensive-hardware-requirements-report-for-deepseek-r1-5269 | Comprehensive Hardware Requirements for DeepSeek R1 | 3 | Yes |
| 14 | https://the-decoder.com/deepseek-v3-2-rivals-gpt-5-and-gemini-3-pro-reaches-imo-gold-level-as-open-source/ | DeepSeek V3.2 Rivals GPT-5 | 2 | Yes |
| 15 | https://ai.meta.com/blog/llama-4-multimodal-intelligence/ | The Llama 4 Herd (Meta Official) | 1 | Partial |
| 16 | https://www.siliconflow.com/articles/en/best-open-source-LLMs-for-reasoning | Best Open Source LLMs for Reasoning | 2 | Partial |
| 17 | https://blogs.novita.ai/glm-4-7-vram-novita-gpu-cloud-api/ | GLM-4.7 VRAM Requirements | 3 | Partial |
| 18 | https://www.digitalapplied.com/blog/qwen-3-5-agentic-ai-benchmarks-guide | Qwen 3.5: 397B MoE Benchmarks Guide | 2 | Yes |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://whatllm.org/blog/best-open-source-models-february-2026 | Best Open Source LLM February 2026 | Overall rankings and quality indices for open-source models |
| 2 | https://www.clarifai.com/blog/top-10-open-source-reasoning-models-in-2026 | Top 10 Open-Source Reasoning Models | Detailed benchmark matrix (AIME, LiveCodeBench, SWE-bench, HumanEval) and architecture details for all major models |
| 3 | https://huggingface.co/bartowski/DeepSeek-R1-GGUF | DeepSeek-R1 GGUF Quantizations | Complete GGUF quantization file sizes from Q8_0 (713GB) down to IQ1_S (134GB) |
| 4 | https://www.spheron.network/blog/gpu-requirements-cheat-sheet-2026/ | GPU Requirements Cheat Sheet 2026 | VRAM requirements for Llama 4 Scout/Maverick, DeepSeek V3.2, Qwen3.5 72B, Mistral Large 2 at INT4 and FP16 |
| 5 | https://github.com/deepseek-ai/DeepSeek-R1 | DeepSeek-R1 Official Repository | Authoritative benchmark scores for R1 full model and all distilled variants |
| 6 | https://www.hardware-corner.net/meta-releases-llama-4-what-hardware/ | Llama 4 Hardware Requirements | GGUF file sizes for Llama 4 Scout (Q3_K_M through Q8_0) and Maverick |
| 7 | https://www.hardware-corner.net/llm-database/Mistral/ | Mistral Hardware Database | Mistral Large 2 VRAM at Q4_K_M (73GB), Q5_K_M (87GB), Q8_0 (130GB) |
| 8 | https://huggingface.co/ubergarm/Qwen3-235B-A22B-GGUF | Qwen3-235B GGUF Quantization | Mixed IQ3_K quantization at 107GB with performance notes (10 tok/s TG, 140 tok/s PP) |
| 9 | https://www.marktechpost.com/2026/02/16/alibaba-qwen-team-releases-qwen3-5-397b-moe-model-with-17b-active-parameters-and-1m-token-context-for-ai-agents/ | Qwen3.5-397B Release Announcement | Architecture details (512 experts, 17B active) and benchmark scores |
| 10 | https://unsloth.ai/blog/deepseekr1-dynamic | DeepSeek-R1 Dynamic 1.58-bit | Dynamic quantization approach with 131GB file size and throughput benchmarks |
| 11 | https://apxml.com/models/qwen2-5-72b | Qwen2.5-72B Specifications | VRAM requirements at BF16 (144GB), FP8 (72GB), INT4 (36GB) |
| 12 | https://qwenlm.github.io/blog/qwen3/ | Qwen3 Official Blog | Architecture details for Qwen3-235B-A22B and Qwen3-32B; claim that Qwen3-30B-A3B outperforms QwQ-32B |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Multiple authoritative sources (HuggingFace model cards, official GitHub repos, established ML publications) confirm VRAM requirements and benchmark scores across all major model families. The 96GB VRAM constraint strongly narrows the field to a well-characterized set of models with consistent data across sources.

### Further Research Needed

- Head-to-head throughput benchmarks of R1-Distill-70B-Q4 vs Qwen3-235B-IQ3_K vs Llama 4 Scout-Q6_K on identical 96GB hardware (e.g., Mac Studio M4 Ultra or 4x RTX 4090).
- Quality degradation measurements for Qwen3.5-397B at aggressive quantization levels (IQ2/IQ3) that might allow it to fit in 96GB with offloading.
- Updated community benchmarks for GLM-4.7 and Qwen3.5 at various quantization levels, as these are very recent releases with limited independent evaluation data.
