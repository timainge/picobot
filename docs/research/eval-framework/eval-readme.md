# Eval Framework

In-repo eval suite at `picobot/eval/`. Runs the agent against graded tasks in isolated workspaces, no mocks.

## Quick Start

```bash
picobot eval list                     # see all 26 tasks
picobot eval list --level 1           # filter by difficulty
picobot eval run --level 1            # run level 1 tasks
picobot eval run --task L1-web-fact   # run single task
picobot eval run --runs 3             # k-runs for variance
picobot eval run --output results.json --save-baseline baseline.json
picobot eval run --baseline baseline.json   # compare against previous
```

## Task Levels

| Level | Count | What | Expected Pass Rate |
|-------|-------|------|--------------------|
| 1 | 6 | Single tool, single step (read file, shell cmd, web fact) | 90%+ |
| 2 | 4 | Multi-step, single tool category (multi-file, pipeline) | 70-85% |
| 3 | 5+2 | Multi-tool composition (web→file, fetch→KB, CSV pipeline) | 50-70% |
| 4 | 3 | Research and synthesis (comparison reports, code audit) | 30-50% |
| 5 | 4 | Complex orchestration (project setup, iterative research) | 10-30% |
| 6 | 2 | Sub-agent tasks (parallel research, monitoring pipeline) | 5-15% |

Plus 2 error recovery tasks (ER-*) graded on recovery behavior, not initial success.

## Graders

- **Deterministic**: `exact_match`, `contains`, `file_exists`, `file_content`, `kb_entry_exists`, `composite`
- **LLM judge**: Sends agent output + rubric to a judge model (default Haiku). Rubrics in `picobot/eval/rubrics/`.

Levels 1-2 use deterministic graders. Levels 3+ mix deterministic checks (file exists) with LLM judge (quality assessment).

## Architecture

```
picobot/eval/
├── schema.py          # Pydantic models: EvalTask, GraderConfig, EvalResult, EvalSuiteResult
├── runner.py          # EvalRunner: loads YAML, creates temp workspace, runs agent, grades
├── baseline.py        # Save/load/compare baselines, regression detection
├── graders/
│   ├── __init__.py    # get_grader() dispatch, configure_llm_judge()
│   ├── deterministic.py  # ExactMatch, Contains, FileExists, FileContent, KBEntry, Composite
│   └── llm_judge.py      # LLMJudgeGrader with rubric loading and JSON parsing
├── rubrics/           # YAML scoring rubrics (research_report, data_synthesis, error_recovery)
└── tasks/             # YAML task definitions per level
```

Each task runs in a fresh temp directory with its own git-initialized workspace and KB structure. Setup steps place fixture files before the agent runs. The runner enforces timeouts via `asyncio.wait_for`.

## Token Tracking

`process_direct()` now returns `AgentResult` (not `str`) with metrics:

```python
result = await agent_loop.process_direct("hello")
result.response           # the text
result.prompt_tokens      # from LLM
result.completion_tokens
result.total_tokens
result.cost_usd
result.tool_calls
result.iterations
result.elapsed_seconds
str(result)               # still works — returns result.response
```

Token usage is captured from both streaming and non-streaming LLM calls and accumulated in `ToolCallLogger`.

## Baselines

```bash
# Save after a known-good run
picobot eval run --save-baseline eval-baseline.json

# Compare future runs against it
picobot eval run --baseline eval-baseline.json
```

Flags regressions (was pass → now fail), improvements, and metric changes >20%.

## Adding Tasks

Create a YAML file in `picobot/eval/tasks/` following the schema:

```yaml
tasks:
  - id: L2-my-task
    level: 2
    title: "Short description"
    instruction: "What to tell the agent. Use ~/workspace/ for paths."
    tags: [filesystem, shell]
    setup:
      - type: write_file
        path: "data/input.txt"
        content: "fixture content"
    grader:
      type: contains
      expected: "expected substring"
```

Run `uv run pytest tests/test_task_loading.py` to validate the YAML.
