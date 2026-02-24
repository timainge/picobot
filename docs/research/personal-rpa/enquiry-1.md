# Line of Enquiry 1: What existing AI-powered RPA/browser automation tools exist and how mature are they?

## JSON Findings

```json
{
  "sub_question": "What existing AI-powered RPA/browser automation tools exist (Skyvern, LaVague, Browser-Use, AgentQL, Multion) and how mature are they?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "Skyvern uses vision LLMs and computer vision to interact with websites, with a Playwright-compatible SDK supporting both local and cloud modes",
      "source_url": "https://github.com/Skyvern-AI/skyvern",
      "source_tier": 1,
      "quote": "Automate browser-based workflows with LLMs and Computer Vision"
    },
    {
      "claim": "Skyvern achieved 85.85% on WebVoyager benchmark and is the best-performing agent on WRITE (form-filling) tasks",
      "source_url": "https://aimultiple.com/open-source-web-agents",
      "source_tier": 2,
      "quote": "Skyvern 2.0 captures screenshots and sends them to vision models"
    },
    {
      "claim": "Browser-Use is an open-source Python library with 78,312 GitHub stars, using DOM restructuring with LangChain integration, achieving 89.1% on WebVoyager",
      "source_url": "https://github.com/browser-use/browser-use",
      "source_tier": 1,
      "quote": "Make websites accessible for AI agents"
    },
    {
      "claim": "Stagehand is built on Playwright with natural language commands, caches AI decisions for speed, and has 50,000+ GitHub stars; v3 removes Playwright dependency",
      "source_url": "https://github.com/browserbase/stagehand",
      "source_tier": 1,
      "quote": "The AI Browser Automation Framework"
    },
    {
      "claim": "Amazon Nova Act is an AWS service for building reliable browser automation agents with a Python SDK on top of Playwright",
      "source_url": "https://github.com/aws/nova-act",
      "source_tier": 1,
      "quote": "Building and deploying highly reliable AI agents that automate UI-based workflows at scale"
    },
    {
      "claim": "LaVague is an open-source framework using a World Model + Action Engine architecture that generates Selenium or Playwright code",
      "source_url": "https://github.com/lavague-ai/LaVague",
      "source_tier": 1,
      "quote": "Large Action Model framework to develop AI Web Agents"
    },
    {
      "claim": "AgentQL uses semantic search for web automation, positioning as easy-to-use with well-written responses",
      "source_url": "https://www.agentql.com",
      "source_tier": 1,
      "quote": "Make the Web AI-Ready"
    },
    {
      "claim": "MultiOn offers autonomous agents for web tasks via an Agent API, handling tasks without continuous user guidance",
      "source_url": "https://bestaiagents.ai/agent/multion",
      "source_tier": 2,
      "quote": "AI platform that offers autonomous agents capable of executing tasks on the web"
    },
    {
      "claim": "Skyvern raised $2.7M and implements 'Route Memorization' that compiles successful AI paths into fast Playwright scripts with self-healing",
      "source_url": "https://www.skyvern.com/blog/skyvern-we-raised-2-7m-to-fix-browser-automation-open-source/",
      "source_tier": 1,
      "quote": "compile that successful path into a fast, cheap Playwright script"
    },
    {
      "claim": "The AI browser market is projected to grow from $4.5B (2024) to $76.8B by 2034 at 32.8% CAGR",
      "source_url": "https://www.firecrawl.dev/blog/best-browser-agents",
      "source_tier": 2,
      "quote": "AI browser market is projected to grow from $4.5 billion in 2024 to $76.8 billion by 2034"
    }
  ],
  "gaps": [
    "Limited real-world production deployment data for most tools",
    "Benchmark scores are on cooperative sites — real-world anti-bot performance unknown",
    "Cost-per-task data only available for a few tools (rtrvr.ai at $0.12/task)"
  ]
}
```

## Findings (prose)

The AI-powered browser automation landscape in 2025-2026 has matured significantly, with several distinct approaches competing for adoption. The field can be roughly divided into vision-based agents (Skyvern), DOM-restructuring agents (Browser-Use, Agent-E), accessibility-tree agents (Playwright MCP), and hybrid natural-language agents (Stagehand, Amazon Nova Act) [1][2].

**Skyvern** stands out as the most RPA-focused tool. It uses vision LLMs to understand web pages visually rather than through selectors, which makes it resilient to UI changes. Its "Route Memorization" feature is particularly relevant to picobot: the AI figures out a workflow path once, then compiles it into a deterministic Playwright script. If the site changes and the script breaks, the AI wakes up, heals the path, and re-compiles. This is essentially the "explore once, replay cheaply, self-heal when needed" pattern. Skyvern achieved 85.85% on WebVoyager and is specifically best on form-filling (WRITE) tasks, which is the primary RPA use case. It offers both a Python SDK and a cloud service, raised $2.7M in funding, and has ~20,400 GitHub stars [1][3].

**Browser-Use** has the largest community adoption at 78,312 GitHub stars and achieved the highest WebVoyager score (89.1%). It is a Python library that makes websites accessible to AI agents by restructuring the DOM for LLM consumption, using both HTML analysis and visual screenshots. It integrates with LangChain and supports multiple LLM providers (OpenAI, Anthropic, Google, Ollama). Browser-Use follows an iterative loop: task -> LLM analysis -> Playwright execution -> observation -> repeat. However, it is more of a general browsing agent than a dedicated RPA tool [2][4].

