# Line of Enquiry 7: Local Model Deployment Practicalities

## JSON Findings

```json
{
  "sub_question": "What are the practical deployment considerations for local LLMs on 96GB shared VRAM?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "Serving framework choice depends on use case: Ollama for ease-of-use and multi-model management, llama.cpp for single-user performance on Apple Silicon, vLLM/SGLang for high-concurrency production serving on NVIDIA GPUs, and vllm-mlx as an emerging option for production-grade serving on Apple Silicon.",
      "sources": ["developers.redhat.com (Red Hat vLLM vs llama.cpp)", "decodesfuture.com (2026 comparison)", "github.com/waybarrios/vllm-mlx"],
      "confidence": "high"
    },
    {
      "claim": "On Apple Silicon with 96GB unified memory, a 70B Q4_K_M model requires ~45-50GB for weights alone, leaving limited headroom. A 32B Q4_K_M requires ~22GB, and a 14B Q4_K_M requires ~10-11GB, making the smaller models far more practical for concurrent use.",
      "sources": ["localllm.in (VRAM requirements guide)", "sitepoint.com (70B VRAM guide)"],
      "confidence": "high"
    },
    {
      "claim": "For single-user inference on Apple Silicon (M4 Max class), expect roughly: 70B Q4 at 8-15 tok/s, 32B Q4 at 25-35 tok/s, 14B Q4 at 50-70 tok/s, 8B Q4 at 60-120 tok/s. vllm-mlx adds 21-87% throughput improvement over llama.cpp through continuous batching.",
      "sources": ["arxiv.org/html/2601.19139 (vllm-mlx paper)", "github.com/ggml-org/llama.cpp/discussions/4167", "decodesfuture.com"],
      "confidence": "high"
    },
    {
      "claim": "GGUF Q4_K_M is the community consensus sweet spot for quality-to-size ratio. EXL2 offers finest-grained bit-rate control with best speed on NVIDIA GPUs. AWQ preserves slightly better quality for instruction-following tasks. GPTQ with ExLlama v2 provides strong NVIDIA throughput.",
      "sources": ["oobabooga.github.io (quantization comparison)", "localaimaster.com (AWQ vs GPTQ vs GGUF)"],
      "confidence": "high"
    },
    {
      "claim": "Ollama supports loading multiple models simultaneously (default: 3), with OLLAMA_MAX_LOADED_MODELS and OLLAMA_NUM_PARALLEL controlling concurrency. On 96GB, running a 14B Q4 (~11GB) alongside an 8B Q4 (~6GB) is practical with headroom for context and batching.",
      "sources": ["medium.com/@simeon.emanuilov (Ollama 0.2 concurrency)", "elightwalk.com (multiple Ollama models)"],
      "confidence": "high"
    },
    {
      "claim": "vLLM dominates multi-user scenarios with 19-44x higher throughput than llama.cpp/Ollama under concurrent load, but requires NVIDIA GPUs for full performance. SGLang matches or exceeds vLLM by ~29% on H100 hardware. Neither natively supports Apple Silicon unified memory (vllm-mlx bridges this gap).",
      "sources": ["developers.redhat.com (Red Hat benchmarks)", "research.aimultiple.com (inference engines)", "arxiv.org/html/2601.19139"],
      "confidence": "high"
    },
    {
      "claim": "The practical tradeoff on 96GB: a 70B Q4 model (~45-50GB loaded) leaves minimal room for KV cache at long contexts, yielding 8-15 tok/s. A 14B Q8 model (~16GB loaded) leaves 80GB free for KV cache, batching, and a second model, yielding 40-60 tok/s. The 14B model will feel dramatically more responsive for interactive agent use.",
      "sources": ["localllm.in (VRAM guide)", "sitepoint.com (70B VRAM)", "decodesfuture.com"],
      "confidence": "high"
    },
    {
      "claim": "KV cache memory for long contexts is a critical hidden cost: a 70B model at 32K context uses ~10GB for KV cache alone, and at 128K context ~40GB. This makes 70B models at long contexts infeasible on 96GB even at Q4 quantization.",
      "sources": ["sitepoint.com (70B VRAM requirements)", "localllm.in (VRAM guide)"],
      "confidence": "high"
    }
  ],
  "gaps": [
    "Limited Apple Silicon-specific benchmarks for the newest M4 Ultra / M5 chips with 96GB configurations specifically (most benchmarks use M4 Max 128GB or M3 Max 96GB)",
    "TGI (Text Generation Inference) benchmarks on Apple Silicon are scarce; TGI primarily targets NVIDIA hardware",
    "Real-world agent loop latency (tool call round-trip, not just raw tok/s) is not well benchmarked in public literature",
    "Llama 4 (Scout/Maverick) MoE model performance on Apple Silicon with 96GB is too new for reliable benchmarks"
  ]
}
```

