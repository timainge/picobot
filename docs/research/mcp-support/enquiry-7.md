# Enquiry 7: Counter-Perspective — Is MCP the Right Protocol?

## Findings (JSON)

```json
{
  "sub_question": "Counter-perspective: Is MCP the right protocol or is it overhyped? What are the limitations, alternatives (OpenAI function calling, tool-use standards), and risks of betting on MCP?",
  "confidence": 0.87,
  "satisfactorily_explored": true,
  "findings": [
    {
      "claim": "MCP lacks tool governance, versioning, and lifecycle management. Its scope is limited to discovery and invocation, omitting crucial aspects that can lead to inconsistent implementations and interoperability challenges.",
      "source_url": "https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations",
      "source_tier": "secondary",
      "quote": "scope is currently limited to discovery and invocation"
    },
    {
      "claim": "Context bloat is a practical problem: 10 MCP servers with 5 tools each creates 50 tool definitions in the model's context window, increasing costs while only a small subset of tools is used per request.",
      "source_url": "https://cefboud.com/posts/is-mcp-overhyped/",
      "source_tier": "secondary",
      "quote": "will definitely not scale with current model capabilities"
    },
    {
      "claim": "MCP's OAuth integration has challenges and is not completely streamlined, particularly regarding client registration for dynamic or ephemeral agents.",
      "source_url": "https://cefboud.com/posts/is-mcp-overhyped/",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Concerns about premature standardization: critics argue a protocol barely a year old has not proven its robustness, comparing unfavorably to mature projects like Kubernetes that took years to stabilize.",
      "source_url": "https://cefboud.com/posts/is-mcp-overhyped/",
      "source_tier": "secondary",
      "quote": "far too early for a protocol that is barely a year old"
    },
    {
      "claim": "Each LLM provider has its own function calling format (OpenAI function calling, Anthropic tool use, Google function calling). MCP avoids this vendor lock-in by being provider-agnostic — the same MCP server works with any LLM.",
      "source_url": "https://www.descope.com/blog/post/mcp-vs-function-calling",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "For simple applications with a single model provider, function calling remains the quickest path. MCP adds overhead that is only justified when cross-runtime portability, shared integrations, or multi-server tool aggregation are needed.",
      "source_url": "https://zilliz.com/blog/function-calling-vs-mcp-vs-a2a-developers-guide-to-ai-agent-protocols",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Google's A2A (Agent-to-Agent) protocol, announced April 2025 with 50+ tech partners, has faded by September 2025. Development slowed significantly as the ecosystem consolidated around MCP. Google Cloud itself started adding MCP compatibility.",
      "source_url": "https://blog.fka.dev/blog/2025-09-11-what-happened-to-googles-a2a/",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "A2A and MCP are complementary, not competitive: A2A handles agent-to-agent communication (horizontal) while MCP handles agent-to-tool communication (vertical). However, A2A's practical relevance has diminished.",
      "source_url": "https://trickle.so/blog/google-a2a-vs-mcp",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Security is MCP's most significant weakness: 43% of implementations have command injection vulnerabilities, tool poisoning and rug pull attacks are well-documented, and the protocol itself lacks inherent security enforcement.",
      "source_url": "https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Despite limitations, MCP has achieved de facto standard status. OpenAI, Google, Anthropic, Microsoft, and most major AI tooling companies have adopted it. The network effects make it increasingly difficult for alternatives to gain traction.",
      "source_url": "https://www.thoughtworks.com/en-us/insights/blog/generative-ai/model-context-protocol-mcp-impact-2025",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "MCP does not enforce a comprehensive error-handling standard, leading to inconsistent implementations across the ecosystem.",
      "source_url": "https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations",
      "source_tier": "secondary",
      "quote": ""
    }
  ],
  "gaps": [
    "Quantitative performance comparisons between MCP tool invocation and native function calling are not available.",
    "Long-term protocol stability — how many breaking changes will future spec versions introduce — is unknowable.",
    "Whether Anthropic will maintain MCP as an open standard or eventually favor proprietary extensions is uncertain."
  ]
}
```

## Prose Findings

### The Case Against MCP

Several legitimate criticisms of MCP deserve consideration before picobot commits to full implementation.

**Context Bloat**: The most practical problem is that MCP's tool aggregation model does not scale well with current LLM context windows. Connecting 10 MCP servers with 5 tools each produces 50 tool definitions that must be included in every LLM call. This increases token costs, slows response times, and wastes context window capacity on tools that are never invoked in a given request. The current spec offers no built-in mechanism for lazy tool loading or dynamic tool selection based on the conversation context.

**Premature Standardization**: MCP is barely a year old. Critics argue it has not proven its robustness as a protocol, drawing unfavorable comparisons to mature infrastructure projects like Kubernetes that took years of battle-testing before reaching stable status. The spec has already gone through three major revisions in 12 months (2025-03-26, 2025-06-18, 2025-11-25), each introducing significant changes. Building on a rapidly evolving foundation carries risk.

**Security Deficit**: As detailed in Enquiry 5, MCP's security model is inadequate. 43% of tested implementations have command injection vulnerabilities. The protocol provides authentication frameworks but does not enforce them. Tool poisoning and rug pull attacks are well-documented and not yet adequately addressed by the spec.

**Missing Lifecycle Management**: MCP covers tool discovery and invocation but not tool governance, versioning, deprecation, or lifecycle management. There is no standard way to handle breaking changes in tool schemas, no version negotiation beyond the protocol version itself, and no mechanism for tool deprecation notices.