**Stagehand** (by Browserbase) has grown explosively to 50,000+ GitHub stars and provides three key methods: `act()` for individual actions, `agent()` for multi-step tasks, and `extract()` for structured data. It caches AI decisions so repeat runs are fast, and auto-heals when cached selectors break. Stagehand v3 removed the Playwright dependency in favor of a modular CDP driver system, making it 44% faster. It is primarily TypeScript-focused though usable from Python [5][6].

**Amazon Nova Act** represents a major enterprise entry into this space. It is a purpose-built AWS service that combines an AI model trained to understand web pages with a Playwright-based execution engine. Developers write natural language commands, and Nova Act figures out how to execute them. It supports breaking complex workflows into reliable atomic commands with the ability to fall back to direct Playwright manipulation for reliability (e.g., password entry). AWS integrations provide IAM credentials, S3 storage, and cloud-based browser execution at scale [7].

**LaVague** takes a framework approach with a World Model (processes objectives into instructions) and Action Engine (compiles instructions into executable Selenium/Playwright code). **AgentQL** focuses on semantic search for element identification. **MultiOn** provides an autonomous agent API for end-to-end task completion. These are less mature than Skyvern/Browser-Use but represent active development in the space [8][9][10].

The broader market context is significant: the AI browser automation market is projected to grow from $4.5B to $76.8B by 2034, and 79% of companies report already adopting some form of AI agent technology. Benchmark testing on WebVoyager and Web Bench (5,750 tasks across 452 websites) provides standardized comparison, though these test on cooperative sites without aggressive bot protection, meaning real-world success rates will be lower [2][11].

A key architectural distinction among these tools is the cost model: vision-based agents (Skyvern) require expensive LLM calls per action but handle dynamic sites better; DOM-based agents (Browser-Use) are cheaper but struggle with JavaScript-heavy sites; and the "compile and replay" pattern (Skyvern Route Memorization, Stagehand caching) amortizes the AI cost across runs.

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://github.com/Skyvern-AI/skyvern | Skyvern GitHub | 1 | Yes |
| 2 | https://github.com/browser-use/browser-use | Browser-Use GitHub | 1 | Yes |
| 3 | https://www.skyvern.com/blog/skyvern-we-raised-2-7m-to-fix-browser-automation-open-source/ | Skyvern Fundraise Blog | 1 | Yes |
| 4 | https://browser-use.com/ | Browser-Use Official Site | 1 | Yes |
| 5 | https://github.com/browserbase/stagehand | Stagehand GitHub | 1 | Yes |
| 6 | https://www.browserbase.com/blog/stagehand-v3 | Stagehand v3 Announcement | 1 | Yes |
| 7 | https://github.com/aws/nova-act | Amazon Nova Act GitHub | 1 | Yes |
| 8 | https://github.com/lavague-ai/LaVague | LaVague GitHub | 1 | Yes |
| 9 | https://www.agentql.com | AgentQL Official Site | 1 | Yes |
| 10 | https://bestaiagents.ai/agent/multion | MultiOn Listing | 2 | Moderate |
| 11 | https://aimultiple.com/open-source-web-agents | Open Source Web Agents 2026 | 2 | Yes |
| 12 | https://www.firecrawl.dev/blog/best-browser-agents | Best AI Browser Agents 2026 | 2 | Yes |
| 13 | https://openalternative.co/compare/browser-use/vs/skyvern | Browser-Use vs Skyvern Comparison | 2 | Moderate |
| 14 | https://www.rtrvr.ai/blog/rtrvr-vs-browser-use-vs-skyvern-vs-firecrawl | Web Agent Comparison | 2 | Yes |
| 15 | https://www.skyvern.com/blog/ai-rpa-guide-intelligent-browser-automation/ | Skyvern AI RPA Guide | 1 | Yes |

### Sources Cited

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://github.com/Skyvern-AI/skyvern | Skyvern GitHub | Architecture, vision-based approach, Route Memorization |
| 2 | https://github.com/browser-use/browser-use | Browser-Use GitHub | DOM restructuring approach, LangChain integration |
| 3 | https://www.skyvern.com/blog/skyvern-we-raised-2-7m-to-fix-browser-automation-open-source/ | Skyvern Fundraise | Route Memorization compile pattern |
| 4 | https://browser-use.com/ | Browser-Use Site | Iterative loop architecture |
| 5 | https://github.com/browserbase/stagehand | Stagehand GitHub | act/agent/extract API, caching |
| 6 | https://www.browserbase.com/blog/stagehand-v3 | Stagehand v3 | CDP driver, Playwright removal |
| 7 | https://github.com/aws/nova-act | Nova Act GitHub | Enterprise browser automation service |
| 8 | https://github.com/lavague-ai/LaVague | LaVague GitHub | World Model + Action Engine architecture |
| 9 | https://www.agentql.com | AgentQL | Semantic search approach |
| 10 | https://bestaiagents.ai/agent/multion | MultiOn | Autonomous agent API |
| 11 | https://aimultiple.com/open-source-web-agents | Open Source Web Agents | Benchmark comparisons, market data |

## Evaluation

**Confidence**: High
**Satisfactorily Explored**: Yes
**Reasoning**: The landscape of AI-powered browser automation tools is well-documented with active GitHub repositories, published benchmarks (WebVoyager, Web Bench), and recent blog posts from the tool creators. The key architectural approaches (vision, DOM, hybrid) are clearly differentiated, and maturity can be assessed through GitHub stars, benchmark scores, and funding status. The main gap is real-world production deployment data and cost-per-task comparisons across all tools.
