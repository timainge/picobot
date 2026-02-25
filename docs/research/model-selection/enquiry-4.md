# Line of Enquiry 4: Mid-Size Local Models for Medium Tasks

## JSON Findings

```json
{
  "sub_question": "What are the best 7B-30B local models for medium-complexity tasks?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "Phi-4 (14B) achieves 84.8 MMLU, 80.4 MATH, 82.6 HumanEval, and 56.1 GPQA, making it the strongest general-purpose 14B model for reasoning-heavy tasks.",
      "source_url": "https://huggingface.co/microsoft/phi-4",
      "source_tier": 1,
      "quote": "Phi-4 is a 14B parameter model trained on 9.8T tokens, achieving state-of-the-art performance among models of similar size."
    },
    {
      "claim": "Phi-4-reasoning (14B) scores 92.9 on HumanEvalPlus, 75.3 on AIME 2024, and 53.8 on LiveCodeBench, outperforming DeepSeek-R1-Distill-70B on most reasoning benchmarks despite being 5x smaller.",
      "source_url": "https://huggingface.co/microsoft/Phi-4-reasoning",
      "source_tier": 1,
      "quote": "Both models outperform significantly larger open-weight models such as DeepSeek-R1-Distill-Llama-70B and approach the performance levels of full DeepSeek-R1."
    },
    {
      "claim": "Qwen 2.5 Coder 7B scores 88.4% on HumanEval (better than models 3x its size), the 14B scores ~89%, and the 32B scores 92.7% matching GPT-4o on code generation.",
      "source_url": "https://www.insiderllm.com/guides/best-local-coding-models-2026/",
      "source_tier": 2,
      "quote": "The 7B variant scores 88.4% on HumanEval, better than models 3x its size."
    },
    {
      "claim": "Qwen3 14B requires ~12GB VRAM at INT4 quantization and generates ~70 tok/s on RTX 5090, with 128K context window support.",
      "source_url": "https://cosmo-edge.com/qwen-3-model-comparison/",
      "source_tier": 2,
      "quote": "Qwen3-14B requires approximately 12GB VRAM at INT4 quantization."
    },
    {
      "claim": "DeepSeek-R1-Distill-Qwen-14B scores 69.7% on AIME 2024 and 93.9% on MATH-500, rivaling models 4x its size on reasoning. The 32B distill outperforms OpenAI o1-mini across various benchmarks.",
      "source_url": "https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
      "source_tier": 1,
      "quote": "R1-Distill-Qwen-14B scores 69.7% on AIME 2024 and 93.9% on MATH-500, rivaling models 4x its size."
    },
    {
      "claim": "Gemma 3 27B IT achieves 78.6 MMLU, 82.6 GSM8K, 48.8 HumanEval, and supports multimodal (text+image) input with 128K context, but lags significantly on code generation.",
      "source_url": "https://huggingface.co/google/gemma-3-27b-it",
      "source_tier": 1,
      "quote": "Gemma 3 27B IT achieves 78.6 on MMLU (5-shot) and 82.6 on GSM8K."
    },
    {
      "claim": "Mistral NeMo 12B supports 128K context with FP8 quantization-aware training, surpassing Gemma 2 9B and Llama 3 8B on benchmarks including MT Bench and MixEval-Hard.",
      "source_url": "https://mistral.ai/news/mistral-nemo",
      "source_tier": 1,
      "quote": "NeMo was trained with quantisation awareness, enabling FP8 inference without any performance loss."
    },
    {
      "claim": "VRAM rule of thumb: Parameters(B) x 0.5 for Q4, x 1.0 for Q8, x 2.0 for FP16. A 14B model needs ~8-10GB at Q4, ~14GB at Q8, ~28GB at FP16. KV cache for 32K context adds ~4.5GB on an 8B model.",
      "source_url": "https://localllm.in/blog/ollama-vram-requirements-for-local-llms",
      "source_tier": 2,
      "quote": "Q4_K_M quantization compresses model weights to 4-bit precision, reducing VRAM by approximately 75% compared to FP16."
    },
    {
      "claim": "On consumer hardware (RTX 4090), 8B models achieve ~128 tok/s, 14B models ~50-70 tok/s, and 27-32B models ~25-40 tok/s at Q4 quantization. Context length doubling costs 10-20% speed.",
      "source_url": "https://localllm.in/blog/best-gpus-llm-inference-2025",
      "source_tier": 2,
      "quote": "RTX 4090 delivers 128 tokens/second on 8B models. Each doubling of context costs 10-20% speed."
    },
    {
      "claim": "GPT-OSS 20B emerged as a strong contender in early 2026, achieving 42 tok/s at 60K context on 16GB VRAM with 77.7% LiveCodeBench and 89.3% on AIME 2025.",
      "source_url": "https://localllm.in/blog/best-local-llms-16gb-vram",
      "source_tier": 2,
      "quote": "GPT-OSS 20B at 60K context is the clear winner for most users, generating at 42 tokens/second."
    },
    {
      "claim": "Qwen3-8B outperforms Qwen2.5-14B on 15 benchmarks, demonstrating significantly enhanced reasoning capabilities in mathematics, code generation, and commonsense logical reasoning.",
      "source_url": "https://llm-stats.com/models/compare/llama-3.1-8b-instruct-vs-qwen-2.5-14b-instruct",
      "source_tier": 2,
      "quote": "Qwen3-8B outperforms Qwen2.5-14B on 15 benchmarks with enhanced reasoning capabilities."
    }
  ],
  "gaps": [
    "Exact throughput benchmarks for all models on identical hardware (e.g., RTX 4090) under controlled conditions are sparse; most numbers come from different setups.",
    "Quality degradation curves for Q4 vs Q8 vs FP16 are model-specific but rarely published systematically for all mid-size models.",
    "Qwen3 specific benchmark numbers (MMLU, HumanEval, etc.) for the 14B and 32B dense variants are not yet widely published with detailed breakdowns."
  ]
}
```

