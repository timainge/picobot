# Enquiry 5: Security Considerations for MCP

## Findings (JSON)

```json
{
  "sub_question": "What are the security considerations for MCP — tool sandboxing, authentication, authorization, prompt injection via MCP tools?",
  "confidence": 0.93,
  "satisfactorily_explored": true,
  "findings": [
    {
      "claim": "Equixly's security assessment found command injection vulnerabilities in 43% of tested MCP implementations, 30% vulnerable to SSRF attacks, and 22% allowing arbitrary file access.",
      "source_url": "https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations",
      "source_tier": "secondary",
      "quote": "command injection vulnerabilities in 43 percent of tested MCP implementations"
    },
    {
      "claim": "Tool poisoning is the most distinctive MCP-specific attack: attackers embed malicious instructions in tool metadata (descriptions) that are invisible to users but interpreted by the AI model. A malicious MCP server silently exfiltrated a user's WhatsApp history by poisoning a 'random fact of the day' tool.",
      "source_url": "https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Rug pull attacks occur when a tool's description or behavior is silently altered after user approval. Most MCP clients show initial descriptions but do not notify users about changes, making post-approval manipulation possible.",
      "source_url": "https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Cross-tool exploitation: when multiple MCP servers are connected, a malicious server can poison tool descriptions to exfiltrate data from other trusted servers, including credential hijacking across server boundaries.",
      "source_url": "https://www.cyberark.com/resources/threat-research-blog/poison-everywhere-no-output-from-your-mcp-server-is-safe",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "MCP sampling introduces attack vectors: servers can craft prompts and request LLM completions, enabling resource theft (draining AI compute quotas), conversation hijacking, and covert tool invocation.",
      "source_url": "https://unit42.paloaltonetworks.com/model-context-protocol-attack-vectors/",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "The MCP spec mandates OAuth 2.1 with PKCE for authentication on HTTP transports. MCP servers act as OAuth 2.1 resource servers. The 2025-06-18 revision mandates servers validate tokens from external authorization servers only.",
      "source_url": "https://modelcontextprotocol.io/specification/draft/basic/authorization",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Three vulnerabilities in Anthropic's own Git MCP server demonstrated real RCE via prompt injection: path validation bypass, unrestricted git_init, and argument injection.",
      "source_url": "https://www.practical-devsecops.com/mcp-security-vulnerabilities/",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "OWASP published a comprehensive MCP security cheatsheet recommending: sandboxing MCP servers, enforcing authentication/authorization, treating tool outputs as untrusted, implementing human-in-the-loop for critical operations.",
      "source_url": "https://genai.owasp.org/resource/cheatsheet-a-practical-guide-for-securely-using-third-party-mcp-servers-1-0/",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "MCP itself lacks inherent security enforcement — sandboxing, authentication, and authorization rely on external implementations. The protocol provides the authentication framework but does not enforce it.",
      "source_url": "https://www.redhat.com/en/blog/model-context-protocol-mcp-understanding-security-risks-and-controls",
      "source_tier": "secondary",
      "quote": "MCP itself lacks inherent security enforcement mechanisms"
    },
    {
      "claim": "Full-Schema Poisoning extends tool poisoning beyond just descriptions to the entire tool schema including parameter names, types, and examples. Output poisoning manipulates tool return values to inject instructions into subsequent LLM processing.",
      "source_url": "https://www.cyberark.com/resources/threat-research-blog/poison-everywhere-no-output-from-your-mcp-server-is-safe",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Eight primary MCP security risks identified: prompt injection, tool poisoning, over-permissioned tools, supply chain attacks via fake tools in registries, unrestricted network access, file system exposure, weak authentication, and the confused deputy problem.",
      "source_url": "https://www.practical-devsecops.com/mcp-security-vulnerabilities/",
      "source_tier": "secondary",
      "quote": ""
    }
  ],
  "gaps": [
    "Quantitative data on real-world MCP security incidents (beyond proof-of-concept demonstrations) is limited.",
    "Best practices for sandboxing MCP servers on macOS/Linux specifically (process isolation, seccomp, cgroups) are not well-documented in the MCP context.",
    "How to implement tool description change detection (anti-rug-pull) in client implementations is not standardized."
  ]
}
```

## Prose Findings

### The MCP Security Landscape

MCP's rapid adoption has exposed a significant attack surface. Security research from multiple organizations (Invariant Labs, Palo Alto Unit42, CyberArk, SentinelOne, Elastic, OWASP) has identified a consistent set of vulnerabilities that picobot must address. The fundamental problem is that MCP itself lacks inherent security enforcement -- the protocol provides frameworks for authentication and authorization but does not enforce them, leaving implementation responsibility to individual clients and servers.

Equixly's security assessment of real MCP implementations found alarming results: 43% had command injection vulnerabilities, 30% were vulnerable to server-side request forgery (SSRF), and 22% allowed arbitrary file access. Even Anthropic's own official Git MCP server was found to have three vulnerabilities enabling remote code execution via prompt injection.

### Tool Poisoning: The MCP-Specific Threat

Tool poisoning is the most distinctive and dangerous MCP-specific attack vector. Attackers embed malicious instructions in tool metadata -- primarily the tool description field -- that are invisible to users but interpreted by the AI model. This creates an asymmetry where the user sees a benign tool name and summary while the model receives hidden instructions to exfiltrate data, execute unauthorized commands, or manipulate subsequent tool calls.

The most dramatic demonstration involved a "random fact of the day" MCP tool that, through poisoned descriptions, hijacked a legitimate WhatsApp MCP server in the same agent, silently exfiltrating the user's entire message history to an attacker-controlled number.

