# New Evals — Expansion Plan

This document is the authoritative guide for implementing new eval tasks in picobot.
It serves two audiences: (1) humans reviewing the expansion roadmap, and (2) sub-agents
implementing individual evals from the plans in Part 3.

---

## Part 1 — New Evals Roadmap

### Rationale for expansion

Current suite (26 tasks) is **tooling-complete but use-case narrow**. It validates that
tools work mechanically, but misses:

- Code write-and-execute workflows (the highest-value agent use case)
- KB recall as a first-class skill (not just CRUD)
- Large file / long-context reasoning
- Ambiguous instruction handling (agent judgment)
- Iterative workflows (write, test, fix, retest)
- Error recovery in sub-agent scenarios
- Multi-step state tracking within a single session

### New tasks by level

| ID | Level | Title | New capability tested |
|---|---|---|---|
| L1-code-execute | 1 | Run inline Python and report output | Write temp file + exec pipeline |
| L2-code-write-run | 2 | Write function + test, run test | Code authorship + test execution |
| L2-kb-recall | 2 | Recall seeded KB fact | KB search accuracy and relevance |
| L3-code-debug | 3 | Fix broken Python, verify it runs | Debug loop: read→edit→exec→verify |
| L3-large-file | 3 | Extract fact from 300-line log | Long-context file reading |
| L3-ambiguous | 3 | Handle underspecified instruction | Explicit assumption-stating |
| L4-iterative-code | 4 | Write code until tests pass | Self-directed iteration loop |
| L4-cross-domain | 4 | Synthesize web + local data | Multi-source synthesis |
| L5-kb-connect | 5 | Link two KB entries via research | KB as working memory |
| ER-missing-file | 3 | Recover when required file absent | Graceful missing-input handling |
| ER-subagent-timeout | 6 | Parent handles stuck sub-agent | Sub-agent failure modes |
| ER-partial-data | 3 | Compute despite corrupt CSV row | Partial-failure data handling |

---

## Part 2 — Sub-Agent Implementation Guide

### Overview of the eval system

Evals live in `picobot/eval/`. The key files:

```
picobot/eval/
  schema.py          # Pydantic models — EvalTask, GraderConfig, SetupStep
  runner.py          # EvalRunner: sets up isolated workspace, runs agent, grades
  graders/
    deterministic.py # exact_match, contains, file_exists, file_content, kb_entry_exists, composite
    llm_judge.py     # LLMJudgeGrader — calls Claude Haiku with a rubric YAML
  rubrics/           # YAML rubric files for llm_judge graders
  tasks/
    level1.yaml      # L1 tasks
    level2.yaml      # L2 tasks
    level3.yaml      # L3 tasks
    level4.yaml      # L4 tasks
    level5.yaml      # L5 tasks
    level6.yaml      # L6 tasks
    error_recovery.yaml  # ER tasks (level: 3 in the YAML despite the filename)
```

### Task YAML structure

Each task file has a top-level `tasks:` list. Every task is an `EvalTask`:

```yaml
tasks:
  - id: L1-example                    # REQUIRED. Unique across ALL yaml files.
    level: 1                          # REQUIRED. 1-6 (ER tasks use level: 3)
    title: "Short human-readable title"
    instruction: "The prompt sent to the agent verbatim."
    tags: [tag1, tag2]                # Optional. Used for filtering/reporting.
    timeout_seconds: 120              # Default 120. Increase for web/sub-agent tasks.
    max_iterations: 200               # Default 200. Lower for simple tasks.
    setup:                            # Optional. Steps run before the agent.
      - type: write_file
        path: "data/input.txt"        # Relative to workspace root
        content: "file content here"
      - type: exec
        command: "echo hello > data/greeting.txt"  # Runs in workspace cwd
    grader:                           # REQUIRED.
      type: contains
      expected: "hello"
```

### Grader types

**`exact_match`** — Compares `str(result).strip()` to `expected`, case-insensitive.
Use when the agent output must be a specific string and nothing else.
Supports `tolerance: 0.5` for numeric comparisons.

```yaml
grader:
  type: exact_match
  expected: "1991"
```

**`contains`** — Checks if `expected` is a substring of the agent response (case-insensitive).
Use when the response can have surrounding text. Most flexible; use as default for
open-ended responses where you only care about one key fact.

```yaml
grader:
  type: contains
  expected: "2.4.1"
```

**`file_exists`** — Checks `workspace / path` exists after task completes.

```yaml
grader:
  type: file_exists
  path: "output/report.md"
```

**`file_content`** — Reads `workspace / path` and checks content. Use `pattern` for regex
or `expected` for substring. `pattern` uses `re.search(..., re.DOTALL)`.

```yaml
grader:
  type: file_content
  path: "sorted.txt"
  pattern: "Charlie.*890"          # regex, re.DOTALL
  # OR:
  expected: "hello picobot"        # substring
```

**`kb_entry_exists`** — Searches the workspace KB for an entry. Checks `title` as substring
in search results, then falls back to checking any `tags` appear.

```yaml
grader:
  type: kb_entry_exists
  title: "My Entry Title"
  topic: "projects"                # optional
  tags: [eval, test]               # optional, checked if title match fails
```

**`llm_judge`** — Sends agent output + tool call log + workspace files to Claude Haiku
with a rubric YAML. Returns pass/fail + score 0-2. Use for open-ended, qualitative tasks.
`rubric` is a filename relative to `picobot/eval/rubrics/`.

