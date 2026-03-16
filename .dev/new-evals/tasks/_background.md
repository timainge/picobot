# Eval System Background (shared across all task files)

## Project

Picobot — a research fork of HKUDS/nanobot focused on agent loop reliability.
Working directory: `/Users/tim/Projects/picobot`
Python tooling: `uv` (not pip). Venv at `.venv/`. Run commands with `uv run` or activate `.venv`.

## Your job

You are implementing and validating a single new eval task. Your deliverables:
1. Create or edit the appropriate YAML task file with the new task definition
2. Create any new rubric YAML files the task requires
3. Run the task with `picobot eval run --task <id>` until it passes
4. Fix any arena issues (bad grader config, broken setup, wrong path, regex error)
5. Do NOT modify the agent or its tools to make the eval pass — only fix eval definitions

**Only run the specific task you're implementing. Never run the full suite.**

## Eval system file map

```
picobot/eval/
  schema.py           # Pydantic models — EvalTask, GraderConfig, SetupStep
  runner.py           # EvalRunner: workspace setup, agent execution, grading
  graders/
    deterministic.py  # exact_match, contains, file_exists, file_content, kb_entry_exists, composite
    llm_judge.py      # LLM-as-judge grader using Claude Haiku
  rubrics/            # YAML rubric files for llm_judge graders
  tasks/
    level1.yaml       # L1 tasks
    level2.yaml       # L2 tasks
    level3.yaml       # L3 tasks
    level4.yaml       # L4 tasks
    level5.yaml       # L5 tasks
    level6.yaml       # L6 tasks
    error_recovery.yaml  # ER tasks (these use level: 3 in YAML)
```

## Task YAML structure

```yaml
tasks:
  - id: L1-example           # Unique across ALL yaml files. Convention: L{n}-slug or ER-slug.
    level: 1                 # 1-6. ER tasks use level: 3 regardless of filename.
    title: "Short title"
    instruction: "Prompt sent verbatim to the agent."
    tags: [tag1, tag2]
    timeout_seconds: 120     # Default 120. Use 300+ for web/subagent tasks.
    max_iterations: 200      # Default 200. Lower for simple tasks.
    setup:
      - type: write_file
        path: "data/input.txt"   # Relative to workspace root
        content: "content here"
      - type: exec
        command: "mkdir -p src"  # Runs in workspace cwd with shell=True
    grader:
      type: contains
      expected: "hello"
```

## Grader reference

| Type | When to use | Key fields |
|---|---|---|
| `exact_match` | Response must be exactly this string (case-insensitive, stripped) | `expected`, optional `tolerance` |
| `contains` | Response must contain this substring (case-insensitive) | `expected` |
| `file_exists` | A file must exist at path after task | `path` (relative to workspace) |
| `file_content` | File must contain substring or match regex | `path`, `expected` OR `pattern` (re.DOTALL) |
| `kb_entry_exists` | KB entry must exist with matching title/tags | `title`, `topic`, `tags` |
| `llm_judge` | Open-ended, qualitative evaluation | `rubric` (filename in rubrics/) |
| `composite` | Chain multiple graders | `graders: [...]`, `mode: all\|any` |

Notes:
- `file_content` with `expected` → substring check. With `pattern` → `re.search(pattern, content, re.DOTALL)`.
- `contains` checks agent's TEXT response, not workspace files. Use `file_content` to check files.
- `kb_entry_exists` searches the workspace KB (the temp dir), not `~/.picobot/`.
- LLM judge reads workspace files referenced in grader `path` fields automatically.

## Rubric YAML structure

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

Rubrics go in `picobot/eval/rubrics/`. Reference by filename: `rubric: "my_rubric.yaml"`.

## Workspace isolation

Each task runs in a fresh `tempfile.mkdtemp()` directory. The agent sees it as home.
- `instruction` must use bare relative paths like `data/foo.txt`, NOT `~/workspace/data/foo.txt`
- Setup `write_file` paths are relative to workspace root; parent dirs are auto-created
- Setup `exec` commands run with `shell=True`, cwd=workspace. No venv, no picobot — system tools only
- `restrict_to_workspace=True` — agent cannot read outside the temp dir
- `max_subagent_depth=1` — sub-agents of sub-agents are not supported

## How to run

```bash
# Run your specific task (ALWAYS use --task, never run full suite)
picobot eval run --task <your-task-id>

# Run 3 times to verify stability
picobot eval run --task <your-task-id> --runs 3

# List all tasks to confirm registration
picobot eval list
```

## Diagnosing failures: arena vs agent

**Arena failure signals (fix the eval definition):**
- `error` field is non-null → exception in runner/grader itself
- `elapsed_seconds` ≈ `timeout_seconds` → timeout too short
- `tool_calls: 0` on a complex task → instruction may not have reached agent
- grader says "file not found" but task didn't ask agent to create that file → `path` in grader is wrong
- grader says "pattern … fail" but file has correct content → regex is wrong
- grader says "judge error" → LLM judge crashed (bad rubric YAML, provider issue)
- LLM judge always fails despite reasonable response → rubric criteria too strict
- Setup exec failed silently → check if expected files exist before agent runs

**Agent failure signals (do not modify eval to paper over these):**
- `tool_calls` low for complex task → agent didn't explore
- Response shows hallucinated answer without tool use
- Agent wrote to wrong file path
- Agent stopped after partial completion
- File exists but content is wrong

**Debug workflow:**
1. Read `grader_output` first — it says exactly what failed
2. Read `response` to see what the agent said/did
3. If grader says file not found: is it grader path typo, or did agent write to wrong path?
4. If llm_judge failing: temporarily add a `contains` grader with a keyword to confirm agent produced content, then diagnose rubric separately
5. If timeout: increase `timeout_seconds` by 60s and rerun
6. If setup exec is suspected: add an exec step that writes a marker file, add `file_exists` grader for that marker

## Critical gotchas

1. **Task IDs are globally unique** across all YAML files
2. **ER tasks use `level: 3`** even in `error_recovery.yaml`
3. **`contains` checks text response**, not files — use `file_content` for files
4. **Setup exec has 30s timeout** and does NOT raise on failure
5. **New rubrics go in `picobot/eval/rubrics/`** — subdirectories not supported
6. **`file_content pattern` uses `re.DOTALL`** — `.` matches newlines
7. **Avoid platform-specific shell commands** — use portable tools (`python3`, `wc`, `sort`)
8. **`kb_entry_exists` uses substring match on title** — capitalization flexible
