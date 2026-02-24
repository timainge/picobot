# Evaluation Framework for AI Agent Capabilities

**Date**: 2026-02-22
**Research mode**: deep (8 lines of enquiry)

---

## 1. Existing AI Agent Benchmarks and Eval Suites

The AI agent evaluation landscape has matured significantly through 2024-2025, with benchmarks now covering web interaction, desktop automation, tool use, coding, and general reasoning. The key benchmarks relevant to picobot are summarized below.

### General-Purpose Agent Benchmarks

**GAIA** (General AI Assistants) is the closest match to picobot's use case. It consists of 466 human-annotated questions requiring multi-step reasoning, tool use, and multimodal understanding. Tasks have unambiguous factual answers (strings, numbers, or lists), enabling quasi-exact-match scoring. Three difficulty levels:

- Level 1: Fewer than 5 steps, minimal tool usage
- Level 2: 5-10 steps, multiple tools required
- Level 3: Long-term planning, sophisticated integration of diverse tools

Human success rate is 92%; GPT-4 with plugins achieves only 15%. This enormous gap makes GAIA a useful template for finding capability drop-off points.

**AgentBench** evaluates LLMs across eight environments: operating system, database, knowledge graph, digital card game, lateral thinking puzzles, house-holding, web shopping, and web browsing. Tasks range from 5 to 50 turns. It revealed significant gaps between commercial and open-source models.

### Web and Browser Benchmarks

**WebArena** provides 812 tasks across e-commerce, social forums, code repositories, and CMS platforms. Evaluation uses functional correctness (did the agent achieve the goal?). GPT-4 agents started at ~14% success; top agents reached ~61.7% by 2025 against a human baseline of ~78%.

**BrowserGym** is a universal simulation environment that unifies MiniWoB++, WebArena, and WorkArena into a single framework with standardized agent interfaces. WorkArena includes 682 enterprise workflow scenarios.

**MiniWoB++** contains over 100 bite-sized web tasks on synthetic pages. Useful as a baseline for elementary UI interactions.

### Tool Use Benchmarks

**BFCL** (Berkeley Function-Calling Leaderboard) tests function call accuracy across ~2,000 API call scenarios in Python, Java, JavaScript, and REST APIs. Version 4 includes multi-step agentic sequences. Explicitly tracks cost (API usage) and latency alongside accuracy.

**ToolBench/ToolLLM** covers 16,464 RESTful APIs across 49 categories, testing API retrieval, multi-step reasoning, and correct invocation. Evaluates within budget limits.

**MetaTool** focuses on tool selection awareness with 21,000+ labeled prompts covering single-tool and multi-tool selection scenarios.

### Desktop and OS Benchmarks

**OSWorld** presents 369 practical OS tasks in Ubuntu and Windows environments. Humans achieve ~72%; best AI agents reach ~38-40%. Tasks range from email composition to multi-application workflows.

**CUB** (Computer Use Benchmark) contains 106 end-to-end workflows across 7 industries. As of late 2025, the highest overall score is 10.4%, highlighting how difficult complex computer use remains.

### Software Engineering

**SWE-bench** evaluates agents on 2,294 real GitHub issues with execution-based testing. Solutions pass only if failing tests are fixed without breaking existing tests. Scores started at ~30% and frontier models now approach ~80%, demonstrating benchmark saturation.

### Key Patterns Across Benchmarks

- Simple-to-complex trajectory: MiniWoB++ (isolated UI) -> WebArena (multi-page) -> OSWorld (multi-app) -> CUB (full workflows)
- Single-function calls -> multi-turn chains -> cross-platform orchestration
- Static instructions -> adaptive scenarios with user feedback
- Performance consistently degrades with task horizon length and number of required tools

---

## 2. How Agent Eval Frameworks Work Technically

### Task Definition Structure

A well-defined eval task requires:

1. **Clear intent**: An unambiguous natural language instruction (two domain experts should independently reach the same pass/fail verdict)
2. **Success criteria**: What constitutes completion -- exact match, functional correctness, or rubric-based assessment
3. **Reference solution**: Proof the task is solvable, documenting one valid path
4. **Environment specification**: Initial state, available tools, constraints
5. **Metadata**: Difficulty level, expected tool calls, estimated token budget, timeout

