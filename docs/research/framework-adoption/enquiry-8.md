# Enquiry 8: Counter-Perspective — Risks of Framework Adoption and the Case for Keeping Picobot Lean

## Findings

```json
{
  "question": "What are the risks and downsides of adopting an external agent framework like PydanticAI, and what is the case for keeping picobot's lean custom implementation?",
  "answer": "The case against adopting PydanticAI is strong for a research-oriented project like picobot. Framework adoption introduces lock-in to an external team's architectural opinions, a transitive dependency tree (8 mandatory packages including opentelemetry-api, pydantic-graph, griffelib, genai-prices), pre-1.0-era API churn (6 rounds of breaking changes before v1.0), and abstraction layers that obscure the very agent loop picobot exists to study. The 900 LOC of targeted additions (MCP + OTel + plugins) delivers the specific capabilities needed without surrendering loop control, and preserves the debuggability advantage of a 503-line loop.py with no framework indirection.",
  "confidence": 0.90,
  "relevance": "critical",
  "sources_quality": "strong — combines Anthropic's official guidance, practitioner blog posts, HN practitioner discussions, PydanticAI's own changelog and dependency data, and migration case studies",
  "key_risks_identified": [
    "Framework lock-in to PydanticAI's architectural opinions about agent structure",
    "Dependency on external team's roadmap and breaking-change cadence",
    "Transitive dependency bloat (8 mandatory packages even with slim install)",
    "Abstraction leaks when picobot's custom features don't map to framework concepts",
    "Loss of the research advantage — picobot exists to study agent loops",
    "Debugging through framework stack traces vs through 503 lines of owned code",
    "Logfire economic incentive creating potential soft lock-in to Pydantic ecosystem"
  ]
}
```

## 1. Framework Lock-In and Architectural Surrender

### The Core Problem

Adopting PydanticAI means accepting its opinions about how an agent should be structured. PydanticAI's `Agent` class defines the lifecycle: how tools are registered, how system prompts are assembled, how streaming works, how results are validated. Picobot's current architecture — where `loop.py` (503 lines), `context.py` (244 lines), `subagent.py` (319 lines), and `budget.py` (106 lines) form a clear, linear call chain — would be replaced by framework abstractions.