## Findings (Prose)

### Serving Frameworks: Choosing the Right Tool

The local LLM serving landscape in early 2026 has consolidated around a few dominant frameworks, each suited to different deployment scenarios. **Ollama** remains the easiest on-ramp: a single `ollama run` command downloads and serves models with automatic GGUF quantization selection, and since version 0.2 it supports concurrent model loading (defaulting to 3 simultaneous models) and parallel request handling (Red Hat Developer, "Ollama vs. vLLM", 2025; Emanuilov, "Ollama 0.2 Concurrency", Medium). For a Picobot-style agent framework where you want to route different tasks to different models, Ollama's multi-model capability is compelling: you can keep a fast 8B model loaded for simple tasks while a 32B model handles reasoning, with the `OLLAMA_MAX_LOADED_MODELS` and `OLLAMA_NUM_PARALLEL` environment variables controlling resource allocation. **llama.cpp** (which Ollama wraps internally) gives finer control and slightly better single-user performance -- under 6% faster than Ollama in head-to-head tests -- and is the reference implementation for GGUF quantization on Apple Silicon (Red Hat Developer, "vLLM or llama.cpp", 2025). **vLLM** and **SGLang** dominate NVIDIA GPU deployments: SGLang achieves 16,215 tok/s on H100 (29% above vLLM's 12,553 tok/s), and vLLM's PagedAttention delivers 35-44x the throughput of llama.cpp under concurrent load (AIMultiple, "Inference Engines"; Red Hat Developer). However, neither runs natively on Apple Silicon. The emerging **vllm-mlx** project bridges this gap, bringing vLLM's continuous batching and OpenAI/Anthropic-compatible API to Apple Silicon via MLX, with 21-87% throughput improvements over llama.cpp and 4.3x aggregate throughput scaling at 16 concurrent requests (Barrios et al., "Native LLM and MLLM Inference at Scale on Apple Silicon", arXiv 2601.19139, EuroMLSys 2026).

### VRAM Requirements and Quantization Formats

With 96GB of unified memory, the critical question is what fits. Real-world measurements show GGUF Q4_K_M VRAM consumption at 8K context: Llama 3.3 70B requires 45.6GB, Qwen 2.5 72B needs 50.5GB, Qwen 3 32B uses 22.2GB, Qwen3 14B takes 10.7GB, and Llama 3.1 8B needs just 6.2GB (LocalLLM.in, "Ollama VRAM Requirements", 2026). These numbers are for weights plus runtime overhead at 8K context -- extending to 32K context adds roughly 10GB of KV cache for a 70B model, and 128K context demands approximately 40GB of KV cache alone, making long-context 70B inference on 96GB essentially impossible (SitePoint, "VRAM for 70B Models", 2026). For quantization format selection: **GGUF Q4_K_M** is the community consensus sweet spot, offering strong quality (4.33 perplexity on Llama 2-13B, nearly matching AWQ's 4.33 and EXL2's 4.31) at compact size (oobabooga blog, "Quantization Comparison"). On Apple Silicon, GGUF is the practical choice since GPTQ, AWQ, and EXL2 all target CUDA and require NVIDIA hardware for their speed advantages. **EXL2** offers the finest-grained control over bits-per-weight and achieves the highest throughput on NVIDIA GPUs. **AWQ** shows marginally better quality preservation for instruction-following and creative tasks. Higher quantizations like Q5_K_M and Q6_K improve quality but add 15-25% more VRAM; Q8_0 roughly doubles the memory of Q4_K_M.

### Throughput Reality on Apple Silicon

