# Line of Enquiry 4: Build vs wrap — should picobot build custom RPA on top of Playwright or wrap an existing AI-RPA tool?

## JSON Findings

```json
{
  "sub_question": "Build vs wrap: should picobot build custom RPA on top of Playwright or wrap/integrate an existing AI-RPA tool like Skyvern or Browser-Use?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "Custom AI RPA development requires 6-12 months to build basic functionality that proven solutions provide immediately, with 3x higher total cost of ownership over two years",
      "source_url": "https://www.skyvern.com/blog/ai-rpa-guide-intelligent-browser-automation/",
      "source_tier": 1,
      "quote": "Teams spending 6-12 months building basic functionality that proven solutions provide immediately"
    },
    {
      "claim": "Skyvern provides a Playwright-compatible SDK that adds AI on top of Playwright, supporting both embedded (local) and remote (cloud) modes",
      "source_url": "https://github.com/Skyvern-AI/skyvern",
      "source_tier": 1,
      "quote": "Playwright-compatible SDK that adds AI functionality on top of Playwright"
    },
    {
      "claim": "Browser-Use requires writing code on top of Playwright for each website, needing engineering resources for building and maintaining automation scripts",
      "source_url": "https://www.skyvern.com/blog/browser-use-vs-hyperbrowser-ai/",
      "source_tier": 1,
      "quote": "Each new website needs configuration"
    },
    {
      "claim": "Skyvern SDK requires Python 3.11+ and can be installed via pip; it can be combined with Playwright actions for hybrid automation",
      "source_url": "https://docs-new.skyvern.com/getting-started/quickstart",
      "source_tier": 1,
      "quote": "Can be combined with Playwright actions to enable hybrid automation workflows"
    },
    {
      "claim": "Browser-Use installs via pip, uses LangChain integration, and supports multiple LLM providers (OpenAI, Anthropic, Google, Ollama)",
      "source_url": "https://github.com/browser-use/browser-use",
      "source_tier": 1,
      "quote": "Make websites accessible for AI agents"
    },
    {
      "claim": "Playwright MCP lacks enterprise features like CAPTCHA solving, 2FA, and complex workflow chaining that businesses need for production automation",
      "source_url": "https://www.skyvern.com/blog/playwright-mcp-reviews-and-alternatives-2025/",
      "source_tier": 1,
      "quote": "Playwright MCP lacks enterprise features like CAPTCHA solving and two-factor authentication"
    },
    {
      "claim": "Picobot already has Playwright as an optional dependency with browser tool implementation, making integration with Browser-Use or Skyvern SDK straightforward",
      "source_url": "local-context",
      "source_tier": 1,
      "quote": "Browser tool requires playwright optional dependency, guarded by PLAYWRIGHT_AVAILABLE sentinel"
    },
    {
      "claim": "Stagehand v3 removed Playwright dependency in favor of modular CDP driver; provides act/agent/extract primitives with AI caching",
      "source_url": "https://www.browserbase.com/blog/stagehand-v3",
      "source_tier": 1,
      "quote": "Removes the Playwright dependency and introduces a modular driver system"
    }
  ],
  "gaps": [
    "No published integration guide for embedding Skyvern SDK or Browser-Use into another agent framework",
    "Dependency conflict potential between picobot's Playwright version and wrapper library's Playwright version",
    "License compatibility analysis not performed (Skyvern AGPL-3.0, Browser-Use Apache 2.0)"
  ]
}
```

## Findings (prose)

The build-vs-wrap decision for picobot involves three viable strategies: (A) build custom RPA on raw Playwright, (B) wrap/integrate an existing AI-RPA library as a dependency, or (C) adopt a hybrid approach with a thin orchestration layer on top of Playwright plus optional AI escalation. Each has distinct trade-offs for a personal-scale agent framework [1][2].

**Option A: Build custom on raw Playwright.** Picobot already has Playwright as an optional dependency with a working browser tool. Building custom RPA would mean adding: selector fallback chains, DOM snapshot capture, screenshot-on-failure, retry logic, and workflow step sequencing. The advantage is zero additional dependencies, full control over behavior, and tight integration with picobot's existing cron scheduler and sub-agent system. The disadvantage is the engineering effort — Skyvern's blog claims custom AI RPA development takes 6-12 months for basic functionality with 3x higher TCO. However, this estimate is for enterprise-grade systems. A personal-scale RPA that handles 80% of use cases (form filling on known sites with deterministic selectors) could be built much faster because it does not need vision models, CAPTCHA solving, or multi-account scaling [1].

**Option B: Wrap Browser-Use or Skyvern SDK.** Both libraries are Python-native and pip-installable. Browser-Use is Apache 2.0 licensed (permissive) and integrates with LangChain, which picobot does not currently use but could adopt. Skyvern SDK is AGPL-3.0 (copyleft), which means any derivative work must also be open-sourced under AGPL — this is a significant licensing constraint for picobot. Browser-Use supports multiple LLM providers including Anthropic and local models via Ollama. Skyvern's SDK requires Python 3.11+ (picobot likely targets 3.11+ already) and can combine Skyvern AI actions with direct Playwright calls in a hybrid mode. The advantage of wrapping is immediate access to AI-powered element identification, self-healing, and the iterative observe-act loop. The disadvantage is dependency coupling: these libraries are fast-moving, may have conflicting Playwright version requirements, and add substantial transitive dependencies (LangChain for Browser-Use, vision model clients for Skyvern) [2][3][4].

