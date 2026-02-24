# Line of Enquiry 6: What workflow definition formats exist for RPA and which is most practical for an AI agent?

## JSON Findings

```json
{
  "sub_question": "What workflow definition formats exist for RPA (BPMN, YAML DSLs, recorded macros, natural language) and which is most practical for an AI agent?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "BPMN is the standard graphical notation for business processes, represented as structured XML, powerful but requires specialized tooling and is designed for non-technical stakeholders",
      "source_url": "https://pypi.org/project/BPMN-RPA/",
      "source_tier": 1,
      "quote": "BPMN diagrams are saved with .BPMN file extension and have XML format"
    },
    {
      "claim": "YAML/JSON DSL workflow definitions are used by tools like Serverless Workflow and Workflow Core, requiring only a text editor and suited for technical users",
      "source_url": "https://blog.automatiko.io/2022/05/15/serverless-vs-bpmn.html",
      "source_tier": 2,
      "quote": "Serverless Workflow definition uses DSL that can be either JSON or YAML"
    },
    {
      "claim": "Skyvern uses declarative YAML/JSON workflow definitions with URL, navigational objectives, and workflow blocks as sequential units of task",
      "source_url": "https://www.skyvern.com/docs/workflows/manage-workflows",
      "source_tier": 1,
      "quote": "All Skyvern workflows begin with YAML format definitions"
    },
    {
      "claim": "Natural language workflow definitions enable non-technical users to create workflows by describing intent, with LLMs interpreting input and generating workflow steps automatically",
      "source_url": "https://www.microsoft.com/en-us/microsoft-copilot/blog/copilot-studio/introducing-agent-flows-transforming-automation-with-ai-first-workflows/",
      "source_tier": 1,
      "quote": "Makers can create workflows by describing their intent in natural language"
    },
    {
      "claim": "Amazon Nova Act uses natural language commands like 'fill shipping address' — the AI identifies form fields from screenshots, adapting to different layouts without predefined selectors",
      "source_url": "https://aws.amazon.com/blogs/aws/build-reliable-ai-agents-for-ui-workflow-automation-with-amazon-nova-act-now-generally-available/",
      "source_tier": 1,
      "quote": "Receive natural language instructions and automatically identify form fields from the screenshot"
    },
    {
      "claim": "RPA uses structured, deterministic configurations while AI agents interpret objectives in natural language — the most effective approach combines both strategically",
      "source_url": "https://www.techtarget.com/searchenterpriseai/tip/Compare-AI-agents-vs-RPA-Key-differences-and-overlap",
      "source_tier": 2,
      "quote": "Agentic AI and RPA serve complementary rather than competing purposes"
    },
    {
      "claim": "BPMN-RPA is a Python library that executes RPA workflows defined as BPMN diagrams from Diagrams.net, showing BPMN can drive code execution",
      "source_url": "https://github.com/joostvangils/BPMN_RPA",
      "source_tier": 1,
      "quote": "Robotic Process Automation in Windows and Linux by using Diagrams.net BPMN diagrams"
    },
    {
      "claim": "Recorded macros capture user interactions for replay; Skyvern's upcoming Action Recorder will democratize automation creation for non-technical users",
      "source_url": "https://www.skyvern.com/",
      "source_tier": 1,
      "quote": "Action Recorder expected to democratize automation creation"
    }
  ],
  "gaps": [
    "No comparison of workflow definition format performance/reliability in production",
    "Hybrid format (natural language + structured YAML) examples are scarce",
    "Migration paths between formats (e.g., NL to YAML compilation) not well-documented"
  ]
}
```

## Findings (prose)

Four distinct workflow definition approaches exist in the RPA space, each with different trade-offs for AI agent integration. The choice for picobot should be informed by how these formats interact with the agent's LLM reasoning and the user's workflow authoring experience [1][2][3].

**BPMN (Business Process Model and Notation)** is the established standard for business process workflows, using graphical notation represented as structured XML. BPMN excels at complex, multi-department processes with branching logic, parallel execution, and human-in-the-loop steps. The Python library BPMN-RPA demonstrates that BPMN can drive code execution directly, using Diagrams.net as the visual editor. However, BPMN is overkill for personal RPA: it requires specialized tooling, is designed for organizational stakeholders (analysts, managers), and its XML representation is verbose and difficult for an LLM to generate or modify. BPMN is the right choice for enterprise process orchestration that invokes RPA bots, but not for defining the bot workflows themselves [1][4].

**YAML/JSON DSL** is the most practical format for a technical AI agent framework. Skyvern uses declarative YAML/JSON workflow definitions with clear structure: URL target, navigational objectives described in natural language, and workflow blocks as sequential task units. The Serverless Workflow specification similarly uses JSON/YAML DSL that requires only a text editor. For picobot, YAML aligns perfectly with existing conventions: picobot already uses YAML frontmatter for knowledge base entries, the skills system parses YAML frontmatter, and the cron job definitions are JSON. A YAML workflow format would feel native to the framework. The key advantage for AI agents: YAML is structured enough to be deterministic (each step has a clear type, target, and parameters) but flexible enough that the LLM can generate, modify, and reason about it [2][5].

