# Line of Enquiry 5: Small Local Models for Simple Tasks

## JSON Findings

```json
{
  "sub_question": "What are the best sub-7B local models for simple/lightweight tasks?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "Phi-4-mini (3.8B) leads the 3B class on reasoning, math, and instruction following, scoring 67.3 MMLU, 88.6 GSM8K, and 52.8 MMLU-Pro, outperforming all other sub-4B models on aggregate benchmarks",
      "sources": ["huggingface.co/microsoft/Phi-4-mini-instruct", "localaimaster.com/blog/small-language-models-guide-2026"],
      "confidence": "high"
    },
    {
      "claim": "SmolLM3-3B outperforms Llama-3.2-3B and Qwen2.5-3B across 12 benchmarks and supports dual-mode reasoning (/think and /no_think), making it flexible for both fast routing and harder tasks",
      "sources": ["huggingface.co/blog/smollm3", "bentoml.com/blog/the-best-open-source-small-language-models"],
      "confidence": "high"
    },
    {
      "claim": "Qwen3-0.6B is the most capable ultra-small model (752M params), producing 189 tokens/sec with tool-use and agentic capabilities, suitable for classification and simple routing at minimal resource cost (~400MB Q4)",
      "sources": ["artificialanalysis.ai/models/qwen3-0.6b-instruct", "qwenlm.github.io/blog/qwen3/"],
      "confidence": "high"
    },
    {
      "claim": "Llama 3.2 1B achieves 189 tok/s inference speed and excels at summarization and rewriting, while the 3B variant scores 77.4 IFEval and 67.0 BFCL V2 (tool use), making the 3B a strong tool-calling candidate",
      "sources": ["ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices", "artificialanalysis.ai/models/llama-3-2-instruct-1b"],
      "confidence": "high"
    },
    {
      "claim": "Qwen2.5-3B-Instruct outperforms Phi-3.5-mini and MiniCPM3-4B on math and coding despite fewer parameters, and the 0.5B variant outperforms Gemma2-2.6B on math/coding tasks",
      "sources": ["qwenlm.github.io/blog/qwen2.5-llm/", "huggingface.co/Qwen/Qwen2.5-3B-Instruct"],
      "confidence": "high"
    },
    {
      "claim": "SmolLM2-1.7B outperforms Qwen2.5-1.5B and Llama3.2-1B on instruction following (IFEval 56.7) and math reasoning (GSM8K 48.2), with the 360M variant as a sweet spot for ultra-constrained deployments",
      "sources": ["arxiv.org/html/2502.02737v1", "marktechpost.com/2024/10/31/smollm2-released"],
      "confidence": "high"
    },
    {
      "claim": "Gemma 2 2B scores 56.1 MMLU and performs on par with GPT-3.5 on Chatbot Arena (score 1130), benefits from knowledge distillation, and requires only 4-6GB RAM for inference",
      "sources": ["arxiv.org/html/2408.00118v1", "apxml.com/models/gemma-2-2b"],
      "confidence": "medium"
    },
    {
      "claim": "TinyLlama 1.1B achieves 40-60 tok/s on CPU with Q4 quantization using only ~1GB RAM, but its 2K context window and 52.99 average benchmark score make it significantly weaker than newer alternatives",
      "sources": ["localaimaster.com/models/tinyllama-1.1b", "github.com/jzhang38/TinyLlama"],
      "confidence": "high"
    },
    {
      "claim": "At Q4 quantization, sub-3B models require 1-2GB VRAM and 3-4B models require 2-4GB VRAM, enabling deployment on consumer hardware including laptops and even Raspberry Pi devices",
      "sources": ["localaimaster.com/blog/small-language-models-guide-2026", "blog.premai.io/best-lightweight-language-models-worth-running/"],
      "confidence": "high"
    },
    {
      "claim": "Ministral-3B (3.4B + 0.4B vision encoder) supports 256K context and structured function calling with JSON output, fitting in ~8GB VRAM at FP8, making it a strong agent-workflow candidate",
      "sources": ["bentoml.com/blog/the-best-open-source-small-language-models"],
      "confidence": "medium"
    },
    {
      "claim": "Gemma-3n-E2B-IT uses selective parameter activation to run with a ~2B effective memory footprint despite ~5B total params, supporting text/image/audio/video input across 140+ languages",
      "sources": ["bentoml.com/blog/the-best-open-source-small-language-models", "localaimaster.com/blog/small-language-models-guide-2026"],
      "confidence": "medium"
    }
  ],
  "gaps": [
    "Precise tokens/sec benchmarks for all models on identical hardware (e.g., RTX 4090, M-series Mac) are not available from a single standardized source",
    "Head-to-head tool-calling/function-routing benchmarks specifically for sub-3B models are sparse; BFCL V2 covers Llama 3.2 but not all competitors",
    "Fine-tuning performance gains for domain-specific classification/extraction tasks at the sub-3B scale lack systematic published comparisons",
    "Qwen3 0.6B and 1.7B are very new; community benchmarks beyond official numbers are still emerging"
  ]
}
```