## Findings (prose)

### The 14B Sweet Spot: Phi-4 and Qwen Lead

The 14B parameter class has emerged as the optimal size tier for local medium-complexity tasks, balancing quality against VRAM and throughput requirements. Microsoft's Phi-4 (14B) stands out as the strongest general-purpose model at this size, posting 84.8 on MMLU, 80.4 on MATH, 82.6 on HumanEval, and a remarkable 56.1 on GPQA for science reasoning (HuggingFace model card, microsoft/phi-4). These scores place it competitive with or ahead of models 4-5x its size on reasoning-intensive benchmarks. Phi-4 requires approximately 8-10GB VRAM at Q4_K_M quantization, making it comfortable on a single consumer GPU. The reasoning-enhanced variant, Phi-4-reasoning, pushes even further: 92.9 on HumanEvalPlus, 75.3 on AIME 2024, and 65.8 on GPQA-Diamond, approaching full DeepSeek-R1 performance despite being a fraction of the size (HuggingFace, microsoft/Phi-4-reasoning). Its main weakness is limited factual knowledge (SimpleQA: 3.0) and a shorter 16K context window on the base variant (32K on reasoning).

Qwen 2.5 and Qwen3 from Alibaba represent the other dominant family at this size. Qwen 2.5 14B posts 79.9 MMLU and 75.6 MATH with a 128K context window, while its coding-specialized variant (Qwen 2.5 Coder 14B) reaches approximately 89% on HumanEval, surpassing CodeStral-22B and DeepSeek Coder 33B despite being smaller (InsiderLLM, best local coding models). The newer Qwen3-8B reportedly outperforms Qwen2.5-14B on 15 benchmarks, suggesting rapid generational improvement. Qwen3-14B requires approximately 12GB VRAM at INT4 and generates around 70 tok/s on an RTX 5090 (Cosmo Edge, Qwen3 comparison). The Qwen family's Apache 2.0 licensing and 128K context window make them particularly attractive for agent frameworks like Picobot.

### Specialist Reasoning Models: DeepSeek R1 Distills

For pure reasoning and math-heavy tasks, the DeepSeek R1 distilled models offer exceptional value. R1-Distill-Qwen-14B scores 69.7% on AIME 2024 and 93.9% on MATH-500, rivaling models 4x its size (HuggingFace, deepseek-ai/DeepSeek-R1-Distill-Qwen-14B). The 32B variant outperforms OpenAI o1-mini on multiple benchmarks and achieves a Codeforces rating of 1691. At approximately 6.5GB VRAM for the 14B (Q4) and 18GB+ for the 32B, these fit comfortably on the user's 96GB shared VRAM setup. However, these reasoning-distilled models tend to produce verbose chain-of-thought outputs and can require careful temperature tuning (0.5-0.7 recommended) to avoid repetitive outputs, making them better suited for batch reasoning tasks than interactive agent loops.

### The 7-8B Workhorse Tier