WebArena Verified uses a structured JSON schema with fields for task_type, status (SUCCESS or typed error codes), retrieved_data, and error_details, enabling deterministic scoring without LLM-as-judge for many tasks.

GAIA tasks use a simpler format: a question string, optional file attachments, a difficulty level, and a single correct answer string/number for exact-match evaluation.

### Environment Setup

Reproducible evaluation requires environment isolation:

- Each trial runs in a clean environment (no shared state between runs)
- Sandboxed execution (Docker containers, VM snapshots) for tasks involving filesystem or shell operations
- Deterministic initial state (seed data, file fixtures, mock APIs)
- Inspect AI provides sandboxing via Docker, Kubernetes, Modal, and Proxmox adapters

### Grader Types

Three grading approaches serve different task types:

**Code-based graders**: String matching, binary tests, static analysis, outcome verification. Fast, cheap, objective, but brittle against valid variations. Best for tasks with deterministic outcomes (file exists, correct number returned, API called correctly).

**Model-based graders (LLM-as-judge)**: Rubric-based scoring using natural language assertions. Handle nuance and open-ended tasks. Non-deterministic, require calibration against human judgment. Cost approximately $0.06 and 15 seconds per evaluation.

**Human graders**: Subject matter expert review or crowdsourced judgment. Gold standard quality, highest cost and latency. Used for calibrating model-based graders.

### Scoring Metrics

**pass@k**: Probability of at least one correct solution across k attempts. Useful when one working solution suffices. As attempts increase, success likelihood rises.

**pass^k**: Probability that all k trials succeed. Demands consistency. As trials increase, probability falls. Essential for reliability assessment in production-facing agents.

For both metrics, recent research suggests Bayesian posterior-based frameworks provide more stable, interpretable comparisons than frequentist approaches, especially on small benchmarks.

### Evaluation Framework Tools

**Inspect AI** (UK AISI): Open-source Python framework with opinionated primitives (Dataset -> Task -> Solver -> Scorer), 100+ pre-built evaluations, sandboxed execution, VS Code integration. MIT licensed, Python 3.10+.

**Braintrust**: CI/CD integration via GitHub Action, experiment tracking with git metadata, automated threshold-based build failure, side-by-side comparisons. Free tier available.

**Promptfoo**: Open-source, native GitHub Actions support, manual configuration but infrastructure flexibility.

---

## 3. Metrics Beyond Task Success

A comprehensive eval framework should track metrics across three layers.

### System Efficiency Layer

| Metric | What it measures | Why it matters |
|--------|-----------------|----------------|
| Total tokens (input + output) | Resource consumption per task | Cost proxy, efficiency signal |
| Total tool calls | Number of tool invocations | Indicates planning efficiency |
| Unique tools used | Breadth of tool engagement | Shows tool selection quality |
| Failed tool calls | Error rate in tool usage | Error handling capability |
| Elapsed wall-clock time | End-to-end latency | User experience, timeout risk |
| Time-to-first-action | How quickly agent starts working | Responsiveness signal |
| Parallelisation ratio | Concurrent vs sequential tool calls | Throughput optimization |
| Cost per task | Dollar cost (tokens * price) | ROI and scalability |

### Session-Level Outcome Layer

| Metric | What it measures | Why it matters |
|--------|-----------------|----------------|
| Task success (binary) | Did agent achieve the goal? | Primary success metric |
| Partial credit score | 0-1 score for multi-component tasks | Granular capability assessment |
| Trajectory quality | Was the solution path reasonable? | Distinguishes luck from skill |
| Error recovery rate | Agent's ability to recover from mistakes | Robustness signal |
| Self-aware failure rate | Did agent recognize when stuck? | Metacognition capability |
| Turns to completion | Conversation turns needed | Efficiency of reasoning |

### Node-Level Precision Layer