**Natural Language Definitions** are the emerging frontier. Microsoft Copilot Studio introduced "agent flows" where users describe workflows in natural language and the LLM generates executable steps. Amazon Nova Act accepts natural language commands and figures out how to execute them on the current web page. The advantage is maximum accessibility — no syntax to learn, no schema to follow. The disadvantage for recurring RPA is non-determinism: the same natural language instruction may be interpreted differently across runs, especially if the website has changed. For picobot, pure natural language is appropriate for ad-hoc tasks (which the agent already handles) but insufficient for cron-scheduled recurring workflows that need predictable behavior [3][6].

**Recorded Macros** capture user interactions for replay. Skyvern's upcoming Action Recorder and the classic approach of browser extensions that record clicks and keystrokes represent this pattern. Recorded macros are easy to create but brittle — they capture exact coordinates, selectors, and timing that break when the site changes. The AI-enhanced version (Skyvern Route Memorization, Stagehand caching) improves on this by recording intent-annotated steps that can be re-discovered if the replay fails [7].

**Recommended Hybrid Format for Picobot.** The optimal approach combines structured YAML for workflow definition with natural language annotations for AI-assisted recovery. A workflow step would specify both a deterministic selector (for fast replay) and a natural language description (for AI recovery when the selector breaks):

```yaml
steps:
  - action: fill
    selector: "#email-input"
    value: "{{credentials.email}}"
    description: "Fill the email address field on the login form"
  - action: click
    selector: "button[type='submit']"
    description: "Click the login/submit button"
  - action: wait
    condition: "url_contains('/dashboard')"
    description: "Wait for redirect to dashboard after login"
    timeout: 10s
```

This format is: (1) deterministic for normal replay (selector-based), (2) self-healing via AI (the description enables LLM recovery when selectors break), (3) human-readable (YAML with natural language descriptions), (4) LLM-generatable (the agent can produce this format from a natural language task description), and (5) compatible with picobot's existing YAML conventions [2][5][6].

The workflow definition should also support: credential references (resolved from keyring at runtime, never stored in the YAML), variable interpolation (for dynamic values like dates), conditional steps, screenshot capture points, and validation assertions (check that the expected outcome occurred).

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://pypi.org/project/BPMN-RPA/ | BPMN-RPA PyPI | 1 | Yes |
| 2 | https://blog.automatiko.io/2022/05/15/serverless-vs-bpmn.html | Serverless vs BPMN | 2 | Yes |
| 3 | https://www.microsoft.com/en-us/microsoft-copilot/blog/copilot-studio/introducing-agent-flows-transforming-automation-with-ai-first-workflows/ | Microsoft Agent Flows | 1 | Yes |
| 4 | https://github.com/joostvangils/BPMN_RPA | BPMN-RPA GitHub | 1 | Yes |
| 5 | https://www.skyvern.com/docs/workflows/manage-workflows | Skyvern Workflow Docs | 1 | Yes |
| 6 | https://aws.amazon.com/blogs/aws/build-reliable-ai-agents-for-ui-workflow-automation-with-amazon-nova-act-now-generally-available/ | Nova Act Blog | 1 | Yes |
| 7 | https://www.skyvern.com/ | Skyvern Official | 1 | Yes |
| 8 | https://www.techtarget.com/searchenterpriseai/tip/Compare-AI-agents-vs-RPA-Key-differences-and-overlap | AI Agents vs RPA | 2 | Yes |
| 9 | https://camunda.com/blog/2023/03/rpa-bpmn-process-orchestration/ | RPA + BPMN | 2 | Moderate |
| 10 | https://workflow-core.readthedocs.io/en/latest/json-yaml/ | Workflow Core YAML | 2 | Yes |

### Sources Cited

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://pypi.org/project/BPMN-RPA/ | BPMN-RPA | BPMN as XML format for RPA |
| 2 | https://blog.automatiko.io/2022/05/15/serverless-vs-bpmn.html | Serverless vs BPMN | YAML DSL comparison |
| 3 | https://www.microsoft.com/en-us/microsoft-copilot/blog/copilot-studio/introducing-agent-flows-transforming-automation-with-ai-first-workflows/ | Agent Flows | Natural language workflow creation |
| 4 | https://github.com/joostvangils/BPMN_RPA | BPMN-RPA GitHub | Python BPMN execution |
| 5 | https://www.skyvern.com/docs/workflows/manage-workflows | Skyvern Workflows | YAML workflow format |
| 6 | https://aws.amazon.com/blogs/aws/build-reliable-ai-agents-for-ui-workflow-automation-with-amazon-nova-act-now-generally-available/ | Nova Act | NL command execution |
| 7 | https://www.skyvern.com/ | Skyvern | Action Recorder |

## Evaluation

**Confidence**: High
**Satisfactorily Explored**: Yes
**Reasoning**: The four workflow definition formats (BPMN, YAML DSL, natural language, recorded macros) are well-characterized from both the traditional RPA and the emerging AI agent perspectives. The recommended hybrid YAML format with natural language annotations is a synthesis that fits picobot's architecture. The main gap is production validation of the hybrid approach — no published tool implements exactly this pattern yet.