## Findings (Prose)

### The 3B Class: Best Overall for Agent Workloads

The 3-4B parameter range represents the sweet spot for local models handling agent-loop tasks like tool routing, classification, and extraction. **Phi-4-mini (3.8B)** leads this class with 67.3% MMLU, 88.6% GSM8K, and 52.8% MMLU-Pro, outperforming all sub-4B competitors on aggregate benchmarks (HuggingFace model card, [huggingface.co/microsoft/Phi-4-mini-instruct](https://huggingface.co/microsoft/Phi-4-mini-instruct)). It supports 128K context, 22 languages, and is MIT-licensed. However, Phi-4-mini has documented weaknesses in factual recall and can hallucinate function names in tool-calling scenarios, making it better suited for structured reasoning than free-form retrieval ([bentoml.com](https://www.bentoml.com/blog/the-best-open-source-small-language-models)). **SmolLM3-3B** from Hugging Face is a strong alternative, outperforming both Llama-3.2-3B and Qwen2.5-3B across 12 benchmarks while staying competitive with 4B models like Qwen3-4B and Gemma3-4B ([huggingface.co/blog/smollm3](https://huggingface.co/blog/smollm3)). Its dual-mode `/think` and `/no_think` system is particularly relevant for agent frameworks: simple classification can use `/no_think` for fast responses, while harder tasks can invoke extended reasoning. SmolLM3 trained on 11.2T tokens with 384 H100 GPUs and supports 128K context via YaRN extrapolation, though its multilingual coverage is limited to six European languages.

### Tool Calling and Instruction Following

For tool-call routing specifically, **Llama 3.2 3B** stands out with a 67.0 score on BFCL V2 (Berkeley Function Calling Leaderboard) and 77.4 on IFEval (instruction following), both class-leading figures ([ai.meta.com](https://ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices/)). The 1B variant scores only 25.7 on BFCL V2, indicating a sharp capability cliff for tool use below 3B parameters. **Ministral-3B** (3.4B) from Mistral is another agent-oriented option with native function calling and JSON output support, fitting in approximately 8GB VRAM at FP8 and supporting a 256K context window ([bentoml.com](https://www.bentoml.com/blog/the-best-open-source-small-language-models)). **Qwen2.5-3B-Instruct** offers strong structured output capabilities with improved JSON generation and system prompt resilience, outperforming Phi-3.5-mini on math and coding despite fewer parameters ([qwenlm.github.io/blog/qwen2.5-llm/](https://qwenlm.github.io/blog/qwen2.5-llm/)). For a picobot-style agent loop, the 3B class is the minimum viable size for reliable tool routing.

### Ultra-Small Models: 0.5B-1.7B for Classification and Simple Routing

Below 3B, models sacrifice tool-calling reliability but remain useful for classification, intent detection, and simple text processing. **Qwen3-0.6B** (752M params) is the most capable model in this ultra-small tier, producing 189 tokens/sec via API with tool-use and agentic capabilities inherited from the Qwen3 architecture ([artificialanalysis.ai](https://artificialanalysis.ai/models/qwen3-0.6b-instruct)). It supports 32K context and 100+ languages at approximately 400MB in Q4 quantization, making it viable for high-throughput classification pipelines. However, it struggles with deep reasoning and complex coding, and can exhibit repetitive output loops ([bentoml.com](https://www.bentoml.com/blog/the-best-open-source-small-language-models)). **SmolLM2-1.7B** outperforms both Qwen2.5-1.5B and Llama3.2-1B on instruction following (IFEval 56.7) and math reasoning (GSM8K 48.2), trained on 11T tokens ([arxiv.org/html/2502.02737v1](https://arxiv.org/html/2502.02737v1)). The **SmolLM2-360M** variant is notable as a deployment sweet spot for extremely constrained environments, running successfully on Raspberry Pi hardware. **Qwen2.5-0.5B** outperforms the much larger Gemma2-2.6B on math and coding benchmarks, demonstrating that newer training methodologies can overcome parameter count disadvantages ([qwenlm.github.io/blog/qwen2.5/](https://qwenlm.github.io/blog/qwen2.5/)).

### VRAM and Inference Speed Across the Range

At Q4 quantization, the resource requirements for these models are remarkably low: sub-2B models need 1-2GB VRAM, 3-4B models need 2-4GB VRAM, and even FP16 inference for 3B models requires only 6-8GB ([localaimaster.com](https://localaimaster.com/blog/small-language-models-guide-2026), [blog.premai.io](https://blog.premai.io/best-lightweight-language-models-worth-running/)). Inference speeds on GPU at Q4 quantization reach 40-60 tok/s for 3B models and 60+ tok/s for 1B models. Llama 3.2 1B achieves 189 tok/s through optimized providers ([artificialanalysis.ai](https://artificialanalysis.ai/models/llama-3-2-instruct-1b)). On Apple Silicon, performance scales significantly: an M4 Max can achieve 525 tok/s on optimized small models ([localaimaster.com](https://localaimaster.com/blog/small-language-models-guide-2026)). CPU-only inference with Q4 quantization yields 2-6 tok/s on modern hardware, which may be acceptable for batch processing but not real-time agent loops. For picobot's use case of tool routing in an agent loop, GPU inference of a Q4 3B model at 40-60 tok/s would add roughly 50-100ms latency per routing decision assuming 20-40 token outputs.

### Older Models: TinyLlama and Gemma 2 2B

**TinyLlama 1.1B** was a pioneering small model trained on 3T tokens, achieving 52.99 average across standard benchmarks and running at 40-60 tok/s on CPU with only ~1GB RAM in Q4 ([github.com/jzhang38/TinyLlama](https://github.com/jzhang38/TinyLlama)). However, its 2K context window and lower benchmark scores make it substantially weaker than newer alternatives like Qwen3-0.6B or SmolLM2-1.7B; it is effectively obsolete for new deployments. **Gemma 2 2B** scores 56.1 MMLU and achieved a 1130 Chatbot Arena rating on par with GPT-3.5 Turbo, benefiting from knowledge distillation from larger Gemma models ([arxiv.org/html/2408.00118v1](https://arxiv.org/html/2408.00118v1)). It requires 4-6GB RAM for inference and uses Multi-Query Attention for efficiency. While solid, Gemma 2 2B has been superseded by Gemma-3n-E2B-IT, which uses selective parameter activation to run with a ~2B effective footprint while supporting multimodal inputs across 140+ languages ([bentoml.com](https://www.bentoml.com/blog/the-best-open-source-small-language-models)).

### Recommendations for Agent Framework Integration

For a picobot-style agent framework, the optimal strategy is a two-tier local model setup. For **tool routing and classification** (the most latency-sensitive operations), Qwen3-0.6B or Llama 3.2 1B in Q4 quantization can run at 60+ tok/s on a modest GPU with under 1GB VRAM, handling intent classification and simple routing in under 50ms. For **extraction, summarization, and structured output** tasks that require more capability, Phi-4-mini, SmolLM3-3B, or Llama 3.2 3B in Q4 quantization at 2-4GB VRAM provide strong performance at 40-60 tok/s. The choice between these depends on the specific task: Phi-4-mini for math/reasoning, Llama 3.2 3B for tool calling and instruction following, and SmolLM3-3B for flexible reasoning with its think/no-think toggle. Models below 360M parameters (SmolLM2-135M, SmolLM2-360M) are only suitable for the most basic text classification and should not be relied upon for any generative task within an agent loop.

## Sources

### All Sources Accessed

| # | URL | Type | Date Accessed | Useful |
|---|-----|------|---------------|--------|
| 1 | https://huggingface.co/microsoft/Phi-4-mini-instruct | Tier 1: Model Card | 2026-02-25 | Yes |
| 2 | https://huggingface.co/blog/smollm3 | Tier 1: Official Blog | 2026-02-25 | Yes |
| 3 | https://huggingface.co/Qwen/Qwen2.5-3B-Instruct | Tier 1: Model Card | 2026-02-25 | Partial |
| 4 | https://artificialanalysis.ai/models/qwen3-0.6b-instruct | Tier 2: Benchmark Platform | 2026-02-25 | Yes |
| 5 | https://www.bentoml.com/blog/the-best-open-source-small-language-models | Tier 2: Technical Blog | 2026-02-25 | Yes |
| 6 | https://localaimaster.com/blog/small-language-models-guide-2026 | Tier 2: Technical Blog | 2026-02-25 | Yes |
| 7 | https://blog.premai.io/best-lightweight-language-models-worth-running/ | Tier 2: Technical Blog | 2026-02-25 | Yes |
| 8 | https://qwenlm.github.io/blog/qwen2.5-llm/ | Tier 1: Official Blog | 2026-02-25 | Yes |
| 9 | https://qwenlm.github.io/blog/qwen3/ | Tier 1: Official Blog | 2026-02-25 | Yes |
| 10 | https://ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices/ | Tier 1: Official Blog | 2026-02-25 | Yes |
| 11 | https://artificialanalysis.ai/models/llama-3-2-instruct-1b | Tier 2: Benchmark Platform | 2026-02-25 | Yes |
| 12 | https://arxiv.org/html/2502.02737v1 | Tier 1: Research Paper | 2026-02-25 | Yes |
| 13 | https://arxiv.org/html/2408.00118v1 | Tier 1: Research Paper | 2026-02-25 | Yes |
| 14 | https://github.com/jzhang38/TinyLlama | Tier 1: Official Repo | 2026-02-25 | Yes |
| 15 | https://apxml.com/models/smollm3-3b | Tier 2: Model Database | 2026-02-25 | Partial |
| 16 | https://apxml.com/models/gemma-2-2b | Tier 2: Model Database | 2026-02-25 | Partial |
| 17 | https://www.marktechpost.com/2024/10/31/smollm2-released | Tier 3: Tech News | 2026-02-25 | Yes |

### Sources Cited in Findings

| # | URL | Citation Context |
|---|-----|-----------------|
| 1 | https://huggingface.co/microsoft/Phi-4-mini-instruct | Phi-4-mini benchmark scores (MMLU, GSM8K, MMLU-Pro), comparison tables |
| 2 | https://huggingface.co/blog/smollm3 | SmolLM3-3B benchmarks, architecture, training details, dual-mode reasoning |
| 3 | https://www.bentoml.com/blog/the-best-open-source-small-language-models | Model comparisons, Ministral-3B specs, Qwen3-0.6B limitations, Gemma-3n |
| 4 | https://artificialanalysis.ai/models/qwen3-0.6b-instruct | Qwen3-0.6B inference speed (189 tok/s), intelligence index |
| 5 | https://localaimaster.com/blog/small-language-models-guide-2026 | VRAM tables, inference speed by hardware, MMLU comparison table |
| 6 | https://blog.premai.io/best-lightweight-language-models-worth-running/ | VRAM requirements by quantization, Qwen3 series RAM needs |
| 7 | https://qwenlm.github.io/blog/qwen2.5-llm/ | Qwen2.5 small model benchmarks, 0.5B vs Gemma2-2.6B |
| 8 | https://ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices/ | Llama 3.2 1B/3B BFCL V2, IFEval, MMLU scores |
| 9 | https://artificialanalysis.ai/models/llama-3-2-instruct-1b | Llama 3.2 1B inference speed (189 tok/s) |
| 10 | https://arxiv.org/html/2502.02737v1 | SmolLM2-1.7B benchmark scores, training methodology |
| 11 | https://arxiv.org/html/2408.00118v1 | Gemma 2 2B MMLU score, Chatbot Arena rating |
| 12 | https://github.com/jzhang38/TinyLlama | TinyLlama specs, benchmark averages |
| 13 | https://qwenlm.github.io/blog/qwen3/ | Qwen3 family performance scaling |

## Evaluation

**Confidence: High.** The sub-7B model landscape as of early 2026 is well-documented through official model cards, benchmark platforms, and research papers. Benchmark data for the leading models (Phi-4-mini, Llama 3.2, SmolLM3, Qwen2.5/3) is available from Tier 1 sources with consistent cross-validation.

**Key Uncertainties:**
- Standardized head-to-head inference speed benchmarks on identical hardware are lacking; reported speeds come from different platforms and configurations, making direct comparison approximate.
- Tool-calling benchmarks (BFCL V2) are only available for a subset of models; Phi-4-mini's tool-calling reliability in production is flagged as a concern on its own model card despite strong general benchmarks.
- Qwen3 0.6B and 1.7B are relatively new, and community validation beyond official benchmarks is still accumulating.
- Fine-tuning potential for domain-specific tasks (e.g., picobot tool routing) could significantly change the ranking; a fine-tuned 1B model may outperform a general-purpose 3B model on a narrow task.

**Practical Recommendation for Picobot:** Start with Qwen3-0.6B (Q4, ~400MB) for intent classification/routing and Llama 3.2 3B or Phi-4-mini (Q4, ~2-2.5GB) for extraction and structured output. Both can run simultaneously on a single consumer GPU with 6GB+ VRAM. If tool calling is the primary use case, prioritize Llama 3.2 3B due to its BFCL V2 scores. If reasoning quality matters more, choose Phi-4-mini or SmolLM3-3B.
