# Research Plan: Personal RPA Skill for AI Agent Frameworks

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. What existing AI-powered RPA/browser automation tools exist (Skyvern, LaVague, Browser-Use, AgentQL, Multion) and how mature are they?
2. How do other AI agent frameworks (AutoGPT, CrewAI, LangGraph, OpenHands) handle scheduled browser automation and recurring workflows?
3. What are the best error recovery patterns for browser automation — screenshot capture, DOM diffing, retry strategies, self-healing selectors?
4. Build vs wrap: should picobot build custom RPA on top of Playwright or wrap/integrate an existing AI-RPA tool like Skyvern or Browser-Use?
5. What are the security implications and mitigations for automated form filling, credential storage, and unattended browser sessions?
6. What workflow definition formats exist for RPA (BPMN, YAML DSLs, recorded macros, natural language) and which is most practical for an AI agent?
7. Counter-perspective: Is personal RPA even worth building as a feature? What are the failure modes, maintenance burden, and alternatives (e.g., API integrations, n8n/Zapier)?

## Project Context Detected

Picobot already has: Playwright browser tool, cron scheduler, sub-agent system with depth tracking, NDJSON protocol. The RPA skill would combine these existing capabilities.
