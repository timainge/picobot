# Research Plan: Evaluation Framework for AI Agent Capabilities

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 8

## Lines of Enquiry

1. What existing AI agent benchmarks and eval suites exist (SWE-bench, WebArena, GAIA, AgentBench, ToolBench, OSWorld, BrowserGym) and what do they measure?
2. How do agent eval frameworks work technically — task definitions, environment setup, LLM-as-judge patterns, scoring rubrics, reproducibility?
3. What metrics beyond task success are used for agent evaluation — token efficiency, tool call count, elapsed time, parallelisation, cost per task, error recovery rate?
4. What would a good difficulty ramp look like — easy (single tool call) to hard (multi-step reasoning, multiple tools, sub-agents) tasks that find the drop-off point? What task categories test different capabilities?
5. How should LLM-as-judge be implemented — which models, rubric design, calibration, inter-rater reliability, avoiding judge bias?
6. What real-world tasks can test picobot's core tools (search, fetch, browse, summarize, filesystem, shell) without requiring specialized tools? Task design patterns.
7. How do other AI agent projects run evals in CI — automated runs, regression detection, cost tracking, flaky test handling?
8. Counter-perspective: What are the pitfalls of agent evals — Goodhart's law, benchmark gaming, overfitting to eval tasks, cost of running evals, eval maintenance burden? What's the minimal viable eval suite?

## Project Context Detected

Picobot core tools: search (web), fetch (URLs), browse (Playwright), summarize, filesystem (read/write/list), shell, KB (store/search/list), sub-agent spawn, cron. No specialized tools needed for core evals.
