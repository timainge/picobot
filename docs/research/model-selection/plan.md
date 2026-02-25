# Research Plan: Model Selection for Task Tiers (Feb 2026)

**Date**: 2026-02-25
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. Anthropic Claude model lineup — all current models (Opus, Sonnet, Haiku), capabilities, pricing, context windows, and which tasks each excels at
2. OpenAI model lineup — GPT-4o, o-series (o1, o3), mini and nano variants, pricing, capabilities, and task-tier mapping
3. Local models for high reasoning (large, 30B+ params) — DeepSeek, Llama, Qwen, Mistral flagships that fit in 96GB VRAM, with quantization tradeoffs
4. Local models for medium tasks (7B-30B params) — balanced throughput/quality models for everyday coding and text tasks
5. Local models for simple/lightweight tasks (sub-7B) — fast inference models for classification, extraction, summarization
6. Benchmark comparisons across tiers — reasoning, coding, general knowledge benchmarks comparing cloud and local models
7. Practical deployment — VRAM requirements, quantization formats (GGUF, GPTQ, AWQ), serving frameworks (vLLM, llama.cpp, Ollama), throughput considerations for 96GB shared VRAM

## Project Context Detected

Picobot is a Python-based AI agent framework using Anthropic Claude as its primary LLM. The project has a config schema that likely includes model selection. Research is for informing which models to use at different task complexity tiers within the agent loop.