**OAuth Complexity**: The OAuth 2.1 integration for HTTP transports is complex and not yet fully streamlined, particularly for ephemeral or dynamic agent clients that need lightweight authentication flows.

### The Case For MCP (Despite Limitations)

**Network Effects Have Won**: MCP has achieved de facto standard status. OpenAI, Google, Anthropic, Microsoft, LangChain, and most major AI tooling companies have adopted it. Over 17,000 MCP servers exist in the ecosystem. The network effects are now self-reinforcing — new tools are built as MCP servers because that is where the clients are, and new clients adopt MCP because that is where the tools are.

**The Alternatives Are Worse**: The only real alternatives are: (a) provider-specific function calling, which locks you into a single LLM vendor and requires reimplementing every tool integration per provider; (b) Google's A2A protocol, which has effectively faded — even Google Cloud added MCP compatibility; (c) custom protocols, which carry the full burden of ecosystem building. MCP may be imperfect, but it is the only protocol with critical mass.

**Vendor Portability**: Each LLM provider has its own function calling format. MCP provides a provider-agnostic standard where the same MCP server works with any LLM. For picobot, which may switch between providers, this portability is valuable.

**The Spec Is Improving**: The three revisions in 12 months represent active improvement, not instability. The 2025-06-18 revision added OAuth 2.1. The 2025-11-25 revision added Tasks (async), server discovery, and governance formalization. The trajectory is toward production-readiness.

### MCP vs. Function Calling: When Each Makes Sense

**Function calling is better when**: You use a single LLM provider, have a handful of tools, need tight latency, and want minimal dependencies. The tool definitions are embedded directly in LLM requests with zero network overhead beyond the LLM call itself.

**MCP is better when**: You need cross-model portability, shared tool integrations across multiple agents or products, multi-server tool aggregation, or want to leverage the existing ecosystem of 17,000+ servers. The JSON-RPC overhead is small compared to the ecosystem benefits.

For picobot specifically, MCP is the right choice because: (a) picobot is provider-agnostic (multiple LLM providers in config), (b) the tool ecosystem provides capabilities picobot does not have natively (databases, cloud services), and (c) exposing picobot's unique capabilities (KB, sub-agents) via MCP makes picobot composable with other AI tools.

### Risk Mitigation Strategy

To mitigate MCP's risks, picobot should:

1. **Layer MCP on top of the existing tool system** rather than replacing it. Built-in tools remain native; MCP is an additional tool source and exposure mechanism.
2. **Implement lazy tool loading** to address context bloat — only inject MCP tool definitions when the conversation context suggests they are relevant.
3. **Pin to a specific spec version** (2025-11-25) and upgrade deliberately, testing compatibility before adopting new spec versions.
4. **Invest heavily in security** (tool description hashing, output sandboxing, per-server isolation) to compensate for MCP's security deficit.
5. **Keep the MCP dependency optional** — picobot should work without MCP installed, with MCP features activated when the `mcp` package is present.

## Sources

### Accessed Sources

| Source | URL | Type |
|--------|-----|------|
| Is MCP Overhyped? | https://cefboud.com/posts/is-mcp-overhyped/ | Secondary |
| CData: MCP Limitations | https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations | Secondary |
| Descope: MCP vs Function Calling | https://www.descope.com/blog/post/mcp-vs-function-calling | Secondary |
| Zilliz: Function Calling vs MCP vs A2A | https://zilliz.com/blog/function-calling-vs-mcp-vs-a2a-developers-guide-to-ai-agent-protocols | Secondary |
| fka.dev: What Happened to A2A? | https://blog.fka.dev/blog/2025-09-11-what-happened-to-googles-a2a/ | Secondary |
| Trickle: A2A vs MCP | https://trickle.so/blog/google-a2a-vs-mcp | Secondary |
| Thoughtworks: MCP Impact 2025 | https://www.thoughtworks.com/en-us/insights/blog/generative-ai/model-context-protocol-mcp-impact-2025 | Secondary |
| Merge: MCP Alternatives | https://www.merge.dev/blog/model-context-protocol-alternatives | Secondary |
| Informatica: MCP Innovation or Buzz | https://www.informatica.com/blogs/disruptive-innovation-or-industry-buzz-understanding-model-context-protocols-role-in-data-driven-agentic-ai.html | Secondary |
| Koyeb: A2A and MCP Protocol Wars | https://www.koyeb.com/blog/a2a-and-mcp-start-of-the-ai-agent-protocol-wars | Secondary |

### Cited Sources

| Source | URL |
|--------|-----|
| Is MCP Overhyped? | https://cefboud.com/posts/is-mcp-overhyped/ |
| CData: MCP Limitations | https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations |
| Descope: MCP vs Function Calling | https://www.descope.com/blog/post/mcp-vs-function-calling |
| Zilliz: Function Calling vs MCP vs A2A | https://zilliz.com/blog/function-calling-vs-mcp-vs-a2a-developers-guide-to-ai-agent-protocols |
| Thoughtworks: MCP Impact | https://www.thoughtworks.com/en-us/insights/blog/generative-ai/model-context-protocol-mcp-impact-2025 |

## Evaluation

**Confidence: 0.87** — Good confidence. The arguments for and against MCP are well-supported by multiple independent sources. The risk assessment is based on documented limitations and the observable trajectory of the ecosystem.

**Coverage: Good.** Both sides of the argument are represented. The main unknowable factor is MCP's long-term governance trajectory — whether Anthropic will maintain it as a genuinely open standard or introduce proprietary extensions.