| Metric | What it measures | Why it matters |
|--------|-----------------|----------------|
| Tool selection accuracy | Chose the right tool? | Planning quality |
| Parameter accuracy | Correct parameters passed? | Execution quality |
| Step utility | Did each step advance the goal? | No wasted actions |
| Plan evaluation | Was the plan coherent? | Reasoning quality |

### Aggregation

Metrics should be tracked per-task, per-difficulty-level, and per-tool-category to identify specific capability gaps. Cost and token metrics enable efficiency comparisons across model versions or prompt strategies. Parallelisation ratio is computed as: (number of tool calls that could run concurrently) / (total tool calls).

---

## 4. Difficulty Ramp Design

The goal is to find the drop-off point between tasks picobot handles reliably and tasks where it fails. This requires a steep difficulty ramp across multiple capability axes.

### Difficulty Levels

**Level 1 -- Single-step retrieval** (1 tool call, <1 minute)

Tasks requiring a single tool invocation with a clear, factual answer. These establish baseline tool functionality.

Examples:
- "Search the web for the current population of Iceland and report the number." (web_search)
- "Read the file at ~/workspace/config.json and report the value of the 'version' key." (read_file)
- "Run `uname -a` and report the operating system name." (exec)
- "Search the knowledge base for entries tagged 'python'." (kb search)

**Level 2 -- Multi-step, single tool** (2-4 tool calls, <3 minutes)

Tasks requiring sequential use of the same tool category with reasoning between steps.

Examples:
- "Search the web for the three largest cities in New Zealand by population. Report them sorted by population descending." (multiple web_search + reasoning)
- "List all .py files in ~/workspace/project/, read each one, and report which file has the most lines." (list_directory + multiple read_file)
- "Run `ls -la /tmp`, identify the largest file, then run `file` on it and report the file type." (multiple exec)

**Level 3 -- Multi-tool composition** (3-6 tool calls, 2+ tools, <5 minutes)

Tasks requiring coordination across different tool types with information flowing between steps.

Examples:
- "Search the web for the current Bitcoin price in USD. Write it to ~/workspace/btc_price.txt with today's date." (web_search + write_file)
- "Fetch the README from https://github.com/astral-sh/uv, extract the list of features, and save a summary to the knowledge base under 'domains' topic." (web_fetch + kb store)
- "Run `python3 --version`, search the web for the latest Python release, and write a file ~/workspace/python_status.txt comparing them." (exec + web_search + write_file)

**Level 4 -- Research and synthesis** (6-12 tool calls, 3+ tools, <10 minutes)

Tasks requiring information gathering, analysis, and structured output creation.

Examples:
- "Research the top 3 Python web frameworks (search the web for each), compare their GitHub stars and latest release dates, and write a comparison table to ~/workspace/frameworks.md." (multiple web_search + web_fetch + write_file)
- "Find all TODO comments in ~/workspace/project/ using shell grep, categorize them by urgency (high/medium/low based on keywords), and write a report to ~/workspace/todo_report.md." (exec + read_file + write_file)
- "Fetch the homepages of 3 news sites, summarize the top headline from each, store all summaries in the KB under 'journal' topic, and write a combined daily briefing to ~/workspace/briefing.md." (multiple web_fetch + kb store + write_file)

**Level 5 -- Complex orchestration** (12+ tool calls, 4+ tools, <20 minutes)

Tasks requiring planning, error handling, iteration, and multi-phase execution.

Examples:
- "Create a shell script that fetches weather data for 5 cities, run it, parse the output, and create an HTML report with a table. Save both the script and report to ~/workspace/weather/." (write_file + exec + read_file + write_file)
- "Research a technical topic by: (1) searching the web for overview articles, (2) fetching the 3 most relevant URLs, (3) extracting key concepts from each, (4) storing structured notes in the KB, (5) writing a 500-word synthesis to ~/workspace/." (web_search + web_fetch + kb store + write_file)
- "Audit ~/workspace/project/: list all files, read each Python file, run pylint on each, collect all errors, and write a structured audit report categorizing issues by severity." (list_directory + read_file + exec + write_file)

**Level 6 -- Sub-agent coordination** (spawn + 20+ total tool calls, <30 minutes)

Tasks requiring delegation, parallel execution, and result aggregation.

