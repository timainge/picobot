# Research Plan: Should picobot adopt PydanticAI or a similar agent framework?

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 8

## Lines of Enquiry

1. What is PydanticAI's current architecture, maturity, and API surface — Agent class, tool system (Toolsets with prefix/filter/prepared/approval), dependency injection, structured output, multi-model support, and how does the ReAct loop work internally?
2. What are PydanticAI's built-in MCP and OpenTelemetry capabilities — MCPServer, FastMCPToolset integration, Logfire/OTel instrumentation — and how do they compare to what picobot would need to build from scratch (per the MCP and OTel research reports)?
3. How do alternative frameworks compare — LangGraph, smolagents (HuggingFace), OpenAI Agents SDK, CrewAI — in terms of agent loop control, tool systems, extensibility, and suitability for a research-focused single-agent framework like picobot?
4. Could picobot's unique features survive adoption of PydanticAI — specifically: progressive knowledge base with git sync, sub-agent spawning with depth tracking, cron scheduling, NDJSON protocol, session management with workspace git commits, budget/token management, and stuck detection?
5. What is the migration cost and architectural compatibility — picobot's current Tool ABC class, ToolRegistry, AgentLoop.process_direct(), streaming, system prompt assembly via context.py — vs PydanticAI's Agent/Tool/Toolset patterns? What would need to be rewritten vs adapted?
6. What do real-world adopters and critics say about PydanticAI — GitHub issues, community feedback, production use cases, limitations encountered, breaking changes history, and how actively maintained is it?
7. What is the "wrap vs adopt" spectrum — could picobot use PydanticAI's tool system and OTel without adopting its agent loop? Can you cherry-pick components, or is it all-or-nothing? What about using it only for sub-agents?
8. Counter-perspective: What are the risks of adopting an external framework — loss of control over the agent loop, framework lock-in, dependency on Pydantic team's roadmap, abstraction leaks, performance overhead, and what is the case for keeping picobot's lean custom implementation?

## Project Context Detected

Picobot is a Python AI agent framework (~2,800 lines) forked from nanobot. Key architecture:
- ReAct loop in `loop.py` with `process_direct()` as primary interface
- Tool ABC class with JSON schema parameters, registered in ToolRegistry
- Progressive KB with git sync, sub-agents with depth tracking, cron scheduler
- NDJSON stdin/stdout protocol, FastAPI web dashboard, TUI dashboard
- Session management with workspace git commits
- Budget management, stuck detection, streaming support
- Prior research found: MCP client needs ~400-600 LOC, OTel needs ~200-300 LOC, plugin system needs ~50-100 LOC for MVP

The plugin system research noted PydanticAI has "the most sophisticated tool composition system through Toolsets" and is "the closest existing design to what picobot could adopt for its tool registry." The MCP research found every major framework has implemented MCP client support with modest effort. The OTel research found PydanticAI has built-in Logfire/OTel integration.