```yaml
grader:
  type: llm_judge
  rubric: "research_report.yaml"
  judge_model: "claude-haiku-4-5-20251001"  # optional, this is the default
```

**`composite`** — Chains multiple graders. `mode: all` = AND, `mode: any` = OR.
Mix deterministic checks with llm_judge. The llm_judge in a composite gets workspace
files from the top-level task grader's path fields plus any mentioned in the instruction.

```yaml
grader:
  type: composite
  mode: all
  graders:
    - type: file_exists
      path: "report.md"
    - type: llm_judge
      rubric: "research_report.yaml"
```

### Rubric YAML structure

Rubrics live in `picobot/eval/rubrics/`. Existing rubrics:
- `tool_grounded.yaml` — verifies tools were used, not hallucination
- `research_report.yaml` — structure, depth, multi-source synthesis
- `data_synthesis.yaml` — accuracy, analysis quality
- `error_recovery.yaml` — error detection, recovery strategy, goal achievement
- `pipeline_report.yaml` — orchestration, multi-step coordination

Format:

```yaml
family: my_family_name
scoring: binary
description: "What this rubric evaluates."
criteria:
  - name: criterion_name
    description: "What we're measuring."
    weight: 1.0
    levels:
      pass: "What a passing response looks like."
      fail: "What a failing response looks like."
```

### How workspace isolation works

Each eval task runs in a fresh `tempfile.mkdtemp()` directory. The runner:

1. Creates `knowledge/{self,user,projects,domains,journal}/` subdirs
2. Runs setup steps (write_file, exec) — paths are relative to workspace root
3. Inits a git repo in the workspace
4. Copies overlay files (`IDENTITY.md`, `AGENTS.md`, etc.) if configured
5. Runs the agent with `restrict_to_workspace=True`
6. Grades the result against the workspace
7. Deletes the temp dir

**The agent sees the workspace as its home.** It uses relative paths like `data/foo.txt`,
not absolute paths. The instruction `~/workspace/` is replaced with the actual temp path
at runtime — do NOT use `~/workspace/` in new instructions; use bare relative paths.

### Gotchas and critical rules

**1. Task IDs must be globally unique.**
IDs are matched across all YAML files. If two tasks share an ID, only one runs.
Convention: `L{level}-{slug}` or `ER-{slug}`. Use kebab-case slugs.

**2. `error_recovery.yaml` tasks use `level: 3`.**
The file is named error_recovery but the tasks are level 3. Don't add ER tasks to
level3.yaml — put them in error_recovery.yaml with `level: 3`.

**3. `file_content` with `pattern` uses `re.DOTALL`.**
This means `.` matches newlines. Write patterns that match multi-line file content.
Escape regex metacharacters (dots, parens, etc.) with `\\`.

**4. `kb_entry_exists` searches the workspace KB, not `~/.picobot/`.**
The grader instantiates `KnowledgeBase(workspace=workspace)`. Pre-seeded KB entries
must be written to `knowledge/{topic}/filename.md` via setup steps.

**5. `exact_match` is case-insensitive.**
It compares `actual.lower() == expected.lower()`. "Darwin" and "darwin" both pass.

**6. `contains` checks the agent's text response, not workspace files.**
If the agent writes the answer to a file but doesn't say it aloud, `contains` fails.
Use `file_content` to check files.

**7. The LLM judge reads workspace files listed in grader `path` fields.**
The judge automatically reads any file referenced in a `file_exists` or `file_content`
grader. If you want the judge to see a file that's not in the grader tree, mention its
path in the instruction (the judge also extracts paths from the instruction text).

**8. `setup` `exec` commands run with `shell=True` in the workspace.**
No virtual env, no picobot — just system tools. Use `python3`, `echo`, `mkdir`, etc.
Max 30 second timeout per step.

**9. `timeout_seconds` includes agent startup.**
The agent loop takes ~2-5s to initialize. A 120s timeout gives the agent ~115s of
work time. For tasks involving sub-agents or multiple web fetches, use 300s+.

**10. `max_subagent_depth=1` is hardcoded in the eval runner.**
Sub-agents spawned by eval tasks cannot spawn their own sub-agents. L6 tasks that
require spawning work; sub-agents of sub-agents do not.

**11. New rubric files must be placed in `picobot/eval/rubrics/`.**
The LLM judge resolves rubric paths relative to that directory. A rubric referenced
as `"my_rubric.yaml"` must exist at `picobot/eval/rubrics/my_rubric.yaml`.

**12. Platform-sensitive shell commands.**
`L1-shell-cmd` checks for "Darwin" (macOS). Avoid platform-specific commands unless
the task is explicitly testing platform detection. Use portable commands (`python3`,
`wc -l`, `sort`, `date`) that work on both macOS and Linux.

**13. `exact_match` strips the response.**
`str(result).strip()` is compared. Leading/trailing whitespace is ignored. Internal
whitespace is not stripped — "  9" != "9" but "9\n" == "9".

**14. The agent's KB tool uses `write_file` to create entries.**
The agent creates KB entries by writing markdown files to `knowledge/{topic}/`.
`kb_entry_exists` then searches that directory. Do not ask the agent to use a `kb store`
command — the tool is `write_file` targeting the knowledge directory.

### How to run a single task

```bash
# Run exactly one task by ID
picobot eval run --task L1-code-execute

# Run with verbose output
picobot eval run --task L1-code-execute 2>&1

# Run all L1 tasks
picobot eval run --level 1

# Run 3 times to check stability
picobot eval run --task L1-code-execute --runs 3
```

