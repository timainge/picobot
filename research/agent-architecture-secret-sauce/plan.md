# Research Plan: What makes high-quality coding agents effective — system prompts, loops, and architectural patterns

**Date**: 2026-03-06
**Mode**: deep
**Agent count**: 8

## Lines of Enquiry

1. OpenHands (formerly OpenDevin): How does its agent loop work, what goes into its system prompts, and what architectural patterns enable multi-file task completion?
2. SWE-agent: What is the "Agent-Computer Interface" (ACI) design, how does its system prompt structure tasks, and what makes it effective at SWE-bench?
3. Aider: How does repository mapping, edit format selection, and context management help it stay on task across multi-file changes?
4. Cline/Roo Code and Continue: What patterns do IDE-integrated agents use for long-running tasks, user interaction, and maintaining consistency?
5. Claude Code (Anthropic's CLI agent): What system prompt patterns, tool design, and loop mechanics does it use for autonomous task completion?
6. Agent loop architectures compared: ReAct vs plan-and-execute vs iterative refinement — what loop structures do top agents use and how do they handle error recovery and self-correction?
7. Multi-file consistency and long-running task completion: What specific techniques (scratchpads, checklists, context compression, file tracking) keep agents on task across complex changes?
8. System prompt engineering patterns: What common patterns appear across high-quality agent system prompts (role framing, tool instructions, constraint specification, output format control)?

## Project Context Detected

Picobot is a research fork of HKUDS/nanobot focused on agent loop reliability and knowledge architecture. Key entry point is `picobot/agent/loop.py` with a ReAct loop (`process_direct()`). Has sub-agent system with depth tracking, progressive knowledge base, tool groups, MCP integration. This research directly informs picobot's agent loop design.
