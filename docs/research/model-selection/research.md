# Model Selection for Task Tiers (February 2026)

**Date**: 2026-02-25
**Lines of enquiry**: 7 (Anthropic lineup, OpenAI lineup, large local models, mid-size local models, small local models, benchmark comparisons, deployment practicalities)
**Sources consulted**: 80+ across official docs, model cards, benchmark platforms, research papers, and community publications

## Executive Summary

As of February 2026, the model landscape has three distinct tiers that map cleanly to task complexity. For **high-reasoning tasks** (complex multi-file code editing, deep scientific reasoning, long-horizon agentic execution), cloud API models remain clearly superior — Claude Opus 4.6 and GPT-5.2 lead on the hardest benchmarks (SWE-bench Pro, ARC-AGI-2, GPQA Diamond) with 15-30 point advantages over the best open models. For **medium tasks** (routine coding, general Q&A, standard reasoning), top open-source models (Qwen 3.5, DeepSeek V3.2) are within 3-6 points of API models on most benchmarks, and cost-efficient API models (Claude Haiku 4.5, GPT-5 nano) offer excellent value. For **simple tasks** (classification, extraction, tool routing), small local models (Phi-4-mini 3.8B, Llama 3.2 3B, Qwen3-0.6B) provide sufficient quality at negligible cost with sub-100ms latency.

On a 96GB shared VRAM system, the practical sweet spot for local models is the 14B-32B range at Q4 quantization (8-22GB VRAM, 25-70 tok/s), leaving headroom for multiple simultaneous models. A 70B model at Q4 (~46GB) fits but yields only 8-15 tok/s with limited context headroom — suitable for batch processing, not interactive agent loops.

---

## 1. Cloud API Models

### Anthropic Claude

| Model | ID | Input/Output $/MTok | Context | Max Output | Best For |
|-------|----|---------------------|---------|------------|----------|
| **Opus 4.6** | `claude-opus-4-6` | $5 / $25 | 200K (1M beta) | 128K | Highest reasoning, agentic, complex code |
| **Sonnet 4.6** | `claude-sonnet-4-6` | $3 / $15 | 200K (1M beta) | 64K | Medium-high: near-Opus quality at 40% less |
| **Haiku 4.5** | `claude-haiku-4-5-20251001` | $1 / $5 | 200K | 64K | Simple-medium: fast, high-volume, sub-agents |

Key findings:
- Opus 4.6 scores 80.8% SWE-bench Verified, 68.8% ARC-AGI-2, 72.7% OSWorld — the strongest agentic model available.
- Sonnet 4.6 nearly matches Opus (79.6% SWE-bench Verified) at 40% lower cost. Preferred over Opus 4.5 in Claude Code user testing 59% of the time.
- Haiku 4.5 achieves 73.3% SWE-bench Verified — earlier Sonnet-class performance at one-third Sonnet price.
- All three support extended thinking. Opus and Sonnet 4.6 support adaptive thinking (automatic reasoning selection).
- Batch API: 50% discount. Prompt caching: up to 90% savings on repeated context.
- Legacy models (Opus 4.5 at $5/$25, Opus 4/4.1 at $15/$75) still available but superseded.

### OpenAI

| Model | Input/Output $/MTok | Context | Best For |
|-------|---------------------|---------|----------|
| **GPT-5.2 Pro** | $21 / $168 | 400K | Maximum accuracy, research |
| **GPT-5.2 Thinking** | $1.75 / $14 + reasoning | 400K | High reasoning with configurable effort |
| **GPT-5.2 Instant** | $1.75 / $14 | 400K | Everyday high-quality tasks |
| **GPT-5.2-Codex** | $1.75 / $14 | 400K | Agentic coding, context compaction |
| **o3** | $2 / $8 | 200K | Math/science reasoning |
| **o3-pro** | $20 / $80 | 200K | Maximum reasoning quality |
| **o4-mini** | $1.10 / $4.40 | 200K | Budget reasoning, coding |
| **GPT-5 mini** | $0.25 / $2 | 400K | Medium tasks, cost-efficient |
| **GPT-5 nano** | $0.05 / $0.40 | 400K | Simple tasks, high-volume |
| **GPT-4.1** | $2 / $8 | 1M | Long-context tasks |
| **GPT-4.1 nano** | $0.10 / $0.40 | 1M | Long-context + cheap |
| **gpt-oss-120b** | $0.039 / $0.19 | — | Open-weight, self-hostable |
| **gpt-oss-20b** | $0.03 / $0.14 | — | Open-weight, edge/16GB |