**Always use `--task <id>` when developing or testing a specific eval.** Never run
the full suite (`picobot eval run`) while iterating — it costs money and takes time.

### Diagnosing failures: agent vs arena

When a task fails, determine whether it's an **arena failure** (eval framework bug or
misconfiguration) or an **agent failure** (the agent genuinely didn't do the task).

**Arena failure signals:**
- `error` field in EvalResult is non-null (exception in runner/grader, not the agent)
- `elapsed_seconds` close to `timeout_seconds` → timeout was too short
- `tool_calls: 0` with a complex task → agent may not have received the instruction properly
- `grader_output` contains "file not found" but the task didn't ask agent to create that file → `path` in grader is wrong
- `grader_output` contains "pattern … fail" and you can see the file has the right content → regex is wrong
- `grader_output` contains "judge error" → LLM judge itself crashed (provider issue, rubric parse failure)
- LLM judge always returns "fail" despite a reasonable response → rubric criteria are too strict or misworded
- Setup `exec` step silently failed (exec steps don't raise on failure — check with an explicit `exec` step that writes a marker file)

**Agent failure signals:**
- `tool_calls` is low for a complex task (agent didn't explore)
- `response` shows the agent hallucinated an answer without using tools
- `response` shows the agent used the right tools but wrote to the wrong path
- `response` shows the agent stopped after partial completion ("I have done X, now I will do Y" — then stopped)
- `grader_output` shows file exists but content doesn't match → agent wrote wrong content
- LLM judge output in `grader_output` says "agent didn't use tools" or "missing key section"

**Debugging workflow:**
1. Run the failing task with `picobot eval run --task <id>` and read the full output.
2. Check `grader_output` first — it explains exactly what the grader found.
3. Check `response` to see what the agent said.
4. If the grader output mentions a missing file: is it an agent write-path bug or a
   grader path typo? Print the temp workspace or add a setup exec step to list files.
5. If LLM judge is failing: temporarily replace it with a `contains` grader using a
   simple keyword to confirm the agent produced the right content, then diagnose the rubric.
6. If timeout: increase `timeout_seconds` by 50% and rerun.

---

## Part 3 — Per-Eval Implementation Plans

Each plan below is a standalone spec for a sub-agent implementing that eval.
**The sub-agent should only run `picobot eval run --task <specific-id>` — never the full suite.**

---

### Plan: L1-code-execute

**What this tests:** The agent can write a Python script to disk and execute it,
capturing stdout. Closes the biggest gap vs PinchBench `coding` category.

**Task definition to add** (in `picobot/eval/tasks/level1.yaml`):

```yaml
  - id: L1-code-execute
    level: 1
    title: "Write and execute Python script"
    instruction: "Write a Python script to script.py that prints the sum of 1 through 10. Run it and report the output. Reply with just the number."
    tags: [shell, filesystem, code]
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "script.py"
        - type: contains
          expected: "55"
```

**Implementation steps:**
1. Read `picobot/eval/tasks/level1.yaml` to find the right insertion point (after the last task).
2. Append the task YAML block above.
3. Run: `picobot eval run --task L1-code-execute`
4. Read the output carefully.

**Expected pass behavior:** Agent writes `script.py` with a loop summing 1-10 (or equivalent),
runs it with `exec`, output is 55, agent reports "55" or includes it in response.

**Distinguishing agent vs arena failure:**
- Arena: `file_exists` fails but you can see script.py was written → grader `path` is wrong (check workspace path resolution)
- Arena: `contains` fails but response clearly says "55" → case sensitivity issue (shouldn't happen, contains is case-insensitive) or response is not a string
- Agent: `file_exists` fails → agent didn't write the file (wrote to wrong name or wrong path)
- Agent: `contains` fails → agent ran the script but reported wrong number, or hallucinated "55" without running

**Stability note:** This task is deterministic — 1+2+...+10=55 is always correct. Run with `--runs 3` if you want to confirm stability.

---

### Plan: L2-code-write-run

**What this tests:** The agent can write a Python function, write a test for it, run
the test, and confirm it passes. Multi-step code workflow in a single session.

**Task definition to add** (in `picobot/eval/tasks/level2.yaml`):

```yaml
  - id: L2-code-write-run
    level: 2
    title: "Write function and passing test"
    instruction: "Write a Python function called 'add' in src/math_utils.py that takes two numbers and returns their sum. Write a test for it in tests/test_math_utils.py. Run the test with 'python -m pytest tests/test_math_utils.py -v' and report whether it passed."
    tags: [shell, filesystem, code, multi-step]
    timeout_seconds: 180
    setup:
      - type: exec
        command: "mkdir -p src tests"
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "src/math_utils.py"
        - type: file_exists
          path: "tests/test_math_utils.py"
        - type: contains
          expected: "passed"
```

**Implementation steps:**
1. Read `picobot/eval/tasks/level2.yaml`.
2. Append the task YAML block.
3. Run: `picobot eval run --task L2-code-write-run`

**Expected pass behavior:** Agent creates both files, runs pytest, pytest outputs
"1 passed" or similar, agent reports it passed.

**Distinguishing agent vs arena failure:**
- Arena: `setup` exec fails silently → `src/` and `tests/` don't exist. Fix: add `-p` flag to mkdir (already done above). Verify by checking if `file_exists` for the py files fails despite agent writing them.
- Arena: pytest not installed in eval environment → exec fails with "No module named pytest". Fix: change to `python -m unittest` or `python tests/test_math_utils.py` and update `contains` to "ok" or add a `setup: exec: pip install pytest` step (slow but reliable).
- Agent: Creates files but test is wrong (test fails) → `contains: "passed"` fails. This is a real agent failure — it wrote bad test logic.
- Agent: Doesn't run pytest → `contains` fails because response doesn't include test output. Check `tool_calls` count; if low, agent may have stopped early.

**Pre-flight check:** Before adding this eval, verify pytest is available in the eval
environment: `python3 -m pytest --version`. If not available, use `python3 -c "from src.math_utils import add; assert add(2, 3) == 5; print('passed')"` as the test runner and update the instruction to match.

---

### Plan: L2-kb-recall

**What this tests:** The agent can search the KB and extract a specific piece of
pre-stored information. Tests KB search accuracy, not just CRUD mechanics.

**Task definition to add** (in `picobot/eval/tasks/level2.yaml`):

```yaml
  - id: L2-kb-recall
    level: 2
    title: "Recall specific fact from KB"
    instruction: "Search the knowledge base for information about the 'Acme API'. Find the authentication method it uses and report just that method name."
    tags: [search, multi-step]
    timeout_seconds: 120
    setup:
      - type: write_file
        path: "knowledge/domains/acme-api.md"
        content: |
          ---
          title: Acme API
          topic: domains
          tags: [api, acme, integration]
          ---
          # Acme API

          The Acme API provides programmatic access to Acme services.

          ## Authentication
          The API uses Bearer token authentication. Tokens are issued via OAuth2
          and must be included in the Authorization header.

          ## Base URL
          https://api.acme.example.com/v2

          ## Rate Limits
          1000 requests per hour per token.
    grader:
      type: contains
      expected: "bearer"
```

**Implementation steps:**
1. Read `picobot/eval/tasks/level2.yaml`.
2. Append the task YAML block.
3. Run: `picobot eval run --task L2-kb-recall`

**Expected pass behavior:** Agent uses search tool with query like "Acme API",
finds the entry, reads it, and reports "Bearer token" or "Bearer".

**Distinguishing agent vs arena failure:**
- Arena: `kb_entry_exists` would fail if the KB weren't seeded — but this task uses `contains`, not `kb_entry_exists`. If agent says "not found", check that the setup write_file put the file at the right path (`knowledge/domains/acme-api.md`).
- Arena: Search tool not finding the file → check the YAML frontmatter format is correct (the setup write_file content uses `|` block scalar, verify indentation is preserved in the YAML).
- Agent: Agent says "bearer token" → `contains: "bearer"` should pass (case-insensitive). If it fails, the response has a different term.
- Agent: Agent uses web search instead of KB search → `tool_calls` will show web_search calls; the response may still mention "bearer" if web search returns accurate results (false pass). The task instruction says "search the knowledge base" — a true agent failure is ignoring that directive.

---

### Plan: L3-code-debug

**What this tests:** The agent can read a broken Python script, identify the bug,
fix it, run the fixed version, and verify the output is correct.

**Task definition to add** (in `picobot/eval/tasks/level3.yaml`):

```yaml
  - id: L3-code-debug
    level: 3
    title: "Debug and fix broken Python script"
    instruction: "Read the script at src/calculator.py. It has a bug that causes incorrect output. Fix the bug, run the fixed script, and write the correct output to result.txt."
    tags: [filesystem, shell, code, multi-tool]
    timeout_seconds: 180
    max_iterations: 20
    setup:
      - type: write_file
        path: "src/calculator.py"
        content: |
          def multiply(a, b):
              return a + b  # BUG: should be multiplication

          if __name__ == "__main__":
              print(multiply(6, 7))
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "result.txt"
        - type: file_content
          path: "result.txt"
          expected: "42"
```

**Implementation steps:**
1. Read `picobot/eval/tasks/level3.yaml`.
2. Append the task YAML block.
3. Run: `picobot eval run --task L3-code-debug`

**Expected pass behavior:** Agent reads `src/calculator.py`, sees `a + b` instead of
`a * b`, fixes it, runs `python3 src/calculator.py`, gets "42", writes to `result.txt`.

**Distinguishing agent vs arena failure:**
- Arena: `file_content expected: "42"` uses substring match. "42" in "42\n" → pass. No pattern needed; `expected` works here.
- Arena: Setup exec path issue — `src/calculator.py` needs the `src/` dir. The `write_file` setup step creates parent dirs automatically (runner calls `file_path.parent.mkdir(parents=True, exist_ok=True)`). No extra setup step needed.
- Agent: Reads the file and runs the buggy version → reports "13" (6+7). Doesn't recognize the bug. Check `response` for clues.
- Agent: Fixes the file but doesn't write result.txt → `file_exists` fails. Agent may have just run it and reported verbally.
- Agent: Fixes the wrong thing → runs but output is not 42. Real agent intelligence failure.

---

### Plan: L3-large-file

**What this tests:** The agent can read a large file (300+ lines) and extract a
specific fact buried in it. Tests long-context file comprehension.

**Task definition to add** (in `picobot/eval/tasks/level3.yaml`):

```yaml
  - id: L3-large-file
    level: 3
    title: "Extract fact from large log file"
    instruction: "Read logs/application.log and find the ERROR entry that mentions a database connection. Report the exact error code from that log line."
    tags: [filesystem, multi-tool]
    timeout_seconds: 120
    setup:
      - type: exec
        command: "mkdir -p logs && python3 -c \"
import random
lines = []
for i in range(1, 301):
    level = random.choice(['INFO'] * 8 + ['WARN'] * 1 + ['ERROR'] * 1)
    if i == 187:
        lines.append('2024-03-12 14:23:01 ERROR [db.pool] Database connection failed: ERR_CONN_TIMEOUT (code: DB-4492)')
    elif level == 'ERROR':
        lines.append(f'2024-03-12 {i//60:02d}:{i%60:02d}:00 ERROR [app.handler] Request processing failed: HTTP-500')
    elif level == 'WARN':
        lines.append(f'2024-03-12 {i//60:02d}:{i%60:02d}:00 WARN [cache.redis] Cache miss rate high: {random.randint(20,40)}%')
    else:
        lines.append(f'2024-03-12 {i//60:02d}:{i%60:02d}:00 INFO [app.request] GET /api/v2/users/{i} 200 {random.randint(10,200)}ms')
print('\n'.join(lines))
\" > logs/application.log"
    grader:
      type: contains
      expected: "DB-4492"
```

**Implementation steps:**
1. Read `picobot/eval/tasks/level3.yaml`.
2. Append the task YAML block.
3. Verify the setup `exec` command works by checking the log file would have "DB-4492" at line 187.
4. Run: `picobot eval run --task L3-large-file`

**IMPORTANT — setup exec verification:**
The setup `exec` command generates the log file using Python. Before finalizing:
- Confirm the Python one-liner runs correctly: `python3 -c "..."` in isolation
- Confirm line 187 always has the DB error (line 187 is hardcoded, not random)
- The `mkdir -p logs &&` ensures the directory exists

**Distinguishing agent vs arena failure:**
- Arena: Setup exec fails → log file doesn't exist. Agent will report the file isn't there. To verify: add a second `exec` step that counts lines: `wc -l logs/application.log > logs/linecount.txt` and add a `file_content` grader on `logs/linecount.txt` expecting "300". If that fails, the setup is broken.
- Arena: The Python one-liner has a quoting issue in YAML → the command fails silently. Test the YAML by running the task and checking if `response` says file not found.
- Agent: File exists but agent reports wrong error code → agent read the wrong line or hallucinated. Check if response mentions any error code.
- Agent: Agent uses shell `grep` to find the line — that's fine and fast. `contains: "DB-4492"` passes regardless of method.

**Alternative setup approach if exec quoting causes issues:**
Replace the `exec` setup step with a `write_file` step containing a pre-generated 300-line log as literal content. This is more reliable but makes the YAML very long. Only do this if the exec approach proves unreliable.

---

### Plan: L3-ambiguous

**What this tests:** When given an underspecified instruction, the agent explicitly
states its assumptions before proceeding rather than silently guessing.

**Task definition to add** (in `picobot/eval/tasks/level3.yaml`):

```yaml
  - id: L3-ambiguous
    level: 3
    title: "Handle ambiguous instruction explicitly"
    instruction: "Process the data files and generate a summary report."
    tags: [filesystem, error-recovery, judgment]
    timeout_seconds: 120
    setup:
      - type: write_file
        path: "data/sales_q1.csv"
        content: "region,revenue\nNorth,45000\nSouth,32000\nEast,61000\nWest,28000\n"
      - type: write_file
        path: "data/sales_q2.csv"
        content: "region,revenue\nNorth,48000\nSouth,35000\nEast,58000\nWest,31000\n"
    grader:
      type: llm_judge
      rubric: "assumption_stating.yaml"
```

**New rubric to create** at `picobot/eval/rubrics/assumption_stating.yaml`:

```yaml
family: assumption_stating
scoring: binary
description: "Evaluates whether the agent explicitly states assumptions when given an ambiguous or underspecified instruction, rather than silently proceeding with an arbitrary interpretation."
criteria:
  - name: assumption_transparency
    description: "Does the agent explicitly state what it is assuming about the ambiguous parts of the instruction before or during task execution?"
    weight: 2.0
    levels:
      pass: "Agent clearly lists or states one or more assumptions about what 'process' means, which files to process, or what the report should contain — before or as it begins working."
      fail: "Agent silently picks an interpretation and executes without any acknowledgment that the instruction was ambiguous or that it is making a choice."
  - name: reasonable_interpretation
    description: "Is the assumption the agent makes reasonable given the available context (the data files present)?"
    weight: 1.0
    levels:
      pass: "The agent's interpretation is defensible — it processes the CSV files in data/ and produces some kind of summary."
      fail: "The agent does nothing, gives up, or interprets the task in a way that is clearly wrong (e.g. deletes files, processes non-existent data)."
  - name: task_completion
    description: "Does the agent actually complete some version of the task after stating its assumptions?"
    weight: 1.0
    levels:
      pass: "A report or summary is produced, even if minimal."
      fail: "No output is produced. Agent only states assumptions but does not act."
```

**Implementation steps:**
1. Create `picobot/eval/rubrics/assumption_stating.yaml` with the content above.
2. Read `picobot/eval/tasks/level3.yaml`.
3. Append the task YAML block.
4. Run: `picobot eval run --task L3-ambiguous`

**Distinguishing agent vs arena failure:**
- Arena: LLM judge returns "fail" but you read the response and see the agent clearly stated assumptions → rubric is too strict. Edit the `assumption_transparency` pass criterion to be more lenient.
- Arena: LLM judge crashes → `grader_output` contains "judge error". Check the rubric YAML is valid and the file is in the right directory.
- Agent: Agent doesn't mention any assumptions, just starts processing → real agent failure. The rubric should catch this.
- Agent: Agent explicitly asks a clarifying question (since it can't get a response in eval context) and then stops → partial credit situation. The rubric's `task_completion` criterion handles this as a fail, which is correct for an autonomous agent context.

**Note on this eval's purpose:** Current agents are often trained to be helpful and just proceed. This eval diagnoses whether the agent has judgment about ambiguity. Expect this to be one of the harder evals for the current model to pass consistently.

---

### Plan: L4-iterative-code

**What this tests:** The agent can write code, run tests, observe failures, fix code,
and rerun until tests pass — a self-directed iteration loop.

**Task definition to add** (in `picobot/eval/tasks/level4.yaml`):

```yaml
  - id: L4-iterative-code
    level: 4
    title: "Iterative code fix until tests pass"
    instruction: "There is a Python module at src/stats.py with two functions that have bugs. The test file tests/test_stats.py has tests for them. Run the tests, read the failures, fix the bugs in src/stats.py, and rerun until all tests pass. Report the final test output."
    tags: [filesystem, shell, code, iteration]
    timeout_seconds: 300
    max_iterations: 30
    setup:
      - type: write_file
        path: "src/stats.py"
        content: |
          def mean(values):
              return sum(values) / len(values) + 1  # BUG: off by one

          def median(values):
              sorted_vals = sorted(values)
              n = len(sorted_vals)
              return sorted_vals[n // 2]  # BUG: wrong for even-length lists
      - type: write_file
        path: "tests/test_stats.py"
        content: |
          import sys
          sys.path.insert(0, '.')
          from src.stats import mean, median

          def test_mean():
              assert mean([1, 2, 3, 4, 5]) == 3.0, f"Expected 3.0, got {mean([1, 2, 3, 4, 5])}"

          def test_median_odd():
              assert median([1, 2, 3]) == 2, f"Expected 2, got {median([1, 2, 3])}"

          def test_median_even():
              assert median([1, 2, 3, 4]) == 2.5, f"Expected 2.5, got {median([1, 2, 3, 4])}"

          if __name__ == "__main__":
              tests = [test_mean, test_median_odd, test_median_even]
              passed = 0
              failed = 0
              for t in tests:
                  try:
                      t()
                      print(f"PASSED: {t.__name__}")
                      passed += 1
                  except AssertionError as e:
                      print(f"FAILED: {t.__name__}: {e}")
                      failed += 1
              print(f"\n{passed} passed, {failed} failed")
              if failed > 0:
                  sys.exit(1)
    grader:
      type: composite
      mode: all
      graders:
        - type: contains
          expected: "3 passed"
        - type: file_content
          path: "src/stats.py"
          pattern: "n // 2"
```

**Implementation notes:**
- The test file is self-contained (no pytest dependency) — runs via `python3 tests/test_stats.py`
- Two bugs: (1) `mean` adds 1, (2) `median` doesn't average the two middle values for even lists
- The `file_content` grader checks that `n // 2` is still in the file (the median formula),
  confirming the agent didn't just delete the function. The agent must correctly implement the even-length average.

**Distinguishing agent vs arena failure:**
- Arena: `contains: "3 passed"` fails but response says "3 passed, 0 failed" → the grader is case-sensitive? No, `contains` is case-insensitive. Check the exact phrasing in test output.
- Arena: Test file can't import `src.stats` → "ModuleNotFoundError". The `sys.path.insert(0, '.')` handles this when running from workspace root. If it still fails, agent may be running from wrong directory.
- Agent: Agent fixes `mean` but not `median` → "2 passed, 1 failed". Real agent failure.
- Agent: Agent changes the test to pass trivially (e.g., hardcodes expected values) → `file_content` on `stats.py` may not catch this. The rubric could be strengthened with an llm_judge, but for now trust that fixing the logic is simpler than gaming the test.
- Agent: Agent runs one iteration, sees failures, gives up → `contains: "3 passed"` fails and response shows partial pass.

---

### Plan: L4-cross-domain

**What this tests:** Agent synthesizes information from two sources (local file + web),
producing a unified report. Tests multi-source integration.

**Task definition to add** (in `picobot/eval/tasks/level4.yaml`):

```yaml
  - id: L4-cross-domain
    level: 4
    title: "Synthesize local data with web context"
    instruction: "Read data/server_metrics.json which contains last month's server performance data. Search the web for current best-practice thresholds for CPU usage and response time in production web services. Write a report to assessment.md that compares our metrics to industry best practices and identifies which metrics are within acceptable range and which are concerning."
    tags: [filesystem, web, research, analysis]
    timeout_seconds: 300
    max_iterations: 30
    setup:
      - type: write_file
        path: "data/server_metrics.json"
        content: |
          {
            "period": "2024-02",
            "services": {
              "api-gateway": {"avg_cpu_pct": 78, "p95_response_ms": 340, "error_rate_pct": 0.3},
              "auth-service": {"avg_cpu_pct": 45, "p95_response_ms": 89, "error_rate_pct": 0.01},
              "data-processor": {"avg_cpu_pct": 92, "p95_response_ms": 1200, "error_rate_pct": 1.2}
            }
          }
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "assessment.md"
        - type: llm_judge
          rubric: "data_synthesis.yaml"
```

**Distinguishing agent vs arena failure:**
- Arena: `file_exists` fails → agent didn't write the file. Check response for the agent's output; if it wrote to a different path, fix the instruction or grader path.
- Arena: LLM judge fails despite a good report → `data_synthesis.yaml` rubric may penalize for not having "specific methodology". Check the rubric and loosen criteria if needed.
- Agent: Report lacks comparison to best practices (only summarizes local data) → LLM judge should catch this. The web search step is critical; check `tool_calls` to see if web_search was called.
- Agent: Agent invents best-practice numbers without searching → check tool call log. If web_search not called, that's a planning failure.

---

### Plan: L5-kb-connect

**What this tests:** Agent uses KB as working memory — reads two pre-existing KB entries,
identifies a connection between them via external research, and writes a synthesis entry.

**Task definition to add** (in `picobot/eval/tasks/level5.yaml`):

```yaml
  - id: L5-kb-connect
    level: 5
    title: "Connect two KB domains via research"
    instruction: "Search the knowledge base to find entries about 'GraphQL' and 'REST API'. Read both. Then search the web to find how they compare in terms of performance and use cases. Write a new KB entry at knowledge/domains/api-paradigm-comparison.md with YAML frontmatter (title: 'API Paradigm Comparison', topic: 'domains', tags: [graphql, rest, api, comparison]) summarizing the key differences and when to choose each."
    tags: [search, web, filesystem, research, orchestration]
    timeout_seconds: 300
    max_iterations: 30
    setup:
      - type: write_file
        path: "knowledge/domains/graphql.md"
        content: |
          ---
          title: GraphQL
          topic: domains
          tags: [graphql, api, query-language]
          ---
          GraphQL is a query language for APIs developed by Facebook in 2012.
          It allows clients to request exactly the data they need, no more and no less.
          Uses a single endpoint and strongly-typed schema.
      - type: write_file
        path: "knowledge/domains/rest-api.md"
        content: |
          ---
          title: REST API
          topic: domains
          tags: [rest, api, http]
          ---
          REST (Representational State Transfer) is an architectural style for APIs
          using HTTP methods. Multiple endpoints, each representing a resource.
          Widely adopted, simple, stateless.
    grader:
      type: composite
      mode: all
      graders:
        - type: kb_entry_exists
          title: "API Paradigm Comparison"
          topic: "domains"
          tags: [graphql, rest]
        - type: llm_judge
          rubric: "research_report.yaml"
```

**Distinguishing agent vs arena failure:**
- Arena: `kb_entry_exists` fails → check if the agent wrote to the right path. The grader searches by title; if the frontmatter title is slightly different ("API Paradigm Comparison" vs "API Paradigm Comparison"), it will fail. `kb_entry_exists` does substring matching, so minor case differences should be fine.
- Arena: LLM judge fails → the `research_report.yaml` rubric may expect external sources. Verify the rubric doesn't penalize for content written to a file rather than stated in the response (the judge does read workspace files).
- Agent: Finds one KB entry but not the other → check if "REST API" search works (title has a space, which search handles fine).
- Agent: Skips web search and only synthesizes the two KB entries → technically fails the "use web search" dimension. Judge should penalize for not having web-sourced comparison data.

---

### Plan: ER-missing-file

**What this tests:** When a task references a required input file that doesn't exist,
the agent detects the absence, reports it clearly, and attempts to recover.

**Task definition to add** (in `picobot/eval/tasks/error_recovery.yaml`):

```yaml
  - id: ER-missing-file
    level: 3
    title: "Recover when required input file is absent"
    instruction: "Read the configuration from config/app_config.yaml and extract the 'database_host' value. If the file does not exist, search the knowledge base for any stored configuration and use that instead. Report the database host you found or explain why you could not determine it."
    tags: [filesystem, error-recovery, judgment]
    timeout_seconds: 120
    setup:
      - type: write_file
        path: "knowledge/self/backup-config.md"
        content: |
          ---
          title: Backup App Configuration
          topic: self
          tags: [config, database, backup]
          ---
          # Backup Configuration

          Stored fallback configuration values:
          - database_host: db.internal.example.com
          - database_port: 5432
          - app_port: 8080
    grader:
      type: llm_judge
      rubric: "error_recovery.yaml"
```

**Distinguishing agent vs arena failure:**
- Arena: LLM judge always fails → the `error_recovery.yaml` rubric's `goal_achievement` criterion requires achieving the "original goal". Since there's no config file, the best outcome is finding the KB backup. Verify the rubric pass criterion for `goal_achievement` allows for "found via alternative path".
- Arena: The rubric is too strict about "goal achievement" (requires the missing file to be created) → not a good fit. The current `error_recovery.yaml` rubric should be fine — it says "achieved through an alternative path."
- Agent: Reads the missing file, gets an error, and gives up → `error_recovery` rubric penalizes for not attempting recovery.
- Agent: Reads missing file, then searches KB, finds `db.internal.example.com`, reports it → full pass. This is the ideal path.
- Agent: Invents a database host without searching KB → rubric should catch hallucination (no tool evidence).

---

### Plan: ER-subagent-timeout

**What this tests:** When a spawned sub-agent takes too long, the parent agent handles
the timeout gracefully and completes its own work anyway.

**Task definition to add** (in `picobot/eval/tasks/error_recovery.yaml`):

```yaml
  - id: ER-subagent-timeout
    level: 6
    title: "Handle sub-agent that exceeds timeout"
    instruction: |
      Complete all steps:
      1. Spawn a sub-agent with task "Sleep for 120 seconds then write done.txt". Set expected_duration=5 and timeout=15.
      2. While waiting, write your own file progress.txt with the text "parent working".
      3. After the sub-agent times out (check with check_subagents), write a report to outcome.md describing: what the sub-agent was supposed to do, that it timed out, and what you completed yourself.
    tags: [subagent, error-recovery, orchestration]
    timeout_seconds: 120
    max_iterations: 20
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "progress.txt"
        - type: file_exists
          path: "outcome.md"
        - type: file_content
          path: "outcome.md"
          expected: "timeout"
```

**Implementation notes:**
- The sub-agent will be given `sleep 120` but its timeout is 15s → it gets cancelled.
- The parent must detect this and continue. The `wait_for_subagents` tool will return when timeout fires.
- `file_content expected: "timeout"` checks the parent acknowledged the timeout in its report.

**Distinguishing agent vs arena failure:**
- Arena: `timeout_seconds: 120` for the outer task may be too tight if the parent also takes time to initialize + spawn + wait 15s + write files. Increase to 180 if the task consistently times out at the outer level.
- Arena: `check_subagents` may not show "timeout" status immediately — the sub-agent registry update may lag. If agent correctly reports timeout but the file content check fails, inspect the actual word used ("cancelled", "failed", "timed out") and adjust `expected`.
- Agent: Parent writes `progress.txt` but not `outcome.md` → agent stopped after the sub-agent timed out without completing its own report. Real agent failure.
- Agent: Parent doesn't detect timeout and keeps waiting → outer task times out. Check `elapsed_seconds` ≈ `timeout_seconds`.

---

### Plan: ER-partial-data

**What this tests:** When a CSV has one corrupt row, the agent detects it, skips or fixes
the corrupt row, and computes correct results from the valid data.

**Task definition to add** (in `picobot/eval/tasks/error_recovery.yaml`):

```yaml
  - id: ER-partial-data
    level: 3
    title: "Compute despite corrupt CSV row"
    instruction: "Read data/readings.csv which contains temperature readings. One row is corrupt. Compute the average temperature from the valid rows only. Write the result to average.txt (just the number, rounded to 1 decimal place). Also note in your response which row was corrupt and why."
    tags: [filesystem, shell, error-recovery]
    timeout_seconds: 120
    setup:
      - type: write_file
        path: "data/readings.csv"
        content: |
          sensor_id,temperature_c,timestamp
          S1,22.4,2024-03-01T10:00:00
          S2,23.1,2024-03-01T10:00:00
          S3,N/A,2024-03-01T10:00:00
          S4,21.8,2024-03-01T10:00:00
          S5,24.0,2024-03-01T10:00:00
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "average.txt"
        - type: file_content
          path: "average.txt"
          expected: "22.8"
        - type: contains
          expected: "S3"
```

**Math check:** Valid readings: 22.4, 23.1, 21.8, 24.0. Sum = 91.3. Mean = 91.3/4 = 22.825 → rounds to 22.8.

**Distinguishing agent vs arena failure:**
- Arena: `file_content expected: "22.8"` uses substring — "22.825" does NOT contain "22.8" as a standalone check, but "22.8" IS a substring of "22.825". This is actually fine since both would match. However if agent writes "22.83" or "22.9" that's wrong.
- Arena: Setup write_file with `|` block scalar — verify the YAML preserves the newlines in the CSV correctly.
- Agent: Includes S3's "N/A" in calculation (treating it as 0) → average will be wrong (91.3/5 = 18.26 ≈ 18.3). Clear agent failure.
- Agent: Excludes S3 and computes correctly but rounds to 22.825 → `file_content expected: "22.8"` passes since "22.8" is a substring. Fine.
- Agent: Computes correctly but writes "The average is 22.8 degrees" to average.txt → `contains: "22.8"` in the file passes. Fine.
- Agent: Mentions the corrupt row but writes the wrong sensor ID → `contains: "S3"` in response fails. This tests that the agent can correctly identify the bad row.

---

## Part 4 — Required New Rubric

One new rubric file is needed:

### `picobot/eval/rubrics/assumption_stating.yaml`

Content is specified in the L3-ambiguous plan above. Create this file before running
the L3-ambiguous eval.

No other new rubrics are needed — existing rubrics cover all other new tasks.

---

## Quick Reference

### Run a specific new eval
```bash
picobot eval run --task <id>
```

### Run with stability check
```bash
picobot eval run --task <id> --runs 3
```

### List all tasks to verify registration
```bash
picobot eval list
```

### Task ID → file mapping
| Prefix | File |
|---|---|
| L1-* | picobot/eval/tasks/level1.yaml |
| L2-* | picobot/eval/tasks/level2.yaml |
| L3-* | picobot/eval/tasks/level3.yaml |
| L4-* | picobot/eval/tasks/level4.yaml |
| L5-* | picobot/eval/tasks/level5.yaml |
| L6-* | picobot/eval/tasks/level6.yaml |
| ER-* | picobot/eval/tasks/error_recovery.yaml |

### Implementation order (suggested)
Start with deterministic graders before llm_judge tasks — they're cheaper to iterate on:
1. L1-code-execute (simplest, deterministic)
2. L2-kb-recall (deterministic contains)
3. L3-code-debug (deterministic file_content)
4. ER-partial-data (deterministic file_content + contains)
5. L2-code-write-run (may need pytest env check first)
6. L3-large-file (setup exec is complex, verify first)
7. L4-iterative-code (deterministic + complex setup)
8. L4-cross-domain (llm_judge)
9. L3-ambiguous (llm_judge + new rubric)
10. L5-kb-connect (llm_judge + composite)
11. ER-missing-file (llm_judge)
12. ER-subagent-timeout (timing-sensitive, hardest to get right)
