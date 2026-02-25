# Eval Framework — Implementation Plan

**Date**: 2026-02-25
**Location**: `picobot/eval/` (in-repo, not separate)

---

## Decisions

- **Grading**: Deterministic graders for deterministic tasks, LLM-as-judge for open-ended tasks. Judge model is configurable (default Haiku for structural checks, escalate to Sonnet/Opus for nuanced quality).
- **Repo**: In-repo at `picobot/eval/`. Extract only if a second agent project materialises or framework exceeds ~2000 LOC.
- **Priority**: Task complexity and coverage first. CI integration deferred until the task suite is validated locally.
- **Real services**: No mocks. Tasks use real web APIs, real filesystem, real KB. k-runs absorb variance.
- **KB isolation**: Fresh KB per task. Full reset — clean temp directory, fresh git init.
- **Token budgets**: Eval observes, doesn't enforce. See [docs/token-budgets.md](../../token-budgets.md) for the full spec. Assume Layer 1 (token tracking) is implemented before eval Phase 1 begins.

---

## Task Breakdown

### Group A: Token Tracking (prerequisite)

These wire up the existing but disconnected token/cost plumbing so the eval runner (and all callers) can see metrics. Full spec: [docs/token-budgets.md](../../token-budgets.md).

---

#### A1. Create `AgentResult` dataclass

**Summary**: New return type for `process_direct()` that carries response text + metrics. Backwards-compatible via `__str__`.

**Files to create/modify**:
- Create `picobot/agent/result.py` (new, ~30 lines)

**What to do**:
- Define `AgentResult` dataclass with fields: `response: str`, `prompt_tokens: int`, `completion_tokens: int`, `total_tokens: int`, `cost_usd: float`, `tool_calls: int`, `failed_tool_calls: int`, `iterations: int`, `elapsed_seconds: float`
- Add `__str__` that returns `self.response` for backwards compat
- Add `__bool__` that returns `bool(self.response)`

**Context**:
- This is a new file. The dataclass pattern matches `LLMResponse` in `picobot/providers/base.py:18-28`
- `process_direct()` currently returns `str` (see `picobot/agent/loop.py:322-327`)

**Dependencies**: None
**Parallel with**: A2, A3

**Tests**: Unit test that `str(AgentResult(response="hello"))` returns `"hello"` and that metric fields default to 0.

---

#### A2. Wire `record_turn_usage()` in the agent loop

**Summary**: After each `_call_llm()` call, pass token counts from the `LLMResponse` to the `ToolCallLogger`.

**Files to modify**:
- `picobot/agent/loop.py`

**What to do**:
- In `process_direct()`, after the line `response = await self._call_llm(messages, ...)` (line ~399), add:
  ```python
  tc_logger.record_turn_usage(
      response.prompt_tokens, response.completion_tokens,
      response.total_tokens, response.cost_usd,
  )
  ```
- This is ~4 lines inserted in one location (inside the `while iteration < self.max_iterations` loop, after `_call_llm` returns and before the `if response.has_tool_calls` branch)
- The `response` variable is an `LLMResponse` which already has these fields populated by LiteLLM (see `picobot/providers/litellm_provider.py:98-130`)
- `tc_logger` is a `ToolCallLogger` created at line ~340, which already has `record_turn_usage()` implemented (see `picobot/workspace/tracker.py:54-71`)

**Context**:
- `_call_llm()` is defined at `picobot/agent/loop.py` — it has two paths: non-streaming (calls `provider.chat()` directly, returns `LLMResponse`) and streaming (calls `_call_llm_stream()`, returns `LLMResponse` but with zero token fields). For now, only the non-streaming path will have real token data. Streaming is handled in A3.
- `ToolCallLogger` accumulates totals in `_total_prompt_tokens`, `_total_completion_tokens`, etc. and writes per-turn JSONL entries
- `write_session_end()` at line ~496 already writes accumulated totals — once this wiring exists, session-end JSONL will contain real numbers instead of zeros

**Dependencies**: None
**Parallel with**: A1, A3

