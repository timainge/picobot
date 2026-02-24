# Research Plan: Channel Integrations (Telegram, Slack) for AI Agent Framework

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 6

## Lines of Enquiry

1. How do existing AI agent frameworks (AutoGPT, LobeChat, Botpress, Rasa) implement Telegram and Slack integrations? What are the common adapter patterns?
2. What are the Telegram Bot API and Slack Bolt/Events API current capabilities and best practices for AI agent use cases (long-running tasks, streaming, rich responses)?
3. What is the adapter architecture — how should a Telegram/Slack adapter bridge to picobot's NDJSON protocol? Message format translation, session management, user identity mapping?
4. How should multi-turn conversations, streaming responses, and tool call visibility work across chat platforms with different message limits and formatting?
5. What are the deployment patterns — self-hosted vs cloud, webhook vs polling, connection management, rate limiting, costs?
6. Counter-perspective: Are Telegram/Slack integrations worth building? What about Discord, Matrix, or a generic webhook adapter? Should picobot focus on a universal adapter pattern rather than platform-specific ones?

## Project Context Detected

Picobot NDJSON protocol: structured JSON messages over stdin/stdout. Already supports streaming. The adapter would translate between chat platform events and NDJSON messages.
