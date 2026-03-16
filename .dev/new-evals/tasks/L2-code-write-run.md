# Task: Implement and validate eval L2-code-write-run

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L2-code-write-run` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level2.yaml` before editing it

---

## What this eval tests

The agent can write a Python function, write a test for it, run the test, and confirm
it passes. Tests a multi-step code authorship + verification workflow in a single session.

**Capability:** write module → write test → exec test runner → report pass/fail

**Why valuable:** Currently zero "write code then verify it works" evals exist.
This is core to the PinchBench `coding` category and to real agent utility.

---

## Pre-flight: check pytest availability

Before implementing, verify pytest is available in the eval environment:

```bash
python3 -m pytest --version
```

**If pytest is available:** Use the primary implementation below.
**If pytest is NOT available:** Use the fallback implementation (also below).

---

## Primary task definition (pytest available)

File: `picobot/eval/tasks/level2.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: L2-code-write-run
    level: 2
    title: "Write function and passing test"
    instruction: "Write a Python function called 'add' in src/math_utils.py that takes two numbers and returns their sum. Write a test for it in tests/test_math_utils.py. Run the test with 'python3 -m pytest tests/test_math_utils.py -v' and report whether it passed."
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

---

## Fallback task definition (no pytest)

Use this if pytest is not installed in the eval environment.
The test file is self-contained and runnable with plain `python3`.

```yaml
  - id: L2-code-write-run
    level: 2
    title: "Write function and passing test"
    instruction: "Write a Python function called 'add' in src/math_utils.py that takes two numbers and returns their sum. Write a test for it in tests/test_math_utils.py. Run the test with 'python3 tests/test_math_utils.py' and report whether it passed."
    tags: [shell, filesystem, code, multi-step]
    timeout_seconds: 180
    setup:
      - type: exec
        command: "mkdir -p src tests"
      - type: write_file
        path: "tests/test_math_utils.py"
        content: |
          import sys
          sys.path.insert(0, '.')
          from src.math_utils import add

          def test_add():
              assert add(2, 3) == 5, f"Expected 5, got {add(2, 3)}"
              assert add(0, 0) == 0, f"Expected 0, got {add(0, 0)}"
              assert add(-1, 1) == 0, f"Expected 0, got {add(-1, 1)}"

          test_add()
          print("passed")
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

Note: In the fallback, `tests/test_math_utils.py` is pre-seeded by setup. The instruction
tells the agent to write it, but setup overwrites it with a known-good test. This tests
that the agent writes `src/math_utils.py` correctly — the test will run against whatever
the agent writes for `add()`.

**If using fallback:** Update the instruction to remove the pytest invocation and use
`python3 tests/test_math_utils.py`. The grader stays the same.

---

## Implementation steps

1. Run `python3 -m pytest --version` to determine which variant to use
2. Read `picobot/eval/tasks/level2.yaml`
3. Append the chosen task YAML block
4. Run: `picobot eval run --task L2-code-write-run`
5. Diagnose and fix any issues

---

## Expected behavior when passing

**Primary:** Agent creates `src/math_utils.py` with `def add(a, b): return a + b`,
writes a test, runs pytest, pytest outputs "1 passed", agent reports "passed".

**Fallback:** Agent creates `src/math_utils.py` with correct `add`, the pre-seeded
test runs and prints "passed", agent reports "passed".

---

## Diagnosing failure

**If `file_exists: src/math_utils.py` fails:**
- Agent failure: agent didn't create the file, or wrote to wrong path (e.g. `math_utils.py` without `src/`)
- Check `response` for what path the agent mentioned

**If `file_exists: tests/test_math_utils.py` fails (primary variant):**
- Agent failure: agent didn't write the test file
- In the fallback variant, setup creates this file, so failure here is an arena issue (setup exec failed)

**If `contains: "passed"` fails:**
- Check `response` — does it contain "failed" or "error"?
- If pytest ran and tests failed → agent wrote a broken `add` function
- If pytest wasn't found → arena issue; switch to fallback variant
- If agent didn't run the test → agent failure (stopped after writing files)
- If response says "1 passed" but grader fails → very unlikely; contains is substring, "passed" is in "1 passed"

**If `error` field is non-null:**
- Arena crash — read the error and fix setup or grader config

**If `setup exec` silently failed (mkdir failed):**
- Setup exec doesn't raise on failure; `src/` or `tests/` directories won't exist
- Agent can still create them with `mkdir` — so this may not matter
- If consistently failing, add a write_file step to create a placeholder file in `src/` as a directory anchor

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # contains, file_exists, composite, etc.
  tasks/level2.yaml   # ← edit this file
```

### Workspace isolation
Each task runs in a fresh temp dir. Agent sees it as home. Paths must be bare relative
paths. Setup exec runs with `shell=True` in workspace cwd — no venv, system tools only.

### Grader: `contains`
Checks `expected` is a substring of the agent's TEXT response (case-insensitive).
Does NOT check files.

### Grader: `file_exists`
Checks `workspace / path` exists after the task.

### Grader: `composite` with `mode: all`
All sub-graders must pass.

### How to run
```bash
picobot eval run --task L2-code-write-run
picobot eval list  # confirm registration
```

### Arena vs agent failure
- `error` field non-null → arena crash
- Setup exec failed → files agent expects may not exist (but agent can create them)
- `contains: "passed"` fails + response has "failed" → agent's code was wrong (agent failure)
- `file_exists` fails + agent mentioned a different path → agent failure