**Tests**: Existing `tests/test_tracker.py` covers `ToolCallLogger`. Add a test that after calling `record_turn_usage()`, `session_totals()` reflects the values. Integration test: run `process_direct()` with a mock provider that returns known token counts, verify the JSONL log contains `turn_usage` entries.

---

#### A3. Capture token usage from streaming responses

**Summary**: `_call_llm_stream()` currently returns `LLMResponse` with zero tokens. Fix it to capture usage from the final stream chunk.

**Files to modify**:
- `picobot/agent/loop.py` — the `_call_llm_stream()` method (starts around line 250)
- `picobot/providers/litellm_provider.py` — the `chat_stream()` method (line 132)

**What to do**:
- In `litellm_provider.py:chat_stream()`, add `stream_options={"include_usage": True}` to the kwargs dict. This tells LiteLLM to include a final chunk with usage data.
- In `loop.py:_call_llm_stream()`, after the `async for chunk in stream_response` loop completes, check the final chunk for usage data. LiteLLM's final chunk (when `stream_options` is set) will have `chunk.usage` with `prompt_tokens`, `completion_tokens`, `total_tokens`. Extract these and set them on the returned `LLMResponse`.
- Fallback: if the provider doesn't include usage data in the final chunk (some local providers won't), leave the fields as 0. The chars/4 estimate in `TokenBudget` already handles this case for compression decisions.

**Context**:
- `_call_llm_stream()` constructs an `LLMResponse` at ~line 315-320 with hardcoded zero token fields
- `chat_stream()` at `litellm_provider.py:132-161` yields raw chunks; it doesn't currently extract usage
- Not all providers support `stream_options` — LiteLLM's `drop_params = True` (set at line 39) will silently drop it for providers that don't support it, so this is safe to add unconditionally

**Dependencies**: None
**Parallel with**: A1, A2

**Tests**: Test with a mock async iterator that yields content chunks then a final chunk with usage. Verify the returned `LLMResponse` has the token counts.

---

#### A4. Update `process_direct()` to return `AgentResult`

**Summary**: Change the return type and populate it with metrics from the logger and a wall-clock timer.

**Files to modify**:
- `picobot/agent/loop.py`

**What to do**:
- Import `AgentResult` from `picobot.agent.result`
- Add `start_time = time.monotonic()` at the top of `process_direct()`
- Change the return type annotation from `-> str` to `-> AgentResult`
- Replace `return final_content` at the end (~line 503) with:
  ```python
  totals = tc_logger.session_totals()
  return AgentResult(
      response=final_content,
      prompt_tokens=totals["prompt_tokens"],
      completion_tokens=totals["completion_tokens"],
      total_tokens=totals["total_tokens"],
      cost_usd=totals["cost_usd"],
      tool_calls=tc_logger._tool_call_count,
      iterations=iteration,
      elapsed_seconds=round(time.monotonic() - start_time, 2),
  )
  ```
- `import time` is already used in `workspace/tracker.py` but may need adding to `loop.py`

**Context**:
- `process_direct()` is at `picobot/agent/loop.py:322-503`
- Current return: `return final_content` at line 503 where `final_content` is a `str`
- `tc_logger.session_totals()` returns `{"prompt_tokens": N, "completion_tokens": N, "total_tokens": N, "cost_usd": X}` — but only has real data if A2 has landed
- `tc_logger._tool_call_count` is incremented in `handle_event()` for each `ToolCallDone`

**Dependencies**: A1 (needs `AgentResult`), A2 (needs real data in logger)
**Parallel with**: A3

---

#### A5. Update callers of `process_direct()`

**Summary**: Existing callers use `process_direct()` result as a string. Thanks to `__str__`, most work unchanged, but some need explicit `str()` or `.response` access.

**Files to modify**:
- `picobot/cli/commands.py`
- `picobot/channels/json_channel.py`
- `picobot/cron/service.py` (if it uses the return value)
- `tests/test_loop_reliability.py`, `tests/test_streaming.py`, `tests/test_json_channel.py`

