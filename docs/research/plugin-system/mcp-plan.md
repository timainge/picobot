# Research Plan: MCP Support for AI Agent Frameworks

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. What is MCP's current state — spec version, adoption, major implementations, transport protocols (stdio, SSE, HTTP streaming)?
2. How have other AI agent frameworks (LangChain, CrewAI, AutoGPT, OpenHands, Claude Code) implemented MCP client support? What patterns emerge?
3. How does MCP server mode work — what does it take to expose an agent's tools as an MCP server? What are the design patterns?
4. What is nanobot's MCP implementation (added 2026-02-14) and can/should picobot port or diverge from it?
5. What are the security considerations for MCP — tool sandboxing, authentication, authorization, prompt injection via MCP tools?
6. What MCP servers already exist in the ecosystem that would be most valuable for picobot to consume (filesystem, git, database, web, etc.)?
7. Counter-perspective: Is MCP the right protocol or is it overhyped? What are the limitations, alternatives (OpenAI function calling, tool-use standards), and risks of betting on MCP?

## Project Context Detected

Picobot has its own tool system with JSON schema parameters. Nanobot (upstream) already added MCP. Picobot uses NDJSON for its own protocol.