**Option C: Hybrid — thin orchestration layer with optional AI escalation.** This is the recommended approach for picobot. Build a lightweight RPA workflow engine on top of raw Playwright that handles the common case: deterministic workflows with known selectors on known sites. Add a standardized fallback interface that, when a selector fails, can optionally escalate to an AI provider (picobot's existing LLM connection) with a DOM snapshot and screenshot. This gives picobot: (1) zero additional dependencies for basic workflows, (2) the explore-replay-heal pattern using picobot's own LLM, (3) the option to later integrate Browser-Use or Skyvern SDK as alternative backends behind the same interface [5][6][7].

**Key architectural insight: the "compiled workflow" pattern.** Both Skyvern (Route Memorization) and Stagehand (cached AI decisions) converge on the same pattern: use AI to discover the workflow once, compile it to deterministic steps, replay cheaply, and re-invoke AI only when the compiled version breaks. Picobot can implement this natively: the agent uses its LLM to figure out a browser workflow, saves the successful step sequence as a YAML/JSON workflow definition, and the RPA skill replays it via Playwright. If replay fails, the skill re-invokes the agent to heal the workflow. This requires no external AI-RPA library — picobot IS the AI [8].

**License analysis.** Browser-Use (Apache 2.0) is safe to integrate. Skyvern (AGPL-3.0) would require picobot to be released under AGPL or avoid direct code integration (using Skyvern as a separate service via API would be fine). Stagehand (MIT) is permissive but TypeScript-primary. For picobot's purposes, Browser-Use is the safest integration option if a wrapper is needed, but the hybrid approach avoids the dependency entirely [3][4].

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://www.skyvern.com/blog/ai-rpa-guide-intelligent-browser-automation/ | Skyvern AI RPA Guide | 1 | Yes |
| 2 | https://github.com/Skyvern-AI/skyvern | Skyvern GitHub | 1 | Yes |
| 3 | https://github.com/browser-use/browser-use | Browser-Use GitHub | 1 | Yes |
| 4 | https://docs-new.skyvern.com/getting-started/quickstart | Skyvern SDK Quickstart | 1 | Yes |
| 5 | https://www.skyvern.com/blog/browser-use-vs-hyperbrowser-ai/ | Browser-Use vs Hyperbrowser | 1 | Moderate |
| 6 | https://www.skyvern.com/blog/playwright-mcp-reviews-and-alternatives-2025/ | Playwright MCP Alternatives | 1 | Yes |
| 7 | https://www.browserbase.com/blog/stagehand-v3 | Stagehand v3 | 1 | Yes |
| 8 | https://www.skyvern.com/blog/skyvern-we-raised-2-7m-to-fix-browser-automation-open-source/ | Skyvern Route Memorization | 1 | Yes |
| 9 | https://mikelev.in/futureproof/agentic-frameworks-vs-browser-automation/ | Agentic vs Browser Automation | 2 | Moderate |
| 10 | https://www.rtrvr.ai/blog/rtrvr-vs-browser-use-vs-skyvern-vs-firecrawl | Web Agent Comparison | 2 | Yes |

### Sources Cited

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://www.skyvern.com/blog/ai-rpa-guide-intelligent-browser-automation/ | AI RPA Guide | Build cost estimates |
| 2 | https://github.com/Skyvern-AI/skyvern | Skyvern GitHub | SDK architecture, AGPL license |
| 3 | https://github.com/browser-use/browser-use | Browser-Use GitHub | Apache 2.0, LangChain integration |
| 4 | https://docs-new.skyvern.com/getting-started/quickstart | Skyvern Quickstart | SDK requirements, hybrid mode |
| 5 | https://www.skyvern.com/blog/browser-use-vs-hyperbrowser-ai/ | Browser-Use Comparison | Per-site configuration requirement |
| 6 | https://www.skyvern.com/blog/playwright-mcp-reviews-and-alternatives-2025/ | Playwright MCP Review | Limitations of raw Playwright |
| 7 | https://www.browserbase.com/blog/stagehand-v3 | Stagehand v3 | Modular driver, AI caching |
| 8 | https://www.skyvern.com/blog/skyvern-we-raised-2-7m-to-fix-browser-automation-open-source/ | Route Memorization | Compiled workflow pattern |

## Evaluation

**Confidence**: High
**Satisfactorily Explored**: Yes
**Reasoning**: The three options (build, wrap, hybrid) are clearly differentiated with concrete trade-offs. The licensing analysis adds a practical constraint that narrows options. The "compiled workflow" pattern insight — that picobot's own LLM can serve as the AI component — makes the hybrid approach compelling without requiring external dependencies. The main gap is lack of published examples of embedding Browser-Use/Skyvern into another agent framework.