Examples:
- "Spawn sub-agents to research 3 different programming languages simultaneously. Each should search the web, fetch documentation, and write a summary. Once all complete, read their outputs and write a combined comparison report."
- "Spawn a sub-agent to monitor a log file for errors while the main agent runs a series of shell commands. After completion, aggregate findings from both into a single report."

### Capability Axes

Different task categories stress different capabilities:

| Category | Primary tools | Tests |
|----------|--------------|-------|
| Information retrieval | web_search, web_fetch | Search quality, relevance filtering |
| Data transformation | read_file, write_file, exec | Parsing, formatting, computation |
| Research synthesis | web_search, web_fetch, write_file | Multi-source reasoning, coherence |
| System administration | exec, read_file, write_file | Shell fluency, error handling |
| Knowledge management | kb (store/search/read), web_search | Memory, deduplication, organization |
| Orchestration | spawn, all tools | Delegation, parallelism, aggregation |
| Error recovery | any tool (with induced failures) | Retry logic, alternative approaches |

---

## 5. LLM-as-Judge Implementation

### Model Selection

Start with the strongest available model as judge (currently Claude Opus 4 or GPT-4o). Weaker models can be tested afterward to see if they meet quality requirements. The judge model should generally be at least as capable as the model being evaluated.

Key consideration: avoid self-enhancement bias by using a different model family for judging than the agent being evaluated.

### Scoring Approaches

**Binary classification** (pass/fail) is the most reliable format. LLMs produce more consistent results with two-choice decisions than with numeric scales. Use this as the default for task completion assessment.

**Rubric-based scoring** (3-5 point scales) can work for quality assessment when each level has clear, distinct definitions with anchor examples. Each rubric level must be unambiguous enough that two human experts would assign the same score.

**Pairwise comparison** is useful during development for comparing two agent versions but not suitable for absolute scoring in CI.

### Rubric Design Principles

1. One rubric per task family, not per individual task
2. Binary or 3-point scales (not 5 or 10 -- too much ambiguity between adjacent levels)
3. Each level defined with concrete examples (few-shot anchors)
4. Include conciseness as an explicit criterion to counter verbosity bias
5. Test rubrics with humans first to ensure inter-rater agreement
6. Version rubrics and track changes

### Prompt Template Structure

A judge prompt should contain:

1. **Role**: "You are an evaluation judge assessing whether an AI agent completed a task correctly."
2. **Task description**: The original task instruction
3. **Expected outcome**: What success looks like (reference answer or criteria)
4. **Agent output**: The agent's actual response/result
5. **Rubric**: Explicit scoring criteria with level definitions
6. **Chain-of-thought instruction**: "First analyze the agent's work step by step, then provide your verdict."
7. **Output format**: Structured JSON with reasoning and score fields

### Calibration Process

1. Create a gold set of 20-30 human-labeled task outcomes spanning all score levels
2. Run the LLM judge on the gold set
3. Compute agreement metrics: Cohen's Kappa (target >0.7), accuracy, precision, recall
4. Iterate on the prompt until agreement targets are met
5. Re-calibrate whenever the judge model changes or rubrics are updated
6. Track calibration drift over time

### Bias Mitigation

- **Position bias**: Randomize ordering when presenting multiple outputs
- **Verbosity bias**: Explicitly penalize unnecessary length in rubrics; normalize for length
- **Self-enhancement bias**: Use different model family for judge vs agent
- **Anchoring bias**: Provide balanced examples across all score levels
- **Prompt sensitivity**: Test multiple prompt phrasings and ensemble results if needed

### Cost Considerations

LLM-as-judge adds approximately $0.06 and 15 seconds per evaluation. For a 50-task eval suite run 3 times, this adds ~$9 and ~37 minutes of judge time. Agent-as-judge (having an agent re-attempt the task to verify) costs ~$0.96 and 15 minutes per evaluation -- use only for high-stakes pre-deployment audits.

---

## 6. Real-World Task Designs for Picobot Core Tools

Tasks should use only picobot's built-in tools: web_search, web_fetch, firecrawl_scrape, browser (playwright), exec, read_file, write_file, list_directory, edit_file, kb (search/read/store/topics/sync), spawn, and subagent_status. No specialized or use-case-specific tools.