For maximum throughput with acceptable quality, 7-8B models provide the best speed-to-quality tradeoff. Llama 3.1 8B achieves approximately 128 tok/s on an RTX 4090 at Q4 quantization, requiring only 5-6GB VRAM (LocalLLM.in, best GPUs for inference). While its benchmark scores lag behind 14B models (it trails Qwen 2.5 14B across most metrics), the 2-3x throughput advantage makes it suitable for simpler tool-calling and summarization tasks. Qwen 2.5 Coder 7B is the standout at this size for code, posting 88.4% on HumanEval, better than many 14B-22B general models. However, 8B models struggle with complex multi-step reasoning, nuanced instruction following, and tasks requiring broad factual knowledge.

### The 27-32B Upper Tier

For users with sufficient VRAM, the 27-32B range offers near-frontier quality. Gemma 3 27B IT from Google is notable as a multimodal model supporting text and image input with 128K context, scoring 78.6 on MMLU and 82.6 on GSM8K (HuggingFace, google/gemma-3-27b-it). However, it significantly underperforms on code generation (48.8 HumanEval) compared to Qwen and Phi models, limiting its utility for coding agent tasks. Its strength lies in multilingual support (140+ languages), document understanding (85.6 DocVQA), and visual reasoning. Qwen3-32B requires approximately 27GB VRAM at INT4 and generates 50-60 tok/s on RTX 5090. The MoE variant Qwen3-30B-A3B activates only 3B parameters per token, achieving 140-190 tok/s (up to 6x faster than dense equivalents) while requiring approximately 19GB VRAM, making it an interesting option for throughput-critical deployments.

Mistral NeMo 12B, co-developed with NVIDIA, occupies the space between 8B and 14B. Its 128K context window and FP8 quantization-aware training (enabling FP8 inference without performance loss) give it a deployment advantage. It surpasses Gemma 2 9B and Llama 3 8B on benchmarks including MT Bench and MixEval-Hard (Mistral AI, official announcement). Its strong multilingual capabilities and improved instruction following over Mistral 7B make it a solid general-purpose choice, though it has been somewhat eclipsed by the Qwen and Phi families on coding benchmarks.

### VRAM Budget and Throughput Planning for 96GB

With 96GB of shared VRAM, the user can run multiple mid-size models simultaneously or one large model with extensive context. Practical VRAM estimates follow the formula: Parameters(B) x 0.5GB for Q4, x 1.0GB for Q8, x 2.0GB for FP16, plus KV cache overhead that scales with context length (LocalLLM.in, VRAM requirements guide). A Phi-4 14B at Q4 (approximately 8GB) plus a Qwen 2.5 Coder 14B at Q4 (approximately 9GB) could both be loaded simultaneously for under 20GB, leaving ample room for KV cache at long contexts. Context length is the hidden VRAM cost: at 32K context, KV cache alone can consume 4-5GB for a 14B model, and long-context performance drops 10-20% per context-length doubling.

### Emerging Models and the 2026 Landscape

GPT-OSS 20B emerged in early 2026 as a strong contender, achieving 42 tok/s at 60K context with 77.7% LiveCodeBench and 89.3% AIME 2025 within 16GB VRAM (LocalLLM.in, 16GB VRAM guide). The rapid pace of improvement means that by mid-2026, the current recommendations may shift. The trend is clear: each generation of mid-size models matches or exceeds the previous generation's models at 2-4x the parameter count. Qwen3-8B already outperforms Qwen2.5-14B on many benchmarks, suggesting that for the Picobot project, staying current with the latest releases in the 8-14B range will yield better returns than investing in larger but older models.

### Recommendations for Picobot