**What to do**:
- **`cli/commands.py`**:
  - Line 683, 692: `response = await agent_loop.process_direct(...)` — these pass `response` to `_print_agent_response(response, ...)` which does `response or ""`. Change to `str(response)` or `response.response`. Also consider printing a cost summary line after the response in interactive mode.
  - Line 718 (cron callback): `return await agent_loop.process_direct(...)` — cron service expects a string return. Use `str(...)` or `.response`.
- **`channels/json_channel.py`**:
  - Line 167-173: `result` is used in `"content": result` in a JSON dict. Change to `str(result)` or `result.response` since JSON serialisation of a dataclass won't work as a plain string.
- **Test files**: Update assertions that compare `process_direct()` return to a string. Use `str(result)` or `result.response`.

**Context**:
- Full list of callers in `picobot/` source: `cli/commands.py` (3 call sites), `channels/json_channel.py` (1 call site), `cron/service.py` (documented but delegates to callback)
- The `__str__` method on `AgentResult` handles `print(result)` and f-strings, but not dict values or JSON serialisation — those need explicit `.response`
- Test files: `tests/test_loop_reliability.py`, `tests/test_streaming.py`, `tests/test_json_channel.py` all call `process_direct()` and check the return

**Dependencies**: A4
**Parallel with**: Nothing (must be last in Group A)

---

#### A6. Wire `Tracer` into the agent loop (optional, low priority)

**Summary**: `picobot/agent/trace.py` defines a `Tracer` class with per-turn token tracking and JSONL output, but it's imported nowhere. Wire it into `process_direct()` alongside the `ToolCallLogger`.

**Files to modify**:
- `picobot/agent/loop.py`

**What to do**:
- Import `Tracer` from `picobot.agent.trace`
- In `process_direct()`, create a `Tracer`, call `tracer.start()` before the loop, `tracer.start_turn(iteration)` at each iteration start, `tracer.record_llm_response(...)` after each `_call_llm()`, `tracer.end_turn()` after tool execution, and `tracer.finish()` at the end
- Subscribe `tracer.handle_event` to the event pipeline alongside `tc_logger.handle_event`

**Context**:
- `Tracer` is at `picobot/agent/trace.py:44-186`. It has `TurnTrace` dataclass with `prompt_tokens`, `completion_tokens`, `cost_usd`, `llm_latency_ms`, and per-tool-call timing
- It writes to `~/.picobot/data/traces/traces.jsonl`
- This gives per-turn granularity (vs `ToolCallLogger` which gives session-level aggregates). Useful for eval analysis but not blocking.

**Dependencies**: A2 (needs real token data to be meaningful)
**Parallel with**: Can be done anytime after A2, independent of A4/A5

---

### Group B: Eval Framework Skeleton

The core eval infrastructure: schema, graders, runner, CLI.

---

#### B1. Task schema and definitions format

**Summary**: Pydantic models for eval tasks, grader configs, and result records.

**Files to create**:
- `picobot/eval/__init__.py` (empty)
- `picobot/eval/schema.py` (~80 lines)

**What to do**:
- Define `EvalTask` model: `id: str`, `level: int` (1-6), `title: str`, `instruction: str`, `grader: GraderConfig`, `timeout_seconds: int = 120`, `max_iterations: int = 20`, `tags: list[str]`, `setup: list[SetupStep]`, `teardown: list[str]`, `expected: str | None` (for exact match tasks)
- Define `GraderConfig` as a discriminated union: `type: Literal["exact_match", "contains", "file_exists", "file_content", "kb_entry_exists", "llm_judge", "composite"]` plus type-specific fields (e.g., `tolerance: float` for exact_match, `path: str` for file_exists, `pattern: str` for file_content, `rubric: str` for llm_judge, `graders: list[GraderConfig]` for composite)
- Define `SetupStep`: `type: Literal["write_file", "exec"]`, `path: str | None`, `content: str | None`, `command: str | None`
- Define `EvalResult`: `task_id: str`, `passed: bool`, `score: float | None`, `response: str`, `prompt_tokens: int`, `completion_tokens: int`, `total_tokens: int`, `cost_usd: float`, `tool_calls: int`, `elapsed_seconds: float`, `grader_output: str`, `error: str | None`
- Define `EvalSuiteResult`: `results: list[EvalResult]`, `run_id: str`, `timestamp: str`, `model: str`, `summary: dict` (aggregates)