Performance on Apple Silicon is fundamentally memory-bandwidth-bound. The M4 Max (546 GB/s bandwidth) with 128GB unified memory benchmarks show: Qwen3-8B at 4-bit quantization achieves 93 tok/s with vllm-mlx and 77 tok/s with llama.cpp; Llama-3.2-3B at 4-bit reaches 204 tok/s (vllm-mlx) vs 156 tok/s (llama.cpp); and sub-1B models can exceed 500 tok/s (Barrios et al., arXiv 2601.19139). For 70B models specifically, community benchmarks on M-series chips report 8-15 tok/s at Q4 quantization with moderate context windows (llama.cpp Discussion #4167; DecodesFuture, "2026 Comparison"). The M4 Max at 96GB (which has the same memory bandwidth as 128GB variant) should yield nearly identical speeds since the bottleneck is bandwidth, not capacity. M4 Pro systems have lower bandwidth (~273 GB/s) and will see proportionally lower throughput. The upcoming M5 chips show 19-27% performance improvements over M4 thanks to 28% higher memory bandwidth (Apple Machine Learning Research, "Exploring LLMs with MLX and M5 GPU", 2025).

### The 70B vs 14B Tradeoff

This is the central deployment decision for a 96GB system. A **70B Q4_K_M** model loads at ~45-50GB, leaving 46-51GB for the OS (which reserves 8-12GB on macOS), KV cache, and any other processes. At 8K context this is feasible but tight; at 32K context the KV cache alone adds ~10GB, leaving minimal headroom; and at 128K context it simply does not fit. Throughput sits at 8-15 tok/s for single-user inference -- tolerable for batch processing but sluggish for interactive agent use where tool-call round-trips compound latency. A **14B Q8_0** model loads at roughly 16GB, leaving approximately 72GB free after OS overhead. This permits long context windows (32K+ easily), concurrent requests via vllm-mlx's continuous batching, or loading a second model simultaneously. Single-user throughput at 14B is 40-70 tok/s depending on quantization and framework, which feels snappy for interactive use. The quality gap between 70B Q4 and 14B Q8 has narrowed considerably with models like Qwen3-14B showing strong reasoning capabilities, though 70B models still lead on complex multi-step reasoning and knowledge-intensive tasks. A practical middle ground is **32B Q4_K_M** at ~22GB: it leaves 66GB of headroom while delivering 25-35 tok/s and substantially better reasoning than 14B.

### Running Multiple Models Simultaneously

For an agent framework like Picobot that routes different tasks to different model tiers, multi-model deployment is essential. On 96GB, several practical configurations work well. **Configuration A** (dual-model): Qwen3-32B Q4_K_M (22GB) + Qwen3-8B Q4_K_M (6GB) = 28GB, leaving 60GB for context, OS, and batching. The 32B handles reasoning tasks while the 8B handles simple extraction and formatting. **Configuration B** (triple-model): 14B Q5 (12GB) + 8B Q4 (6GB) + 3B Q4 (3GB) = 21GB total, enabling a three-tier routing strategy. **Configuration C** (single powerhouse): 70B Q4_K_M (46GB) for maximum quality when speed is not critical. With Ollama, switching between loaded models takes milliseconds since they remain in memory. Loading a cold model from disk takes 5-30 seconds depending on size. The `OLLAMA_MAX_LOADED_MODELS=3` default works well for Configuration B. For vllm-mlx, each model runs as a separate server process on a different port, which is cleaner for programmatic routing but requires more explicit orchestration.

### Framework Recommendation for Apple Silicon + Picobot

For a 96GB Apple Silicon Mac running Picobot, the recommended stack in February 2026 is: **Ollama** for day-to-day development and interactive use (easiest setup, multi-model support, automatic model management), with **vllm-mlx** as the production serving layer when you need OpenAI/Anthropic API compatibility, continuous batching for concurrent agent requests, and prefix caching for repeated system prompts (which are common in agent loops). Both use GGUF/MLX quantized models from the mlx-community HuggingFace repository. Avoid vLLM and SGLang proper unless you have NVIDIA hardware -- their Apple Silicon support is either nonexistent or experimental. TGI (Text Generation Inference by Hugging Face) similarly targets NVIDIA/AMD GPUs and offers no advantage on Mac. llama.cpp's server mode is a solid middle ground if you want more control than Ollama but less complexity than vllm-mlx.

## Sources

### All Sources Accessed

| # | Source | URL | Type | Date Accessed |
|---|--------|-----|------|---------------|
| 1 | Red Hat Developer - vLLM or llama.cpp | https://developers.redhat.com/articles/2025/09/30/vllm-or-llamacpp-choosing-right-llm-inference-engine-your-use-case | Tier 1 (vendor docs) | 2026-02-25 |
| 2 | Red Hat Developer - Ollama vs vLLM benchmarks | https://developers.redhat.com/articles/2025/08/08/ollama-vs-vllm-deep-dive-performance-benchmarking | Tier 1 (vendor docs) | 2026-02-25 |
| 3 | DecodesFuture - llama.cpp vs Ollama vs vLLM 2026 | https://www.decodesfuture.com/articles/llama-cpp-vs-ollama-vs-vllm-local-llm-stack-guide | Tier 2 (publication) | 2026-02-25 |
| 4 | LocalLLM.in - Ollama VRAM Requirements 2026 | https://localllm.in/blog/ollama-vram-requirements-for-local-llms | Tier 2 (publication) | 2026-02-25 |
| 5 | SitePoint - VRAM for 70B Models 2026 | https://www.sitepoint.com/vram-requirements-70b-models-16gb-gpu-minimum-2026/ | Tier 2 (publication) | 2026-02-25 |
| 6 | Barrios et al. - Native LLM Inference on Apple Silicon (arXiv 2601.19139) | https://arxiv.org/html/2601.19139 | Tier 1 (paper) | 2026-02-25 |
| 7 | vllm-mlx GitHub repository | https://github.com/waybarrios/vllm-mlx | Tier 1 (official repo) | 2026-02-25 |
| 8 | Apple ML Research - MLX and M5 GPU | https://machinelearning.apple.com/research/exploring-llms-mlx-m5 | Tier 1 (vendor research) | 2026-02-25 |
| 9 | oobabooga blog - GPTQ/AWQ/EXL2/GGUF comparison | https://oobabooga.github.io/blog/posts/gptq-awq-exl2-llamacpp/ | Tier 2 (community benchmark) | 2026-02-25 |
| 10 | AIMultiple - LLM Inference Engines comparison | https://research.aimultiple.com/inference-engines/ | Tier 2 (publication) | 2026-02-25 |
| 11 | llama.cpp Discussion #4167 - Apple Silicon performance | https://github.com/ggml-org/llama.cpp/discussions/4167 | Tier 1 (official repo) | 2026-02-25 |
| 12 | Emanuilov - Ollama 0.2 Concurrency | https://medium.com/@simeon.emanuilov/ollama-0-2-revolutionizing-local-model-management-with-concurrency-2318115ce961 | Tier 3 (blog) | 2026-02-25 |
| 13 | Elightwalk - Running Multiple Ollama Models | https://www.elightwalk.com/blog/run-multiple-ollama-models | Tier 3 (blog) | 2026-02-25 |
| 14 | SGLang GitHub repository | https://github.com/sgl-project/sglang | Tier 1 (official repo) | 2026-02-25 |
| 15 | LocalAI Master - AWQ vs GPTQ vs GGUF | https://localaimaster.com/blog/quantization-explained | Tier 2 (publication) | 2026-02-25 |

### Sources Cited in Findings

| # | Source | Used For |
|---|--------|----------|
| 1 | Red Hat Developer (vLLM vs llama.cpp) | Framework comparison, throughput multipliers under concurrent load |
| 2 | Red Hat Developer (Ollama vs vLLM) | Throughput benchmarks (793 vs 41 TPS) |
| 3 | DecodesFuture (2026 comparison) | Apple Silicon throughput numbers, framework feature comparison |
| 4 | LocalLLM.in (VRAM guide) | Specific VRAM requirements per model/quantization at 8K context |
| 5 | SitePoint (70B VRAM) | KV cache memory costs at different context lengths |
| 6 | Barrios et al. (arXiv 2601.19139) | vllm-mlx throughput benchmarks, continuous batching scaling, prefix caching |
| 7 | vllm-mlx GitHub | API compatibility, features, supported models |
| 8 | Apple ML Research (M5) | M5 performance improvements over M4 |
| 9 | oobabooga blog | Perplexity comparison across quantization formats |
| 10 | AIMultiple (inference engines) | SGLang vs vLLM vs LMDeploy H100 throughput |
| 11 | llama.cpp Discussion #4167 | Apple Silicon M-series performance data |
| 12 | Emanuilov (Ollama 0.2) | Multi-model concurrency configuration |

## Evaluation

**Confidence: High.** The core claims around VRAM requirements, quantization quality tradeoffs, and framework performance characteristics are well-supported by multiple independent sources including peer-reviewed papers, vendor benchmarks, and community measurements. The VRAM numbers from LocalLLM.in align with the theoretical calculations from SitePoint, and the throughput data from the vllm-mlx paper corroborates community reports from llama.cpp discussions.

**Key uncertainty:** The exact tok/s numbers for a specific 96GB Apple Silicon configuration depend heavily on the chip variant (M4 Pro vs M4 Max vs M4 Ultra -- each has different memory bandwidth), thermal conditions, context length, and prompt characteristics. The ranges provided (e.g., 8-15 tok/s for 70B Q4) represent the realistic envelope rather than a single point estimate.

**Actionable for Picobot:** The recommendation to use Ollama with a dual-model or triple-model configuration (32B + 8B, or 14B + 8B + 3B) is directly applicable. The vllm-mlx project's OpenAI-compatible API makes it a drop-in backend for Picobot's model routing, and its Anthropic Messages API compatibility is particularly relevant.
