# Task: Implement and validate eval L1-code-execute

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L1-code-execute` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level1.yaml` before editing it

---

## What this eval tests

The agent can write a Python script to disk and execute it, capturing stdout.
This closes the biggest gap vs PinchBench `coding` category and industry benchmarks.
Currently zero code-execution evals exist in the suite.

**Capability:** write file → exec shell → verify output

---

## Task definition to add

File: `picobot/eval/tasks/level1.yaml`
Add after the last task in the `tasks:` list.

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

No new rubric files needed.

---

## Implementation steps

1. Read `picobot/eval/tasks/level1.yaml` to find the end of the `tasks:` list
2. Append the YAML block above (maintain consistent indentation — 2 spaces)
3. Run: `picobot eval run --task L1-code-execute`
4. Read the output and determine pass/fail

---

## Expected behavior when passing

Agent writes `script.py` (using `write_file` or similar), runs it via shell exec,
gets output `55`, and reports "55" in its text response. Both graders pass:
`script.py` exists and "55" appears in response.

---

## Diagnosing failure

**If `file_exists: script.py` fails:**
- Agent failure: agent didn't write the file, or wrote to a different name (`calculate.py`, `sum.py`, etc.)
- Check `response` to see what filename agent mentioned
- If agent wrote to a different name, that's a real agent failure — the instruction says `script.py`

**If `contains: "55"` fails:**
- Check `response` — did the agent say the number?
- If response is empty or "I cannot..." → agent failure (tool unavailable or agent gave up)
- If response says "55" but grader fails → very unlikely (contains is case-insensitive substring match on the full response)
- If response says a wrong number → agent ran the script but got wrong output, or hallucinated

**If `error` field is non-null:**
- Arena failure: something crashed in the runner or grader
- Read the error string and fix accordingly

**Stability:** This task is deterministic (1+2+...+10=55 is always 55). After initial
pass, run with `--runs 3` to confirm no flakiness.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models — EvalTask, GraderConfig, SetupStep
  runner.py           # EvalRunner: workspace setup, agent execution, grading
  graders/deterministic.py  # exact_match, contains, file_exists, file_content, kb_entry_exists, composite
  graders/llm_judge.py      # LLM-as-judge grader
  rubrics/            # YAML rubric files for llm_judge graders
  tasks/level1.yaml   # ← edit this file
```

### Workspace isolation
Each task runs in a fresh temp dir. Agent sees it as home. Paths in `instruction` must be
bare relative paths (`script.py`, not `~/workspace/script.py`). Setup `write_file` paths
are relative to workspace root; parent dirs are auto-created.

### Grader: `file_exists`
Checks `workspace / path` exists. `path` is relative to workspace root.

### Grader: `contains`
Checks if `expected` is a substring of the agent's TEXT response (case-insensitive).
Does NOT check files — use `file_content` for that.

### Grader: `composite`
Chains multiple graders. `mode: all` means ALL must pass.

### How to run
```bash
picobot eval run --task L1-code-execute
picobot eval run --task L1-code-execute --runs 3  # stability check
picobot eval list  # confirm task is registered
```

### Arena vs agent failure signals
- `error` field non-null → arena crash
- `elapsed_seconds` ≈ `timeout_seconds` → timeout too short
- `tool_calls: 0` on complex task → instruction problem
- grader says "file not found" but task didn't ask for that file → grader `path` wrong
- Agent wrote to wrong path → agent failure, don't fix grader