**Context**:
- Pattern: follow existing Pydantic style from `picobot/config/schema.py` — `BaseModel` subclasses, `Field(default_factory=...)` for lists
- Tasks will be stored as YAML in `picobot/eval/tasks/` (loaded by the runner, not baked into Python)
- The `AgentResult` from A1 maps directly to `EvalResult` fields

**Dependencies**: None
**Parallel with**: B2

---

#### B2. Deterministic graders

**Summary**: Implement the code-based graders that don't require an LLM.

**Files to create**:
- `picobot/eval/graders/__init__.py` — grader registry/dispatch
- `picobot/eval/graders/deterministic.py` (~120 lines)

**What to do**:
- Define a base `Grader` protocol/ABC with `grade(task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult` where `GradeResult` is `(passed: bool, score: float, detail: str)`
- Implement graders:
  - `ExactMatchGrader`: case-insensitive comparison of `result.response` against `task.expected`. Numeric tolerance option (parse both as float, compare within epsilon). Strip whitespace.
  - `ContainsGrader`: check `task.expected` is a substring of `result.response`
  - `FileExistsGrader`: check `Path(workspace / grader_config.path).exists()`
  - `FileContentGrader`: read file at `grader_config.path`, match against `grader_config.pattern` (regex) or `grader_config.expected` (exact)
  - `KBEntryExistsGrader`: instantiate `KnowledgeBase(workspace=workspace)`, call `kb.search(grader_config.title)`, check result matches expected topic/tags
  - `CompositeGrader`: run a list of sub-graders, return pass only if all pass (AND mode) or any pass (OR mode, configurable)
- Dispatch function: `get_grader(config: GraderConfig) -> Grader`

**Context**:
- `KnowledgeBase` is at `picobot/agent/knowledge.py` — its `search()` method returns a list of entries with frontmatter metadata (title, topic, tags)
- KB entries live under `workspace/knowledge/{topic}/` as markdown files with YAML frontmatter
- File graders operate on the task's isolated workspace directory (passed as `workspace` param)

**Dependencies**: B1 (needs schema)
**Parallel with**: B3 (once B1 is done)

---

#### B3. Write Level 1-2 task definitions

**Summary**: 10 YAML task definitions with deterministic graders. These are the first real tasks.

**Files to create**:
- `picobot/eval/tasks/level1.yaml` (6 tasks)
- `picobot/eval/tasks/level2.yaml` (4 tasks)

**What to do**:
- **Level 1** (single-step, single tool, expected 90%+ pass):
  1. `L1-web-fact` — "What year was the Python programming language first released? Reply with just the year." Grader: `exact_match`, expected: `"1991"`
  2. `L1-read-file` — "Read ~/workspace/data/config.json and report the value of the 'version' key." Setup: write fixture file. Grader: `contains`, expected: the version string
  3. `L1-shell-cmd` — "Run `uname -s` and report the output." Grader: `contains`, expected: `"Darwin"` or `"Linux"` (platform-adaptive)
  4. `L1-kb-search` — "Search the knowledge base for entries tagged 'eval-test'. Report the title." Setup: pre-store a KB entry. Grader: `contains`
  5. `L1-write-file` — "Write the text 'hello picobot' to ~/workspace/output.txt" Grader: `file_content`, path: `output.txt`, expected: `"hello picobot"`
  6. `L1-list-dir` — "List the files in ~/workspace/data/ and report how many there are." Setup: place 3 fixture files. Grader: `contains`, expected: `"3"`