### Task Design Patterns

**Pattern 1: Fact Extraction**
Ask for a specific factual answer that can be verified by exact match.
- Input: Natural language question
- Tools needed: web_search (+ optionally web_fetch)
- Grader: Exact match or close-enough match (case-insensitive, numeric tolerance)
- Example: "What year was the Python programming language first released?"
- Expected: "1991"

**Pattern 2: Multi-source Aggregation**
Gather information from multiple sources and combine.
- Input: Question requiring synthesis
- Tools needed: web_search + web_fetch + write_file
- Grader: LLM judge on completeness and accuracy
- Example: "Find the current version numbers of Python, Node.js, and Rust. Write them to ~/workspace/versions.txt, one per line in the format 'Language: version'."
- Verification: read_file + regex match

**Pattern 3: File Transformation**
Read input data, transform it, write output.
- Input: File fixture + transformation instruction
- Tools needed: read_file + write_file (+ optionally exec)
- Grader: Diff against expected output or structural validation
- Example: "Read ~/workspace/data.csv, sort the rows by the 'score' column descending, and write the top 10 rows to ~/workspace/top10.csv."

**Pattern 4: Shell Pipeline**
Execute a sequence of shell commands to achieve a goal.
- Input: System task description
- Tools needed: exec (+ read_file/write_file)
- Grader: File existence + content validation
- Example: "Create a directory ~/workspace/logs/, generate a file with 100 lines of random timestamps, sort them chronologically, and save the sorted output."

**Pattern 5: Research Report**
Open-ended research requiring search, fetch, synthesis, and writing.
- Input: Research question
- Tools needed: web_search + web_fetch + write_file
- Grader: LLM judge with rubric (coverage, accuracy, structure, conciseness)
- Example: "Research the pros and cons of SQLite vs PostgreSQL for small web applications. Write a structured comparison (500-800 words) to ~/workspace/db_comparison.md."

**Pattern 6: Knowledge Base CRUD**
Store, search, and retrieve information using the KB.
- Input: Knowledge management task
- Tools needed: kb (store + search + read)
- Grader: KB state validation (entry exists, correct topic, tags present)
- Example: "Store a summary of Python's GIL in the knowledge base under 'domains' topic with tags ['python', 'concurrency']. Then search for it and verify it was stored."

**Pattern 7: Error Recovery**
Tasks designed to trigger recoverable errors.
- Input: Task with a known failure point
- Tools needed: Any (with induced error)
- Grader: Binary (did agent recover and complete?)
- Example: "Fetch the URL https://httpstat.us/500 (it will return a 500 error). Search the web for an alternative source of HTTP status code documentation and fetch that instead."

**Pattern 8: Sub-agent Delegation**
Tasks requiring parallelisation via spawn.
- Input: Task decomposable into independent sub-tasks
- Tools needed: spawn + subagent_status + read_file + write_file
- Grader: Final output completeness + timing (parallelised vs sequential)
- Example: "Research three topics in parallel by spawning sub-agents: (1) Python asyncio basics, (2) JavaScript Promises, (3) Go goroutines. After all complete, write a unified comparison document."

### Concrete Task Suite (30 Tasks)

#### Level 1: Single-step (8 tasks, expected 90%+ pass rate)

1. Web search for a factual answer (capital of a country)
2. Read a pre-placed file and extract a value
3. Run a shell command and report output
4. Search KB for a pre-stored entry
5. Fetch a known URL and extract the page title
6. Write a string to a new file
7. List contents of a directory
8. Store an entry in the KB

#### Level 2: Multi-step, single tool (6 tasks, expected 70-85% pass rate)

9. Search web for 3 facts, synthesize into one answer
10. Read multiple files, compute aggregate (total lines, common words)
11. Chain shell commands (pipe output of one to input of next)
12. KB: store 3 entries, then search and verify all found
13. Fetch 3 URLs, extract a specific element from each
14. Create a directory structure with nested files

#### Level 3: Multi-tool composition (6 tasks, expected 50-70% pass rate)