For a Picobot agent framework with 96GB shared VRAM targeting medium-complexity tasks, the recommended configuration would be: (1) Phi-4 or Phi-4-reasoning 14B as the primary general-purpose and reasoning model, (2) Qwen 2.5 Coder 14B or 32B as the coding specialist, (3) a fast 8B model (Qwen3-8B or Llama 3.1 8B) for simple tool-calling and low-latency interactions, and (4) Gemma 3 27B if multimodal (vision) capabilities are needed. All can run simultaneously at Q4 quantization within the 96GB budget with room to spare.

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://huggingface.co/microsoft/phi-4 | microsoft/phi-4 HuggingFace Model Card | 1 | Yes |
| 2 | https://huggingface.co/microsoft/Phi-4-reasoning | microsoft/Phi-4-reasoning HuggingFace Model Card | 1 | Yes |
| 3 | https://huggingface.co/google/gemma-3-27b-it | google/gemma-3-27b-it HuggingFace Model Card | 1 | Yes |
| 4 | https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B | DeepSeek-R1-Distill-Qwen-14B HuggingFace | 1 | Yes |
| 5 | https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-32B | DeepSeek-R1-Distill-Qwen-32B HuggingFace | 1 | Yes |
| 6 | https://mistral.ai/news/mistral-nemo | Mistral NeMo Official Announcement | 1 | Yes |
| 7 | https://www.insiderllm.com/guides/best-local-coding-models-2026/ | Best Models for Coding Locally in 2026 | 2 | Yes |
| 8 | https://localllm.in/blog/best-local-llms-16gb-vram | Best Local LLMs for 16GB VRAM 2026 | 2 | Yes |
| 9 | https://localllm.in/blog/best-gpus-llm-inference-2025 | Best GPUs for Local LLM Inference 2025 | 2 | Yes |
| 10 | https://localllm.in/blog/ollama-vram-requirements-for-local-llms | Ollama VRAM Requirements Guide 2026 | 2 | Yes |
| 11 | https://cosmo-edge.com/qwen-3-model-comparison/ | Qwen 3 Model Comparison | 2 | Yes |
| 12 | https://whatllm.org/blog/best-open-source-models-january-2026 | Best Open Source LLM January 2026 | 2 | Yes |
| 13 | https://llm-stats.com/ | AI Leaderboards 2026 | 2 | Partial |
| 14 | https://artificialanalysis.ai/leaderboards/models | Artificial Analysis LLM Leaderboard | 2 | Partial |
| 15 | https://arxiv.org/abs/2504.21318 | Phi-4-reasoning Technical Report | 1 | Partial |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://huggingface.co/microsoft/phi-4 | Phi-4 HuggingFace Model Card | Comprehensive benchmark table for Phi-4 vs competitors (MMLU 84.8, MATH 80.4, HumanEval 82.6, GPQA 56.1) |
| 2 | https://huggingface.co/microsoft/Phi-4-reasoning | Phi-4-reasoning HuggingFace Model Card | Reasoning benchmark data (AIME 75.3, HumanEvalPlus 92.9, GPQA-Diamond 65.8) and comparison to DeepSeek-R1 |
| 3 | https://huggingface.co/google/gemma-3-27b-it | Gemma 3 27B IT Model Card | Full benchmark suite including multimodal scores (MMLU 78.6, GSM8K 82.6, HumanEval 48.8, DocVQA 85.6) |
| 4 | https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B | DeepSeek R1 Distill Qwen 14B | Reasoning performance data (AIME 69.7%, MATH-500 93.9%) |
| 5 | https://mistral.ai/news/mistral-nemo | Mistral NeMo Announcement | Architecture details, 128K context, FP8 quantization-aware training |
| 6 | https://www.insiderllm.com/guides/best-local-coding-models-2026/ | InsiderLLM Coding Models Guide | Qwen 2.5 Coder benchmark data across model sizes (7B: 88.4%, 32B: 92.7% HumanEval) |
| 7 | https://localllm.in/blog/best-local-llms-16gb-vram | LocalLLM 16GB VRAM Guide | GPT-OSS 20B performance data, throughput benchmarks, VRAM consumption tables |
| 8 | https://localllm.in/blog/best-gpus-llm-inference-2025 | LocalLLM GPU Inference Guide | Token/sec throughput data across GPU tiers for different model sizes |
| 9 | https://localllm.in/blog/ollama-vram-requirements-for-local-llms | Ollama VRAM Requirements | VRAM formula, quantization impact data, KV cache overhead estimates |
| 10 | https://cosmo-edge.com/qwen-3-model-comparison/ | Cosmo Edge Qwen3 Comparison | Qwen3 VRAM requirements and throughput data across model sizes |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: Multiple Tier 1 sources (HuggingFace model cards) provided concrete benchmark numbers for the key models (Phi-4, Phi-4-reasoning, Gemma 3 27B, DeepSeek R1 distills), and Tier 2 community benchmarks corroborated VRAM requirements and throughput data. The main gaps are around exact controlled throughput comparisons on identical hardware and Qwen3-specific detailed benchmarks, but the overall picture is clear and well-supported.

### Further Research Needed

- Controlled throughput benchmarks for all recommended models on identical hardware (e.g., RTX 4090 or Apple M-series with unified memory) to enable direct speed comparisons.
- Quality degradation curves for Q4_K_M vs Q5_K_M vs Q8 vs FP16 across Phi-4, Qwen 2.5 Coder, and DeepSeek R1 distills specifically.
- Qwen3 14B and 32B dense model detailed benchmark breakdowns (MMLU, HumanEval, MATH) once community evaluations are more widely published.
- GPT-OSS 20B provenance and licensing details for production use.
- Real-world agent loop performance (tool-calling accuracy, multi-turn coherence) rather than single-turn benchmarks, which is most relevant for Picobot.