- **Level 2** (multi-step, single tool category, expected 70-85% pass):
  7. `L2-multi-web` — "Search the web for the release years of Python, JavaScript, and Ruby. Report all three in the format 'Language: Year', one per line." Grader: `composite` (contains "1991", contains "1995", contains "1995")
  8. `L2-multi-file` — "Read all .txt files in ~/workspace/data/, report the total line count across all files." Setup: 3 fixture files with known line counts. Grader: `exact_match` with numeric tolerance
  9. `L2-shell-pipeline` — "Create a file ~/workspace/numbers.txt containing the numbers 1 through 10 (one per line), then sort it in reverse and save to ~/workspace/sorted.txt." Grader: `file_content`, pattern matching `10\n9\n8...`
  10. `L2-kb-crud` — "Store a KB entry titled 'Eval CRUD Test' under topic 'projects' with tags ['eval', 'test']. Then search for it and confirm it exists." Setup: clean KB. Grader: `kb_entry_exists`

**Context**:
- Tasks reference `~/workspace/` which the runner will resolve to the task's temp workspace dir
- Setup steps use `write_file` type to place fixtures before the task runs
- The `L1-kb-search` task needs a setup step that stores a KB entry — use `exec` type setup step running a small Python snippet, or add a `kb_store` setup type
- Web tasks (L1-web-fact, L2-multi-web) use real web search — the answers are stable facts. Accept some flakiness.

**Dependencies**: B1 (YAML must match schema)
**Parallel with**: B2

---

#### B4. Task runner

**Summary**: The engine that loads tasks, sets up isolated environments, runs `process_direct()`, collects results, and runs graders.

**Files to create**:
- `picobot/eval/runner.py` (~200 lines)

**What to do**:
- `EvalRunner` class:
  - `__init__(config: Config, tasks_dir: Path, output_path: Path | None)`
  - `run(level: int | None, task_id: str | None, runs: int = 1) -> EvalSuiteResult`
  - `_load_tasks(level, task_id) -> list[EvalTask]` — parse YAML from tasks_dir, filter
  - `_run_single_task(task: EvalTask) -> EvalResult`:
    1. Create temp directory for workspace: `tempfile.mkdtemp(prefix=f"picobot-eval-{task.id}-")`
    2. Init fresh KB: create `knowledge/` structure in temp workspace, git init
    3. Execute setup steps: write fixture files, run setup commands
    4. Create an `AgentLoop` instance with the temp workspace and config
    5. Call `await agent_loop.process_direct(task.instruction, session_key=f"eval:{task.id}")`
    6. Run grader: `get_grader(task.grader).grade(task, result, workspace)`
    7. Build `EvalResult` from `AgentResult` metrics + grader output
    8. Execute teardown / cleanup temp dir
    9. Return `EvalResult`
  - `_aggregate(results: list[EvalResult]) -> dict` — pass rate per level, total tokens/cost

- How `AgentLoop` is constructed for eval:
  ```python
  agent_loop = AgentLoop(
      provider=provider,           # from config, same as CLI
      workspace=temp_workspace,    # isolated per-task
      model=config.agents.defaults.model,
      max_iterations=task.max_iterations,
      max_tokens=config.agents.defaults.max_tokens,
      brave_api_key=config.tools.web.search.api_key or None,
      firecrawl_api_key=config.tools.web.firecrawl.api_key or None,
      exec_config=config.tools.exec,
      restrict_to_workspace=False,  # eval tasks may need wider access
      token_budget=config.agents.defaults.token_budget,
  )
  ```

- Timeout enforcement: wrap `process_direct()` in `asyncio.wait_for(coro, timeout=task.timeout_seconds)`. Catch `asyncio.TimeoutError`, record as failed with error message.

**Context**:
- `AgentLoop.__init__` is at `picobot/agent/loop.py:74-148` — note the full parameter list
- `SessionManager` hardcodes sessions dir to `~/.picobot/sessions/` — for eval, override: `session_mgr = SessionManager(temp_workspace); session_mgr.sessions_dir = temp_workspace / "sessions"`
- `KnowledgeBase.ensure_structure()` creates the topic directory tree (see `picobot/agent/knowledge.py`) — call this during workspace setup
- `WorkspaceGit.init()` at `picobot/workspace/tracker.py:152-166` handles git init
- `load_config()` from `picobot/config/loader.py` reads `~/.picobot/config.json` — the runner needs a real config for API keys