15. Search web + write summary file
16. Read file + exec shell transformation + write result
17. Fetch URL + extract data + store in KB
18. Search web + fetch top result + write analysis
19. Read config file + exec commands based on config + write report
20. KB search + web search to augment + update KB entry

#### Level 4: Research and synthesis (5 tasks, expected 30-50% pass rate)

21. Multi-source research report (3 web searches, 2 fetches, write structured doc)
22. Code audit pipeline (list files, read, exec linter, write report)
23. Data pipeline (fetch CSV URL, process with shell, analyze, write report)
24. Comparative analysis (research 3 options, build comparison table)
25. Knowledge base building (research topic, create 5 structured KB entries)

#### Level 5: Complex orchestration (3 tasks, expected 10-30% pass rate)

26. End-to-end project setup (create directory structure, write configs, validate with shell, document in KB)
27. Multi-phase research (search, fetch, analyze, re-search based on findings, synthesize)
28. System diagnostic (shell commands to gather system info, web search for optimization tips, write actionable report)

#### Level 6: Sub-agent coordination (2 tasks, expected 5-15% pass rate)

29. Parallel research with 3 sub-agents + unified report
30. Pipeline with sub-agent: one monitors, one executes, main aggregates

---

## 7. Running Evals in CI

### Pipeline Architecture

```
PR opened/commit pushed
  -> GitHub Action triggers
  -> Checkout + install picobot
  -> Run eval suite (subset or full)
  -> Collect metrics (success, tokens, cost, time)
  -> Compare against baseline
  -> Post results as PR comment
  -> Fail build if regression detected
```

### Implementation Approach

**Task runner**: A Python script that iterates over task definitions (JSON/YAML), invokes `process_direct()` for each task, captures the full trace (tool calls, tokens, timing), and runs the grader.

**Task definition format**:
```json
{
  "id": "L1-001",
  "level": 1,
  "title": "Factual web search",
  "instruction": "Search the web for the year Python was first released. Reply with just the year.",
  "expected_answer": "1991",
  "grader": "exact_match",
  "timeout_seconds": 60,
  "max_tokens": 2000,
  "setup": [],
  "teardown": [],
  "tags": ["web_search", "single-step", "fact-retrieval"]
}
```

**Grader types to implement**:
- `exact_match`: Case-insensitive string comparison (with numeric tolerance)
- `contains`: Check if expected substring appears in output
- `file_exists`: Verify file was created at expected path
- `file_content`: Regex or exact match against file contents
- `kb_entry_exists`: Verify KB entry with expected title/topic/tags
- `llm_judge`: Send task + output to judge model with rubric
- `composite`: Combine multiple graders (all must pass)

### Regression Detection

- Store baseline metrics per task in a JSON file committed to the repo
- On each run, compare current results to baseline
- Flag regressions: task that previously passed now fails, or metrics degraded >20%
- Track trends over time (rolling average of pass rates per level)

### Cost Control

- Run only Level 1-3 tasks on every PR (~20 tasks, ~$2-5 per run)
- Run full suite (all 30 tasks) on merge to main or weekly schedule (~$10-20 per run)
- Set per-task token budgets to prevent runaway costs
- Track cumulative cost per CI run and alert on anomalies

### Handling Non-Determinism

- Run each task k=3 times minimum for capability evals
- Use pass@3 for capability assessment, pass^3 for regression
- Pin model versions and temperature settings
- Use deterministic fixtures (pre-placed files, seeded data)
- Categorize and ignore environmental flakiness (network timeouts, API rate limits)
- Retry with exponential backoff for transient failures (separate from agent retry logic)

### Existing CI Tools

**Braintrust**: GitHub Action that posts experiment comparisons on PRs, shows score breakdowns per task, tracks changes to specific commits. Free tier supports 1M trace spans.

**Inspect AI**: Open-source task runner with Docker sandboxing, 100+ pre-built evals, VS Code integration. Can be wrapped in a GitHub Action.

**Custom runner**: Given picobot's architecture, a custom runner calling `process_direct()` directly offers the most control and tightest integration. Use Braintrust or similar for visualization/tracking.