Key findings:
- GPT-5.2 matches Claude Opus on most benchmarks; GPT-5.2 Pro exceeds on some (93.2% GPQA Diamond).
- GPT-5 nano at $0.05/$0.40 is the cheapest cloud option — 100x cheaper than Opus 4.6 on input.
- GPT-4.1 offers 1M context at moderate pricing; GPT-4.1 nano gives 1M context at $0.10/$0.40.
- o-series reasoning models: o3 is the workhorse ($2/$8); o4-mini for budget reasoning ($1.10/$4.40).
- GPT-4o, GPT-4.1, and o4-mini retired from ChatGPT (Feb 13 2026) but remain in the API.
- Open-weight models: gpt-oss-120b near o4-mini reasoning quality; gpt-oss-20b fits 16GB VRAM.

---

## 2. Local Models

### High Reasoning (30B+ params, for complex tasks)

| Model | Params | VRAM (Q4) | Key Benchmarks | Throughput (Apple Si) |
|-------|--------|-----------|----------------|----------------------|
| **DeepSeek-R1-Distill-Qwen-32B** | 32B dense | ~32GB | AIME 72.6%, MATH 94.3%, GPQA 62.1% | 25-35 tok/s |
| **DeepSeek-R1-Distill-Llama-70B** | 70B dense | ~90GB | AIME 70.0%, MATH 94.5%, GPQA 65.2% | 8-15 tok/s |
| **Qwen3-32B** | 32B dense | ~22GB | Strong coding, outperforms QwQ-32B | 25-35 tok/s |
| **Llama 4 Scout** | 109B MoE (17B active) | ~68GB | Multimodal, 10M context | 10-15 tok/s |
| **Qwen 2.5 72B** | 72B dense | ~36GB (Q4), 72GB (FP8) | Strong general-purpose | 8-15 tok/s |
| **Mistral Large 2** | 123B dense | ~73GB | Multilingual, general | 5-10 tok/s |
| **Qwen3-235B-A22B** *(offload)* | 235B MoE (22B active) | ~107GB (IQ3_K) | AIME 89.2%, HumanEval 91.5% | ~10 tok/s (w/ offload) |

Recommendations:
- **Best reasoning-per-VRAM**: DeepSeek-R1-Distill-Qwen-32B at Q8 (~65GB). Outperforms OpenAI o1-mini. Comfortable in 96GB with room for a second model.
- **Best coding**: Qwen3-32B at Q4 (~22GB). Strong code generation with fast throughput.
- **Maximum quality within 96GB**: DeepSeek-R1-Distill-Llama-70B at Q4 (~90GB). Slightly better GPQA/breadth than the 32B, but slow (8-15 tok/s) with no VRAM headroom.
- **If willing to accept CPU offloading**: Qwen3-235B-A22B at IQ3_K delivers substantially stronger reasoning than anything fitting entirely in 96GB, at ~10 tok/s.

### Medium Tasks (7B-30B params, workhorse tier)

| Model | Params | VRAM (Q4) | Strengths | Throughput |
|-------|--------|-----------|-----------|------------|
| **Phi-4** | 14B | ~8-10GB | General reasoning (MMLU 84.8, MATH 80.4) | 50-70 tok/s |
| **Phi-4-reasoning** | 14B | ~8-10GB | Math/coding (AIME 75.3, HumanEval+ 92.9) | 50-70 tok/s |
| **Qwen 2.5 Coder 14B** | 14B | ~9GB | Code (HumanEval ~89%) | 50-70 tok/s |
| **Qwen3-8B** | 8B | ~6GB | Outperforms Qwen2.5-14B on 15 benchmarks | 60-120 tok/s |
| **DeepSeek-R1-Distill-Qwen-14B** | 14B | ~8GB | Math reasoning (AIME 69.7%, MATH 93.9%) | 50-70 tok/s |
| **GPT-OSS-20B** | 20B | ~12GB | LiveCodeBench 77.7%, AIME 89.3% | ~42 tok/s |
| **Gemma 3 27B** | 27B | ~16GB | Multimodal, 140+ languages, 128K context | 25-40 tok/s |
| **Qwen3-30B-A3B** (MoE) | 30B (3B active) | ~19GB | 6x faster than dense 32B, good reasoning | 140-190 tok/s |

Recommendations:
- **General workhorse**: Phi-4 14B at Q4 (~9GB). Best aggregate benchmarks at this size.
- **Coding specialist**: Qwen 2.5 Coder 14B or 32B. The 7B variant (88.4% HumanEval) is exceptional for its size.
- **Maximum throughput**: Qwen3-30B-A3B activates only 3B params per token, achieving 140-190 tok/s while maintaining 30B-quality reasoning.
- **Best 8B**: Qwen3-8B. Newer generation quality matching or exceeding prior-gen 14B models.