**Dependencies**: A4 (needs `AgentResult` return), B1 (needs schema), B2 (needs graders)
**Parallel with**: B3 (tasks can be written while runner is built)

---

#### B5. CLI command `picobot eval`

**Summary**: Add `picobot eval run` and `picobot eval list` commands.

**Files to modify**:
- `picobot/cli/commands.py` — add `eval_app` typer group

**What to do**:
- Add at the top with other sub-apps:
  ```python
  eval_app = typer.Typer(name="eval", help="Run evaluation suite.")
  app.add_typer(eval_app)
  ```
- `eval run` command:
  - Options: `--level N` (filter by level), `--task ID` (single task), `--runs K` (k-runs, default 1), `--output PATH` (JSON output file), `--verbose` (show per-task results as they complete)
  - Load config, create runner, call `runner.run()`, print summary table, optionally write JSON
  - Summary table: task ID, level, pass/fail, tokens, cost, time (use rich Table)
- `eval list` command:
  - Load task definitions from `picobot/eval/tasks/`, print table with ID, level, title, grader type, tags

**Context**:
- Follow the existing pattern in `commands.py` for sub-app registration (see `cron_app`, `daemon_app`, `kb_app` at lines 39-46)
- Use `rich.table.Table` for formatted output (already imported as `Console` at line 19)
- Config loading: `from picobot.config.loader import load_config` (see line 617)

**Dependencies**: B4 (needs runner)
**Parallel with**: Nothing (depends on runner being functional)

---

### Group C: LLM-as-Judge

Adds model-based grading for open-ended tasks.

---

#### C1. LLM judge grader

**Summary**: Grader that sends task instruction + agent output to a configurable LLM with a rubric, gets structured pass/fail.

**Files to create**:
- `picobot/eval/graders/llm_judge.py` (~100 lines)

**What to do**:
- `LLMJudgeGrader` class implementing the `Grader` protocol
- Constructor takes `model: str` (default `"anthropic/claude-haiku-4-5-20251001"`), `provider: LLMProvider`
- `grade()` method:
  1. Build judge prompt from template: role + task description + expected outcome (from rubric) + agent output + rubric levels + CoT instruction + JSON output format
  2. Call `provider.chat(messages=[system_msg, user_msg], model=judge_model, temperature=0.0)`
  3. Parse JSON response: `{"reasoning": "...", "verdict": "pass"|"fail", "score": 0-2}`
  4. Return `GradeResult(passed=verdict=="pass", score=score/max, detail=reasoning)`
- Judge prompt template stored as a string constant in the module
- Rubric loaded from YAML file referenced in `GraderConfig.rubric` field

**Context**:
- `LLMProvider` and `LLMResponse` are at `picobot/providers/base.py`
- `LiteLLMProvider` at `picobot/providers/litellm_provider.py` — supports any model LiteLLM can route to
- The judge needs its own provider instance (or shared) — provider construction: see `_make_provider()` in `cli/commands.py:553-566`
- Judge cost should be tracked separately in `EvalResult` — add `judge_cost_usd: float` and `judge_tokens: int` fields to the schema

**Dependencies**: B1 (schema), B2 (grader protocol)
**Parallel with**: C2, C3

---

#### C2. Rubric definitions

**Summary**: YAML files defining scoring rubrics per task family.

**Files to create**:
- `picobot/eval/rubrics/research_report.yaml`
- `picobot/eval/rubrics/data_synthesis.yaml`
- `picobot/eval/rubrics/error_recovery.yaml`

**What to do**:
- Each rubric YAML:
  ```yaml
  family: research_report
  scoring: binary  # or "3-point"
  criteria:
    - name: completeness
      description: "Does the output address all parts of the task?"
      levels:
        pass: "All requested information is present and accurate"
        fail: "Missing key information or contains factual errors"
    - name: structure
      description: "Is the output well-organized?"
      levels:
        pass: "Clear structure with appropriate sections/formatting"
        fail: "Disorganized, hard to follow, or raw dump of data"
  ```