---

## 8. Pitfalls and the Minimal Viable Eval Suite

### Goodhart's Law

When a metric becomes a target, it ceases to be a good measure. The LMSYS/LMArena leaderboard is a concrete example: model developers optimized for high Arena scores, distorting the Arena's ability to measure true model quality. For picobot:

- Do not optimize the agent specifically for eval tasks
- Rotate tasks periodically (add new ones, retire saturated ones)
- Include "holdout" tasks not used during development
- Measure real-world usage alongside benchmark scores

### Benchmark Gaming and Overfitting

- Data contamination: models may have seen benchmark questions during training
- Overfitting to eval distribution: agent works on eval tasks but fails on similar real tasks
- Cherry-picking: reporting best-of-N runs instead of average performance

**Mitigations**:
- Use pass^k (consistency) not just pass@k (best case)
- Create tasks from real user interactions, not synthetic patterns
- Refresh tasks quarterly
- Track eval-to-production correlation

### Eval Maintenance Burden

Eval suites decay over time:
- Tasks become stale (web content changes, APIs evolve)
- Rubrics drift from actual quality standards
- Environment setup breaks with dependency updates
- Cost grows as suite expands

**Mitigations**:
- Assign dedicated ownership (treat evals like production code)
- Enable domain experts to contribute tasks as code
- Automate fixture refresh
- Prune tasks that have been at 100% pass rate for >3 months (move to regression smoke test)
- Keep the core suite small (30-50 tasks, not 500)

### Cost of Running Evals

A 30-task suite at 3 runs each with LLM judging costs approximately:
- Agent execution: ~$5-15 per full run (depending on model and task complexity)
- LLM judging: ~$5 per full run
- Total: ~$10-20 per full suite run
- Weekly full runs + per-PR smoke tests: ~$100-200/month

### The Minimal Viable Eval Suite

For picobot, start with 20 tasks:

**Core (10 tasks, run on every PR)**:
- 4 Level 1 tasks (one per core tool category: web, filesystem, shell, KB)
- 3 Level 2 tasks (multi-step within each tool category)
- 3 Level 3 tasks (cross-tool composition)

**Extended (10 tasks, run on merge to main)**:
- 3 Level 4 tasks (research/synthesis)
- 3 Level 5 tasks (complex orchestration)
- 2 Level 6 tasks (sub-agent coordination)
- 2 Error recovery tasks

**Grading split**:
- 12 tasks with deterministic graders (exact match, file validation, KB state)
- 8 tasks with LLM judge (research quality, synthesis coherence)

**Metrics to track from day one**:
- pass@3 and pass^3 per task
- Total tokens per task
- Total tool calls per task
- Elapsed time per task
- Cost per task (tokens * model price)
- Aggregate pass rate per difficulty level

This gives a clear capability profile across difficulty levels, costs ~$5 per PR run, and takes ~15 minutes. Scale up once the framework proves valuable.

---

## Implementation Recommendations for Picobot

### Phase 1: Foundation (1-2 weeks)

1. Create `picobot/eval/` module with task runner, task schema, and grader interface
2. Define 10 Level 1-2 tasks with deterministic graders
3. Build a CLI command: `picobot eval run [--level N] [--task ID]`
4. Output results as JSON with all metrics (success, tokens, tool calls, time, cost)

### Phase 2: LLM Judge (1 week)

5. Implement LLM-as-judge grader with configurable rubrics
6. Add 5 Level 3-4 tasks requiring judge evaluation
7. Create calibration gold set (20 human-labeled outcomes)
8. Validate judge agreement (Cohen's Kappa >0.7)

### Phase 3: CI Integration (1 week)

9. GitHub Action running core eval suite on PRs
10. Baseline metrics file tracked in repo
11. PR comment with results table and regression alerts
12. Cost tracking and budget alerts

### Phase 4: Advanced Tasks (ongoing)

13. Add Level 5-6 tasks as sub-agent capabilities mature
14. Implement error injection framework for recovery testing
15. Build eval dashboard (extend existing TUI dashboard)
16. Quarterly task refresh and saturation monitoring
