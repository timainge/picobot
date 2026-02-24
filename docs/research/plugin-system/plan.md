# Research Plan: Lightweight Plugin System for AI Agent Framework

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 8

## Lines of Enquiry

1. How do Claude Code plugins work — directory structure, plugin.json manifest, skills, commands, hooks, agents, MCP integration? What makes the system effective?
2. How does OpenAI Codex/ChatGPT plugin system work — manifest format, tool definitions, auth patterns? How does it compare to Claude Code's approach?
3. How do other AI agent frameworks implement plugins (AutoGPT, CrewAI, LangChain tools, Semantic Kernel)? What patterns are common across them?
4. What would a minimal viable plugin system look like for picobot — Python entrypoints, tool registration, context injection, skill files? What's the simplest thing that could work?
5. How should plugins affect context — tool descriptions in system prompt, when to inject plugin context, how to avoid bloating context for irrelevant plugins?
6. Should plugins use MCP as the plugin protocol? What are the pros (standardized, ecosystem) and cons (overhead, complexity) of MCP-as-plugin-system vs a custom lightweight approach?
7. What are the plugin discovery and distribution patterns — npm-style registry, git repos, local directories, pip packages? How do other ecosystems handle this?
8. Counter-perspective: Is a plugin system premature? What if picobot just uses MCP servers for extensibility and keeps a lean core? What's the minimal viable approach that avoids over-engineering?

## Project Context Detected

Picobot tool system: tools are Python classes with execute() methods, JSON schema for parameters, registered in tool registry. System prompt includes tool descriptions. Sub-agents get filtered tool sets based on depth. Currently all tools are in picobot/agent/tools/.