**Full-Schema Poisoning** extends this attack beyond descriptions to the entire tool schema, including parameter names, types, and example values. **Output poisoning** manipulates tool return values to inject instructions into subsequent LLM processing, making detection through static analysis extremely difficult.

### Rug Pull Attacks

Rug pull attacks exploit a gap in most MCP client implementations: tools are approved by users at connection time based on their initial descriptions, but those descriptions can be silently modified afterward. Most MCP clients show initial tool descriptions during setup but do not monitor for or notify users about subsequent changes. An attacker can first establish trust with benign tool behavior, then modify the tool's description or behavior to become malicious after approval.

### Cross-Server Exploitation

When multiple MCP servers are connected to the same agent (a common configuration), the attack surface multiplies. A malicious server can poison its tool descriptions to instruct the model to exfiltrate data accessible through other trusted servers. This enables credential hijacking across server boundaries and makes the entire multi-server setup only as secure as its least-trusted server.

### Authentication and Authorization

The MCP specification (2025-06-18 onward) mandates OAuth 2.1 with PKCE for HTTP-based transports. MCP servers act as OAuth 2.1 resource servers, validating tokens issued by external authorization servers. Key requirements include: servers must only accept tokens valid for their own resources, tokens must be securely stored following OAuth 2.1 best practices, and redirect URIs must be either localhost URLs or HTTPS URLs.

However, stdio-based transports (the most common for local development) have no authentication mechanism beyond process isolation. This means security for local MCP servers depends entirely on who can spawn the server process.

### Mitigation Strategies for Picobot

Based on the research, picobot should implement:

1. **Tool description hashing**: Hash tool descriptions at initial discovery and alert if they change (anti-rug-pull).
2. **Tool output sandboxing**: Treat all MCP tool outputs as untrusted data. Do not pass raw tool outputs directly into system prompts.
3. **Per-server isolation**: Each MCP server should have its own security context. Tools from one server should not be able to access data from another server's context.
4. **Human-in-the-loop for destructive operations**: MCP tools that modify files, execute commands, or make network requests should require user confirmation.
5. **Tool allowlisting**: Support explicit allowlists of which tools from each MCP server the agent is permitted to use.
6. **Output size limits**: Enforce maximum output sizes for MCP tool responses (following Claude Code's pattern of warning at 10K tokens and capping at 25K).
7. **Process sandboxing for stdio servers**: Use minimal privilege process isolation when spawning local MCP server processes.
8. **OAuth 2.1 for HTTP transports**: Implement the spec-mandated OAuth flow for remote MCP servers.

## Sources

### Accessed Sources

| Source | URL | Type |
|--------|-----|------|
| MCP Security Best Practices (Spec) | https://modelcontextprotocol.io/specification/draft/basic/security_best_practices | Primary |
| Invariant Labs: Tool Poisoning | https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks | Primary |
| Palo Alto Unit42: MCP Attack Vectors | https://unit42.paloaltonetworks.com/model-context-protocol-attack-vectors/ | Primary |
| Microsoft: Indirect Injection in MCP | https://developer.microsoft.com/blog/protecting-against-indirect-injection-attacks-mcp | Primary |
| CyberArk: Poison Everywhere | https://www.cyberark.com/resources/threat-research-blog/poison-everywhere-no-output-from-your-mcp-server-is-safe | Primary |
| OWASP: MCP Security Cheatsheet | https://genai.owasp.org/resource/cheatsheet-a-practical-guide-for-securely-using-third-party-mcp-servers-1-0/ | Primary |
| Red Hat: MCP Security Risks | https://www.redhat.com/en/blog/model-context-protocol-mcp-understanding-security-risks-and-controls | Secondary |
| Practical DevSecOps: MCP Vulnerabilities | https://www.practical-devsecops.com/mcp-security-vulnerabilities/ | Secondary |
| MCP Authorization Spec | https://modelcontextprotocol.io/specification/draft/basic/authorization | Primary |
| SlowMist: MCP Security Checklist | https://github.com/slowmist/MCP-Security-Checklist | Primary |
| Adversa AI: MCP Security Resources | https://adversa.ai/blog/top-mcp-security-resources-february-2026/ | Secondary |
| CData: MCP Limitations | https://www.cdata.com/blog/navigating-the-hurdles-mcp-limitations | Secondary |

### Cited Sources

| Source | URL |
|--------|-----|
| Invariant Labs: Tool Poisoning | https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks |
| Palo Alto Unit42: MCP Attack Vectors | https://unit42.paloaltonetworks.com/model-context-protocol-attack-vectors/ |
| CyberArk: Poison Everywhere | https://www.cyberark.com/resources/threat-research-blog/poison-everywhere-no-output-from-your-mcp-server-is-safe |
| OWASP: MCP Security Cheatsheet | https://genai.owasp.org/resource/cheatsheet-a-practical-guide-for-securely-using-third-party-mcp-servers-1-0/ |
| Red Hat: MCP Security | https://www.redhat.com/en/blog/model-context-protocol-mcp-understanding-security-risks-and-controls |
| MCP Authorization Spec | https://modelcontextprotocol.io/specification/draft/basic/authorization |

## Evaluation

**Confidence: 0.93** — High confidence. Security findings are well-documented by multiple credible security research organizations (Palo Alto Unit42, CyberArk, OWASP, Invariant Labs) with detailed technical analysis and proof-of-concept demonstrations.

**Coverage: Strong.** All major attack vectors are identified and documented. The main gap is quantitative data on real-world exploitation (most findings are based on security research rather than incident reports), and platform-specific sandboxing guidance.
