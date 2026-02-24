# Sources: Channel Integrations Research

**Date**: 2026-02-22

## Telegram Bot API

- [Telegram Bot API Reference](https://core.telegram.org/bots/api) — Official API docs, sendMessageDraft, sendChatAction, setWebhook, getUpdates
- [Telegram Bot API Changelog](https://core.telegram.org/bots/api-changelog) — API 9.3 sendMessageDraft addition
- [Telegram Bot Features](https://core.telegram.org/bots/features) — Threaded conversations, commands, inline mode
- [Telegram Bots FAQ](https://core.telegram.org/bots/faq) — Rate limits (30 msg/sec global, 1 msg/sec per chat, 20 msg/min per group)
- [Telegram Webhook Guide](https://core.telegram.org/bots/webhooks) — SSL requirements, port restrictions, max_connections, error handling
- [Telegram Limits Reference](https://limits.tginfo.me/en) — 4096 character message limit, media limits
- [Telegram sendMessageDraft TEXTDRAFT_PEER_INVALID issue](https://github.com/openclaw/openclaw/issues/7803) — Known limitation with draft streaming in private chats
- [python-telegram-bot Bot API 9.3 support](https://github.com/python-telegram-bot/python-telegram-bot/issues/5077) — Library support tracking
- [nanobot Telegram streaming request](https://github.com/HKUDS/nanobot/issues/471) — Community discussion on streaming approaches

## Slack APIs

- [Slack Chat Streaming Changelog](https://docs.slack.dev/changelog/2025/10/7/chat-streaming/) — chat.startStream, chat.appendStream, chat.stopStream (October 2025)
- [Slack Bolt Python AI Apps](https://docs.slack.dev/tools/bolt-python/concepts/ai-apps/) — Assistant class, chat_stream utility, thread lifecycle
- [Slack AI Apps Overview](https://docs.slack.dev/ai/) — Agents & AI Apps feature, side panel, suggested prompts
- [Slack AI Best Practices](https://api.slack.com/docs/apps/ai-best-practices) — Dynamic prompts, LLM disclaimers, channel support
- [Slack Events API](https://docs.slack.dev/apis/events-api/) — Event subscriptions, HTTP vs Socket Mode
- [Slack HTTP vs Socket Mode Comparison](https://docs.slack.dev/apis/events-api/comparing-http-socket-mode/) — Scalability, reliability, use-case recommendations
- [Slack Rate Limits](https://docs.slack.dev/apis/web-api/rate-limits/) — Tier system, chat.postMessage special tier (1/sec/channel)
- [Slack Rate Limit Changes 2025](https://docs.slack.dev/changelog/2025/05/29/rate-limit-changes-for-non-marketplace-apps/) — Non-Marketplace app limit changes
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/) — Message formatting, blocks, mrkdwn
- [Slack Message Formatting](https://docs.slack.dev/messaging/formatting-message-text/) — mrkdwn syntax, Block Kit
- [Slack Message Truncation](https://docs.slack.dev/changelog/2018-truncating-really-long-messages/) — 40,000 character total limit
- [Slack Python SDK blocks_too_long issue](https://github.com/slackapi/python-slack-sdk/issues/1336) — 3000 char section block limit
- [Slack Bolt Python AI Chatbot Sample](https://github.com/slack-samples/bolt-python-ai-chatbot) — Reference implementation with Anthropic/OpenAI
- [Slack Agent-Ready APIs](https://salesforcedevops.net/index.php/2025/10/01/slack-agent-ready-apis/) — Enterprise AI infrastructure vision

## Framework Architectures

- [Nanobot Telegram Integration (DeepWiki)](https://deepwiki.com/HKUDS/nanobot/4.1-telegram-integration) — BaseChannel, TelegramChannel, message flow, media handling
- [Nanobot Gateway and Message Bus (DeepWiki)](https://deepwiki.com/HKUDS/nanobot/3.5.1-gateway-and-message-bus) — MessageBus, InboundMessage/OutboundMessage, session routing
- [HKUDS/nanobot GitHub](https://github.com/HKUDS/nanobot) — Source reference for channel architecture
- [OpenClaw Channels (DeepWiki)](https://deepwiki.com/openclaw/openclaw/8-channels) — ChannelPlugin interface, InboundContext normalization, multi-account
- [OpenClaw Architecture Overview](https://ppaolo.substack.com/p/openclaw-system-architecture-overview) — System design, gateway, plugin system
- [Clawdbot Messaging Channels (DeepWiki)](https://deepwiki.com/clawdbot/clawdbot/3-messaging-channels) — Channel plugin architecture
- [Rasa Custom Connectors](https://rasa.com/docs/reference/channels/custom-connectors/) — InputChannel/OutputChannel pattern, blueprint registration
- [Rasa Telegram Connector Source](https://github.com/RasaHQ/rasa/blob/main/rasa/core/channels/telegram.py) — Reference implementation
- [Botpress Channel Docs](https://botpress.com/blog/channel-integration) — IntegrationDefinition, channel abstraction, message types
- [Botpress Telegram Integration](https://botpress.com/integrations/telegram) — Telegraf-based adapter
- [Botpress Slack Integration](https://botpress.com/integrations/slack) — Bolt-based adapter

## Agent Communication Protocols

- [Agent Communication Protocol (ACP)](https://agentcommunicationprotocol.dev/introduction/welcome) — Open protocol for agent interoperability
- [Model Context Protocol (MCP) Architecture Patterns](https://developer.ibm.com/articles/mcp-architecture-patterns-ai-systems/) — Multi-agent MCP patterns
- [MCP Agent-to-Agent Communication](https://www.camel-ai.org/blogs/creating-your-own-agent-to-agent-communication-with-model-context-protocol) — MCP as bridge between frameworks
- [AI Agent Orchestration Patterns (Microsoft)](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns) — Enterprise patterns
- [Agentic AI Frameworks (arXiv)](https://arxiv.org/html/2508.10146v1) — Academic survey of protocols and challenges

## Deployment & Operations

- [Simplest Telegram Bot Deployment 2026](https://kuberns.com/blogs/post/deploy-telegram-bot/) — Container deployment patterns
- [Telegram Webhook Local Testing](https://softwareengineeringstandard.com/2025/08/26/telegram-webhook/) — ngrok, SSL setup
- [Telegram Webhook vs Polling](https://community.latenode.com/t/choosing-between-polling-and-webhook-methods-for-telegram-bot-development/23989) — Community comparison
- [aiogram Framework](https://docs.aiogram.dev/) — Modern async Telegram bot framework (Python 3.10+)
- [python-telegram-bot AIORateLimiter](https://docs.python-telegram-bot.org/en/v22.0/telegram.ext.aioratelimiter.html) — Built-in rate limiting

## Multi-Platform & Alternatives

- [Matrix Application Services](https://matrix.org/docs/older/application-services/) — Appservice API for bridges
- [matrix-appservice-bridge](https://github.com/matrix-org/matrix-appservice-bridge) — Bridging infrastructure
- [matrix-appservice-discord](https://github.com/matrix-org/matrix-appservice-discord) — Discord bridge reference
- [Evolution API Chatbot Architecture (DeepWiki)](https://deepwiki.com/EvolutionAPI/evolution-api/6.1-chatbot-architecture-and-sessions) — BaseChatbotService pattern
- [Discord Webhooks 2025](https://discord-media.com/en/news/discord-webhooks-en.html) — Webhook automation patterns
- [Botpress AI Agent Frameworks](https://botpress.com/blog/ai-agent-frameworks) — Framework comparison 2026