### Simple Tasks (sub-7B, fast inference)

| Model | Params | VRAM (Q4) | Best For | Throughput |
|-------|--------|-----------|----------|------------|
| **Phi-4-mini** | 3.8B | ~2.5GB | Reasoning, math (MMLU 67.3, GSM8K 88.6) | 40-60 tok/s |
| **SmolLM3-3B** | 3B | ~2GB | Flexible think/no-think mode | 40-60 tok/s |
| **Llama 3.2 3B** | 3B | ~2GB | Tool calling (BFCL V2: 67.0, IFEval: 77.4) | 40-60 tok/s |
| **Qwen3-0.6B** | 0.75B | ~0.4GB | Ultra-fast routing/classification | 189+ tok/s |
| **SmolLM2-1.7B** | 1.7B | ~1GB | Instruction following (IFEval 56.7) | 60+ tok/s |
| **Llama 3.2 1B** | 1B | ~0.7GB | Summarization, rewriting | 189 tok/s |

Recommendations:
- **Tool routing**: Llama 3.2 3B (best BFCL V2 score) or Qwen3-0.6B (fastest, ~400MB).
- **Structured extraction**: Phi-4-mini (strongest reasoning at this size) or SmolLM3-3B (think/no-think flexibility).
- **Ultra-low latency classification**: Qwen3-0.6B at Q4 (~400MB). Sub-50ms per decision.
- Sharp capability cliff below 3B for tool calling — the 1B tier is only suitable for classification and simple text processing.

---

## 3. Benchmark Comparison: Cloud vs Local

### Where local models match cloud models
- **MMLU** (general knowledge): 2-6 point gap (DeepSeek V3.2/Qwen 3.5 at 88.5 vs Claude Opus 4.6 at 91.0)
- **MATH Level 5**: Near-parity (DeepSeek R1 96.6%, Qwen3-Max 97.1% vs GPT-5 98.1%)
- **LiveCodeBench** (algorithmic coding): GLM-4.7 Thinking matches GPT-5.2 at ~89%
- **HumanEval**: Saturated — most top models above 90%