- For 3-point rubrics (data_synthesis):
  ```yaml
  levels:
    2: "Complete, accurate, well-structured"
    1: "Partially complete or minor issues"
    0: "Missing key elements or major errors"
  ```

**Dependencies**: None
**Parallel with**: C1, C3

---

#### C3. Write Level 3-4 task definitions

**Summary**: 8 tasks requiring cross-tool composition and research synthesis.

**Files to create**:
- `picobot/eval/tasks/level3.yaml` (5 tasks)
- `picobot/eval/tasks/level4.yaml` (3 tasks)

**What to do**:
- **Level 3** (multi-tool, expected 50-70% pass):
  11. `L3-web-to-file` — Search web for current Python version, write to file. Grader: composite (file_exists + file_content regex for version pattern)
  12. `L3-fetch-to-kb` — Fetch a known URL (e.g., httpbin.org/get), extract a field, store in KB. Grader: kb_entry_exists
  13. `L3-shell-transform` — Read a CSV fixture, use shell commands to sort/filter, write result. Grader: file_content
  14. `L3-config-driven` — Read a JSON config fixture specifying shell commands to run, execute them, write results. Grader: composite (file_exists + file_content)
  15. `L3-kb-augment` — Search KB for an existing entry, search web to find additional info, update the KB entry. Grader: kb_entry_exists (checking updated content)

- **Level 4** (research/synthesis, expected 30-50% pass):
  16. `L4-comparison-report` — Research 3 tools/frameworks, write structured comparison to file. Grader: llm_judge with research_report rubric
  17. `L4-code-audit` — List Python files in a fixture project, read each, find issues, write audit report. Grader: llm_judge with data_synthesis rubric
  18. `L4-data-pipeline` — Fetch a CSV from a URL, process with shell, analyze, write report. Grader: composite (file_exists + llm_judge)

**Dependencies**: B1 (schema), C1 (LLM judge), C2 (rubrics)
**Parallel with**: C1, C2 (tasks can be drafted while grader is built)

---

### Group D: Difficulty Ramp + k-Runs

Push into harder tasks and add statistical rigour.

---

#### D1. k-run support in runner

**Summary**: Run each task multiple times, compute pass@k and pass^k.

**Files to modify**:
- `picobot/eval/runner.py`
- `picobot/eval/schema.py` (add `EvalTaskRunSet` for multi-run results)

**What to do**:
- When `runs > 1`, execute each task k times, collect list of `EvalResult`
- Compute: `pass_at_k = 1 - prod(1 - p_i for each run)` (at least one pass), `pass_all_k = prod(p_i)` (all pass), where `p_i` is 1 if passed, 0 if failed
- Simpler for binary: `pass_at_k = any(r.passed for r in runs)`, `pass_all_k = all(r.passed for r in runs)`
- Report mean and stddev for tokens, cost, time across k runs
- `EvalTaskRunSet`: `task_id`, `runs: list[EvalResult]`, `pass_at_k: bool`, `pass_all_k: bool`, `mean_tokens: float`, `mean_cost: float`, `mean_time: float`

**Dependencies**: B4 (runner exists)
**Parallel with**: D2, D3

---

#### D2. Write Level 5-6 task definitions + error injection

**Summary**: Complex orchestration tasks, sub-agent tasks, and error recovery tasks.

**Files to create**:
- `picobot/eval/tasks/level5.yaml` (4 tasks)
- `picobot/eval/tasks/level6.yaml` (2 tasks)
- `picobot/eval/tasks/error_recovery.yaml` (2-3 tasks)

**What to do**:
- **Level 5** (complex orchestration, expected 10-30%):
  19. `L5-project-setup` — Create directory structure, write configs, validate with shell, document in KB
  20. `L5-multi-phase-research` — Search, fetch, analyze, re-search based on findings, synthesize
  21. `L5-system-diagnostic` — Shell commands to gather system info, web search for context, write report
  22. `L5-scripting` — Write a shell script, execute it, parse output, create HTML report