Harrison Chase (LangChain's CEO) acknowledged the fundamental tension directly: frameworks are designed to enforce structure based on well-established patterns, but LLM-powered applications don't yet have well-established patterns. The agent space is still discovering what the right abstractions are.

### What Lock-In Looks Like in Practice

Developers who adopted LangChain consistently report the same pattern: initial velocity followed by friction. One engineer described needing to go through "5 layers of abstraction just to change a minute detail." Another reported that accessing token usage metadata — described as "such an obvious use case" — was difficult or impossible within the framework's constraints.

The same risks apply to PydanticAI. Picobot's custom features — progressive knowledge base injection, sub-agent depth tracking, budget management, skills frontmatter parsing — are not standard agent framework concepts. Each one would need to be wedged into PydanticAI's dependency injection system or worked around via escape hatches, trading clean owned code for adapter patterns.

## 2. Dependency Chain Analysis

### PydanticAI-Slim Mandatory Dependencies

Even the minimal `pydantic-ai-slim` package (without any model provider extras) pulls in 8 mandatory packages:

1. **griffelib** (>2.0) — graph execution library
2. **httpx** (>0.27) — HTTP client (picobot already uses this via anthropic SDK)
3. **pydantic** (>2.12) — data validation (picobot already uses this)
4. **pydantic-graph** (matching version) — graph execution for PydanticAI workflows
5. **opentelemetry-api** (>1.28.0) — OTel tracing (picobot would add this anyway, ~300 LOC)
6. **typing-inspection** (>0.4.0) — runtime type introspection
7. **genai-prices** (>0.0.48) — model pricing data
8. **exceptiongroup** (>1.2.2; Python <3.11 only)

Several of these (griffelib, pydantic-graph, genai-prices, typing-inspection) are Pydantic ecosystem packages that create deeper coupling to the Pydantic team's roadmap. The full `pydantic-ai` package balloons to approximately 300MB with all model providers.

### Contrast: Picobot's Current Dependencies

Picobot's agent core depends on `anthropic` (which brings `httpx`), `pydantic`, and standard library modules. The proposed 900 LOC of targeted additions would add `opentelemetry-api` (which PydanticAI mandates anyway) and `mcp` — both focused, well-scoped dependencies with clear purposes.

## 3. API Stability and Breaking Changes

### PydanticAI's Track Record

PydanticAI reached v1.0.0 in September 2025 after going through 6 rounds of breaking changes across its pre-1.0 releases (v0.1.0 through v0.8.0). Notable breaking changes include:

- Renamed `result` to `output` across the API surface
- Changed `ToolDefinition` parameter ordering
- Modified streaming event types and handler signatures
- Dropped Python 3.9 support at v1.0
- Restructured evaluation APIs multiple times

The current PyPI version is 1.62.0 (February 2026), indicating rapid release cadence. Rapid iteration is good for a framework under active development but creates maintenance burden for dependents — every upgrade requires checking for breaking changes and adapting integration code.

### The Pydantic V1-to-V2 Precedent

The Pydantic V1 to V2 migration was notoriously disruptive across the Python ecosystem. While PydanticAI is a separate project, it shares the same team and development philosophy. Adopting PydanticAI means betting that the Pydantic team's future architectural decisions will align with picobot's needs.

## 4. The Research Fork Argument

### Picobot's Purpose

Picobot is explicitly described as a "research fork focused on agent loop reliability and knowledge architecture." It was deliberately stripped from approximately 8,500 to approximately 2,800 lines. The entire purpose of the project is to study, modify, and experiment with agent loop behavior.

Adopting a framework that encapsulates the agent loop behind abstractions directly contradicts this purpose. You cannot study what you cannot see and modify directly. As one practitioner put it: "you won't really understand every step in the process, so if any issue arises or you need to improve the process you will start back at square 1."

### Anthropic's Own Guidance

Anthropic's "Building Effective Agents" guide (authored by Erik Schluntz and Barry Zhang) states explicitly that the most successful implementations "weren't using complex frameworks or specialized libraries" and were instead "building with simple, composable patterns." They recommend starting by using LLM APIs directly, noting that "many patterns can be implemented in a few lines of code."

This guidance comes from the company whose API picobot uses. Their recommendation to avoid frameworks for agent development directly supports the keep-it-lean position.

## 5. Debuggability and Stack Trace Ownership

### Direct Code vs. Framework Indirection

Picobot's current loop.py is 503 lines. When something goes wrong, the stack trace passes through code the developer wrote and understands. Every variable, every branch, every error handler is visible and modifiable.

With a framework, stack traces pass through the framework's internals. One LangChain user described the documentation as explaining "absolutely zero about the methods they use, so the only way to 'learn' is by reading their spaghetti code." PydanticAI is better documented than LangChain, but the fundamental problem remains: debugging requires understanding two codebases instead of one.

### The Abstraction Tax on Probabilistic Systems

Vladimir de Turckheim (Konvu) articulates a subtle but important point: frameworks introduce a secondary domain-specific language that redescribes programming concepts already native to standard languages — functions, branching, retries, data structures. When abstractions leak (and they do), engineers must reason across two vocabularies simultaneously. This is particularly costly when the underlying system (an LLM) already introduces probabilistic uncertainty. Adding framework uncertainty on top of model uncertainty compounds debugging difficulty.

## 6. Performance Considerations

### Framework Overhead

Every framework adds indirection. For LangChain, reports indicate abstraction layers can add over a second of latency per API call. PydanticAI is lighter than LangChain, but still interposes its Agent execution machinery, dependency injection resolution, tool schema generation, and result validation between picobot's code and the Anthropic API.

For picobot's use case (research on agent loop behavior), this overhead is not just a performance concern — it's a measurement concern. If you're studying agent loop reliability, you need to know that observed behavior comes from your loop, not from framework overhead.

### Scale Context

One fintech team reported cutting latency by 40% and saving approximately $200k annually in GPU costs by moving from LangChain to a custom orchestrator at scale (2 million queries daily). Picobot doesn't operate at that scale, but the principle holds: frameworks add overhead that direct implementations avoid.

## 7. The 900 LOC Alternative

### What Picobot Actually Needs

The research in earlier enquiries identified three specific gaps that framework adoption might address:

| Capability | Estimated LOC | What It Provides |
|---|---|---|
| MCP client | 400-600 | Tool protocol interoperability |
| OpenTelemetry | 200-300 | Structured observability |
| Plugin system | 50-100 | Extensibility without core changes |
| **Total** | **650-1,000** | **Targeted additions** |

### Why Targeted Additions Win

These additions are:

- **Focused**: each solves one specific problem
- **Independent**: they don't couple to each other or to an external framework's lifecycle
- **Debuggable**: the code lives in picobot's repository and follows picobot's conventions
- **Reversible**: any one can be removed or replaced without affecting the others
- **Standard-based**: MCP and OTel are open protocols, not framework-specific abstractions

Contrast this with PydanticAI adoption, which would:

- Replace the agent loop (the thing picobot exists to study)
- Introduce 8+ transitive dependencies
- Couple picobot to PydanticAI's release and breaking-change cadence
- Require mapping picobot's custom features (KB, sub-agents, budget, skills) into framework idioms
- Make every future picobot change a question of "does the framework support this?"

## 8. When Framework Adoption IS Justified

To be fair, there are scenarios where framework adoption makes sense:

- **Product teams** building agents as a means to an end (not studying agent behavior)
- **Teams without agent expertise** who benefit from opinionated guardrails
- **Multi-model deployments** where framework provider abstraction saves real effort
- **Rapid prototyping** where time-to-demo matters more than long-term control
- **Large teams** where framework conventions reduce coordination costs

None of these apply to picobot. It is a research project, maintained by a small team (or individual), focused on a single model provider (Anthropic), studying agent loop behavior, and already possessing deep agent expertise evidenced by the deliberate reduction from 8,500 to 2,800 lines.

## 9. Industry Consensus

The practitioner consensus across HN discussions, blog posts, and Anthropic's own guidance converges on a clear principle: **for agent loops, start simple and earn complexity with data, not vibes.**

Key voices:

- **Anthropic** (Building Effective Agents): Use simple, composable patterns. Start with LLM APIs directly.
- **Vladimir de Turckheim** (Konvu): "Build the loop, add the tools, measure, then earn the complexity." Frameworks for agents are like running a todo list on Kubernetes.
- **HN consensus**: "95% of the magic is in the LLM itself and how it's been fine-tuned to do tool calls." The loop is simple; the tools and prompts are where the work is.
- **LangChain migration survivors**: "Most LLM applications require nothing more than string handling, API calls, loops, and maybe a vector DB. You don't need several layers of abstraction and a bucketload of dependencies."

## Evaluation

| Criterion | Framework Adoption | Keep Lean + 900 LOC |
|---|---|---|
| Loop control | Surrendered to framework | Full ownership |
| Debuggability | Framework + app stack traces | App stack traces only |
| Dependency count | +8 mandatory packages | +2 focused packages |
| API stability risk | Tied to PydanticAI release cadence | Self-controlled |
| Research suitability | Obscures the subject of study | Preserves direct access |
| MCP support | Yes (built-in) | Yes (custom client, 400-600 LOC) |
| OTel support | Yes (mandatory dependency) | Yes (custom integration, 200-300 LOC) |
| Plugin extensibility | Via dependency injection | Via custom plugin system, 50-100 LOC |
| Time to implement | Days (but mapping custom features takes weeks) | 1-2 weeks for all three additions |
| Reversibility | Major refactor to remove | Each addition independently removable |

**Bottom line**: For a 7,684-line research project with a 503-line agent loop that exists specifically to study agent loop behavior, adopting a framework that encapsulates the agent loop is architecturally incoherent. The targeted 900 LOC of additions delivers the needed capabilities (MCP, OTel, plugins) without the costs (lock-in, dependency bloat, abstraction opacity, research compromise).

## Sources

- [Anthropic: Building Effective Agents](https://www.anthropic.com/research/building-effective-agents) — official guidance recommending simple patterns over frameworks
- [Konvu: You don't need an AI agent framework](https://konvu.com/blog/konvupero-agent-framework) — detailed technical argument against framework adoption
- [HN: Why we no longer use LangChain for building our AI agents](https://news.ycombinator.com/item?id=40739982) — practitioner migration stories
- [HN: Sick of AI Agent Frameworks](https://news.ycombinator.com/item?id=42691946) — community discussion on framework overhead
- [HN: The unreasonable effectiveness of an LLM agent loop with tool use](https://news.ycombinator.com/item?id=43998472) — discussion on simple loops
- [Why AI Frameworks Fail in Production](https://medium.com/@tam.tamanna18/why-ai-frameworks-langchain-crewai-pydanticai-and-others-fail-in-production-c6292b98ee59) — production failure modes
- [LangChain vs Custom Workflows — AI Agents Guide 2025](https://www.ampcome.com/post/langchain-vs-custom-workflows-ai-agents-2025) — framework overhead and migration cost data
- [PydanticAI Changelog / Upgrade Guide](https://ai.pydantic.dev/changelog/) — breaking change history
- [PydanticAI Installation](https://ai.pydantic.dev/install/) — dependency structure
- [pydantic-ai-slim on PyPI](https://pypi.org/project/pydantic-ai-slim/) — package metadata
- [LangChain vs PydanticAI comparison](https://medium.com/@finndersen/langchain-vs-pydanticai-for-building-an-ai-agent-e0a059435e9d) — framework comparison
- [The Langchain Dilemma: Production Readiness](https://plainenglish.io/blog/the-langchain-dilemma-an-ai-engineer-s-perspective-on-production-readiness) — production challenges
