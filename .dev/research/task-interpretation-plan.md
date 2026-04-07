# Research Plan: Pre-Execution Task Interpretation Phase for picobot

**Date**: 2026-03-16
**Mode**: deep
**Agents**: 6

## Lines of Enquiry

1. Empirical evidence: published benchmarks comparing plan-then-act vs. direct ReAct — SWE-bench, GAIA, AgentBench, Plan-and-Solve paper, METR HCAST time-horizon data
2. SWE-bench top agents (Agentless, SWE-agent, Moatless Tools, OpenHands/CodeAct) — architecture of their planning/localization phases
3. Devin, o1/o3 extended thinking, AutoGPT/LangGraph/LlamaIndex — plan-vs-execute splits and decomposition patterns
4. Implementation patterns: single structured LLM call, multi-call pipeline, inline planning token, plan persistence (TODO.md-style), re-evaluation mid-execution
5. Failure modes: over-planning, plan hallucination, plan-execution mismatch, plan drift, planning theater — and mitigations
6. Cost/latency tradeoffs: planning tax, task complexity thresholds, lightweight vs. heavy plans

## Project Context

- picobot: ReAct loop (process_direct() in loop.py), system prompt assembled by ContextBuilder (context.py)
- Planning hook would insert before or at start of the ReAct loop
- Sub-agent infrastructure (spawn tool, SubagentManager) available
- L3-ambiguous eval: agent silently proceeds on "Process the data files and generate a summary report" without stating assumptions — ~67% with prompting, target ~95%+
- TODO.md already exists as plan persistence mechanism