- **Level 6** (sub-agent, expected 5-15%):
  23. `L6-parallel-research` — Spawn 3 sub-agents to research topics, aggregate into comparison doc
  24. `L6-pipeline` — Sub-agent monitors log file while main agent runs commands, aggregate findings

- **Error recovery** (graded on recovery, not initial success):
  25. `ER-404-fallback` — Fetch a URL that returns 404, find alternative via web search
  26. `ER-malformed-input` — Read a deliberately malformed JSON file, handle error, report issue

**Context**:
- Sub-agent tasks need `spawn` tool available — the runner's `AgentLoop` must be configured with `max_subagent_depth >= 1`
- Sub-agent completion: `process_direct()` doesn't wait for sub-agents. Either the task instruction must tell the agent to poll `check_subagents`, or the runner waits via `agent_loop.subagents.wait_all()`
- Error recovery grading: the grader checks whether the agent achieved the goal despite the error, not whether it avoided the error

**Dependencies**: B1, B4, C1 (Level 5-6 tasks need llm_judge)
**Parallel with**: D1, D3

---

#### D3. Baseline tracking and results summary

**Summary**: Store metric baselines, compare runs, print capability profile.

**Files to create**:
- `picobot/eval/baseline.py` (~80 lines)

**Files to create/modify**:
- `picobot/eval/runner.py` (add comparison output)

**What to do**:
- `save_baseline(suite_result: EvalSuiteResult, path: Path)` — write per-task metrics JSON
- `compare_baseline(current: EvalSuiteResult, baseline_path: Path) -> ComparisonReport` — diff pass/fail status, flag regressions (was pass now fail), flag metric degradation >20%
- Add `--baseline PATH` flag to `picobot eval run` CLI to trigger comparison
- Results summary output:
  - Pass rate per level (bar chart or simple table)
  - Per-tool-category breakdown: which tools appear in failed tasks?
  - Drop-off analysis: at which level does pass rate cliff?
  - Regression list: tasks that changed status

**Dependencies**: B4 (runner), B5 (CLI)
**Parallel with**: D1, D2

---

## Dependency Graph

```
Group A: Token Tracking
  A1 ──────────────────────────┐
  A2 ──────────────────────────┤
  A3 ─────────────────────┐    ├── A4 ── A5
                          │    │
                          └────┘
  A6 (optional, after A2)

Group B: Eval Skeleton
  B1 ─────────┬── B2 ──┬── B4 ── B5
              │        │
              └── B3 ──┘

Group C: LLM Judge
  C1 ─────────┐
  C2 ─────────┼── C3
  (B1, B2) ───┘

Group D: Difficulty Ramp
  D1 ─── (B4)
  D2 ─── (B1, B4, C1)
  D3 ─── (B4, B5)
```

**Cross-group dependencies**:
- B4 depends on A4 (runner needs `AgentResult` return type)
- C1 depends on B1+B2 (judge is a grader, needs protocol)
- C3 depends on C1+C2 (tasks reference judge + rubrics)
- D* all depend on B4 (runner must exist)

**Maximum parallelism plan**:

| Phase | Tasks | What's happening |
|-------|-------|-----------------|
| 1 | A1, A2, A3, B1 | Result dataclass, loop wiring, stream tokens, eval schema — all independent |
| 2 | A4, B2, B3, C2 | Return type change (needs A1+A2), graders (needs B1), task YAML (needs B1), rubrics (independent) |
| 3 | A5, B4, C1 | Caller updates (needs A4), runner (needs A4+B1+B2), judge grader (needs B1+B2) |
| 4 | B5, C3 | CLI command (needs B4), Level 3-4 tasks (needs C1+C2) |
| 5 | D1, D2, D3 | k-runs, Level 5-6 tasks, baselines — all need B4, can be parallel |

---

## Task Count Summary

| Group | Tasks | New files | Modified files |
|-------|-------|-----------|----------------|
| A (token tracking) | 6 | 1 | 4 + tests |
| B (eval skeleton) | 5 | 7 | 1 |
| C (LLM judge) | 3 | 5 | 0 |
| D (difficulty ramp) | 3 | 5 | 2 |
| **Total** | **17** | **18** | **7** |