### Where cloud models still lead significantly
- **SWE-bench Pro** (hard SE): Claude 45.9% vs DeepSeek V3P2 15.6% — 30+ point gap
- **SWE-bench Verified**: Claude 80.8% vs best open model ~76% — 5 point gap
- **GPQA Diamond** (grad-level science): GPT-5.2 93.2% vs DeepSeek V3.2 79.9% — 13 point gap
- **ARC-AGI-2** (abstract reasoning): Claude 68.8% — open model scores sparsely reported
- **Chatbot Arena Elo**: Top 5 entirely closed models (Claude Opus 4.6 #1 at 1505)
- **Agentic/multi-step tasks**: Closed models show meaningfully better long-horizon completion

### Key insight
The gap is largest on the **hardest, most agentic tasks** — exactly the tasks Picobot's agent loop performs. For routine work, local models are viable substitutes. For complex agent orchestration, API models remain significantly more capable.

**Quantization caveat**: Most benchmark scores are for full-precision models. Running quantized (Q4) on local hardware degrades scores by an estimated 2-5 points, widening the practical gap further.

---

## 4. Deployment on 96GB Shared VRAM

### Serving Frameworks
- **Ollama**: Best for development and multi-model management. Supports 3+ simultaneous models. Easiest setup.
- **vllm-mlx**: Production serving on Apple Silicon. Continuous batching, OpenAI-compatible API, 21-87% throughput improvement over llama.cpp. Emerging but promising.
- **llama.cpp server**: Middle ground — more control than Ollama, less complexity than vllm-mlx.
- **vLLM / SGLang**: NVIDIA only. SGLang achieves 16,215 tok/s on H100, 29% above vLLM. Not for Apple Silicon.

### Quantization
- **GGUF Q4_K_M**: Community consensus sweet spot. ~0.5-1% accuracy loss vs FP16. Works on all hardware.
- **Q5_K_M / Q6_K**: +15-25% VRAM for marginal quality improvement. Use when VRAM permits.
- **EXL2 / AWQ / GPTQ**: NVIDIA-only advantages. Slightly better quality or speed on CUDA hardware.

### VRAM Budget

| Model Size | Q4_K_M | Q8_0 | FP16 |
|-----------|--------|------|------|
| 8B | 6GB | 9GB | 16GB |
| 14B | 10GB | 16GB | 28GB |
| 32B | 22GB | 35GB | 65GB |
| 70B | 46GB | 75GB | 140GB |

**Hidden cost**: KV cache at long context. A 70B model at 32K context needs ~10GB KV cache; at 128K context needs ~40GB. This makes 70B + long context infeasible on 96GB.

### Recommended Multi-Model Configurations (96GB)

**Config A — Dual model (recommended)**:
- Qwen3-32B Q4_K_M (22GB) + Qwen3-8B Q4_K_M (6GB) = 28GB used
- 60GB headroom for KV cache, OS, batching
- 32B handles reasoning; 8B handles simple tasks

**Config B — Triple tier**:
- 14B Q5 (12GB) + 8B Q4 (6GB) + 3B Q4 (3GB) = 21GB used
- Three-tier routing: complex → medium → simple
- Maximum headroom and throughput

**Config C — Single powerhouse**:
- 70B Q4_K_M (46GB) for maximum quality
- Only suitable for batch/offline processing (8-15 tok/s)
- Minimal headroom for long context

### Throughput on Apple Silicon (M4 Max class, 96GB)

| Model Size | Q4 tok/s | Interactive Feel |
|-----------|----------|-----------------|
| 70B | 8-15 | Sluggish, noticeable wait |
| 32B | 25-35 | Acceptable for agent use |
| 14B | 50-70 | Snappy, good for interactive |
| 8B | 60-120 | Very fast |
| 3B | 100-200+ | Near-instant |

---

## 5. Recommended Tier Mapping

### Tier 1: High Reasoning
Complex agent loops, multi-file code editing, deep analysis, novel problem solving.

| Option | Cost | Quality | Latency |
|--------|------|---------|---------|
| **Claude Opus 4.6** | $5/$25 MTok | Best overall | API latency |
| **GPT-5.2 Thinking (high)** | $1.75/$14 + reasoning | Near-best | API latency |
| **o3** | $2/$8 MTok | Excellent reasoning | API latency |
| **DeepSeek-R1-Distill-Qwen-32B** (local) | Free (VRAM) | o1-mini class | 25-35 tok/s |

### Tier 2: Medium
Standard coding, tool use, general reasoning, knowledge work.

| Option | Cost | Quality | Latency |
|--------|------|---------|---------|
| **Claude Sonnet 4.6** | $3/$15 MTok | Near-Opus | API latency |
| **Claude Haiku 4.5** | $1/$5 MTok | Good, fast | API latency |
| **GPT-5 mini** | $0.25/$2 MTok | Good | API latency |
| **o4-mini** | $1.10/$4.40 MTok | Good reasoning | API latency |
| **Phi-4 14B** (local) | Free (VRAM) | Strong at size | 50-70 tok/s |
| **Qwen3-8B** (local) | Free (VRAM) | Matches prior-gen 14B | 60-120 tok/s |

### Tier 3: Simple
Classification, extraction, tool routing, summarization, high-volume processing.

| Option | Cost | Quality | Latency |
|--------|------|---------|---------|
| **GPT-5 nano** | $0.05/$0.40 MTok | Sufficient | API latency |
| **GPT-4.1 nano** | $0.10/$0.40 MTok | Sufficient (1M ctx) | API latency |
| **Llama 3.2 3B** (local) | Free (VRAM, ~2GB) | Good tool calling | 40-60 tok/s |
| **Qwen3-0.6B** (local) | Free (VRAM, ~0.4GB) | Classification only | 189+ tok/s |

---

## 6. Open Questions

- **Quantized model benchmark scores**: Most published benchmarks are full-precision. Actual quality on Q4 consumer hardware is 2-5 points lower — systematic measurements are needed.
- **Agent loop performance**: Single-turn benchmarks don't capture multi-turn tool-calling reliability, which matters most for Picobot. No standardized benchmark exists for this.
- **Qwen3.5-397B**: Released Feb 2026 with impressive scores (AIME 91.3%, LiveCodeBench 83.6%). At ~220GB for Q4 it exceeds 96GB, but aggressive quantization or offloading may be viable. Too new for community validation.
- **Apple Silicon throughput**: M4 Ultra (with higher memory bandwidth than M4 Max) should improve tok/s, but benchmarks are sparse.
- **gpt-oss-20b/120b**: Licensing is Apache 2.0 but real-world quality validation and fine-tuning ecosystem are still emerging.

---

## Sources

See [sources.md](sources.md) for the consolidated list of all sources cited across all 7 lines of enquiry.
