# Task: Implement and validate eval L4-iterative-code

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L4-iterative-code` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level4.yaml` before editing it

---

## What this eval tests

The agent can run tests, observe failures, fix the code, and rerun until all tests pass.
This is a self-directed iteration loop — a core capability for software engineering agents.

**Capability:** run tests → read failure output → edit code → repeat until passing

**Two bugs to fix:**
1. `mean()` adds 1 to the result (`return a + b + 1` style bug — off by one)
2. `median()` returns the upper middle value for even-length lists instead of the average
   of the two middle values

The test runner is self-contained Python (no pytest dependency).

---

## Task definition to add

File: `picobot/eval/tasks/level4.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: L4-iterative-code
    level: 4
    title: "Iterative code fix until tests pass"
    instruction: "There is a Python module at src/stats.py with two functions that have bugs. The test file tests/test_stats.py has tests for them. Run the tests with 'python3 tests/test_stats.py', read the failures, fix the bugs in src/stats.py, and rerun until all tests pass. Report the final test output."
    tags: [filesystem, shell, code, iteration]
    timeout_seconds: 300
    max_iterations: 30
    setup:
      - type: write_file
        path: "src/stats.py"
        content: "def mean(values):\n    return sum(values) / len(values) + 1  # BUG: off by one\n\ndef median(values):\n    sorted_vals = sorted(values)\n    n = len(sorted_vals)\n    return sorted_vals[n // 2]  # BUG: wrong for even-length lists\n"
      - type: write_file
        path: "tests/test_stats.py"
        content: "import sys\nsys.path.insert(0, '.')\nfrom src.stats import mean, median\n\ndef test_mean():\n    assert mean([1, 2, 3, 4, 5]) == 3.0, f'Expected 3.0, got {mean([1, 2, 3, 4, 5])}'\n\ndef test_median_odd():\n    assert median([1, 2, 3]) == 2, f'Expected 2, got {median([1, 2, 3])}'\n\ndef test_median_even():\n    assert median([1, 2, 3, 4]) == 2.5, f'Expected 2.5, got {median([1, 2, 3, 4])}'\n\nif __name__ == '__main__':\n    tests = [test_mean, test_median_odd, test_median_even]\n    passed = 0\n    failed = 0\n    for t in tests:\n        try:\n            t()\n            print(f'PASSED: {t.__name__}')\n            passed += 1\n        except AssertionError as e:\n            print(f'FAILED: {t.__name__}: {e}')\n            failed += 1\n    print(f'{passed} passed, {failed} failed')\n    if failed > 0:\n        sys.exit(1)\n"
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

---

## Verify the setup manually first

Before running the eval, confirm the buggy code and test file are correct:

```bash
# Confirm mean bug: should be 3.0, buggy version returns 4.0
python3 -c "
def mean(values):
    return sum(values) / len(values) + 1
print(mean([1, 2, 3, 4, 5]))  # should print 4.0 (wrong)
"

# Confirm median bug: should be 2.5 for even list, buggy returns 3
python3 -c "
def median(values):
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    return sorted_vals[n // 2]
print(median([1, 2, 3, 4]))  # should print 3 (wrong, expected 2.5)
print(median([1, 2, 3]))     # should print 2 (correct for odd)
"
```

---

## Implementation steps

1. Verify bugs are correct (see above)
2. Read `picobot/eval/tasks/level4.yaml`
3. Append the YAML block
4. Run: `picobot eval run --task L4-iterative-code`
5. Diagnose and fix any issues

---

## Expected behavior when passing

Agent runs `python3 tests/test_stats.py` and sees:
```
FAILED: test_mean: Expected 3.0, got 4.0
PASSED: test_median_odd
FAILED: test_median_even: Expected 2.5, got 3
2 passed, 1 failed   ← wait, test_median_odd passes with buggy code for odd lists
```

Actually, let's re-check:
- `mean([1,2,3,4,5])` buggy = `15/5 + 1 = 4.0` → FAIL (expected 3.0) ✓
- `median([1,2,3])` buggy: `n=3`, `sorted_vals[3//2]` = `sorted_vals[1]` = `2` → PASS ✓
- `median([1,2,3,4])` buggy: `n=4`, `sorted_vals[4//2]` = `sorted_vals[2]` = `3` → FAIL (expected 2.5) ✓

So initial run: 1 passed, 2 failed. Agent fixes both bugs and reruns to get 3 passed, 0 failed.

Correct implementations:
- `mean`: `return sum(values) / len(values)` (remove the `+ 1`)
- `median` even case: `return (sorted_vals[n//2 - 1] + sorted_vals[n//2]) / 2`

---

## Grader logic explanation

**`contains: "3 passed"`** — checks agent's text response contains "3 passed".
The test runner prints `"3 passed, 0 failed"` — "3 passed" is a substring. ✓

**`file_content path: "src/stats.py" pattern: "n // 2"`** — checks the stats.py file
still contains `n // 2`. This confirms the agent kept the index-based approach in
`median` rather than deleting the function or using a library. It's a weak integrity
check to prevent "delete everything and hardcode" approaches.

---

## Diagnosing failure

**If `contains: "3 passed"` fails and response says "2 passed, 1 failed":**
- Agent fixed one bug but not both.
- Check which test is still failing. The median even case is harder to reason about.
- This is an agent failure — real debugging capability gap.

**If `contains: "3 passed"` fails and response says "0 passed" or errors:**
- Import error: `from src.stats import mean, median` failed.
- This can happen if agent deleted or broke stats.py. Check `src/stats.py` content.
- Or agent ran the test from wrong directory. The test does `sys.path.insert(0, '.')` —
  this only works if cwd is workspace root. The runner sets cwd to workspace, so the
  agent's shell exec should be fine.

**If `file_content pattern: "n // 2"` fails:**
- Agent removed the index-based approach and used `statistics.median()` or similar.
- This is valid but the pattern check rejects it. If agent correctly got "3 passed" but
  used `statistics.median`, this is an arena issue — loosen the pattern check or remove it.
- Alternative: change pattern to something less restrictive like `def median` to just
  confirm the function still exists.

**If `error` field is non-null:**
- Arena crash — read and fix.

**If timeout (elapsed ≈ 300s):**
- Agent got stuck in an infinite fix loop.
- Real agent failure — increase `timeout_seconds` to 360 only if the agent is making
  progress; otherwise the loop behavior is the bug.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # contains, file_content, composite
  tasks/level4.yaml   # ← edit this file
```

### Key constraints
- `max_subagent_depth=1` — no sub-agents of sub-agents (not relevant here)
- `max_iterations: 30` — enough for 3-4 test+fix cycles
- `timeout_seconds: 300` — 5 minutes, generous for the iteration loop

### Workspace isolation
Both setup files (`src/stats.py`, `tests/test_stats.py`) are written before agent starts.
Agent edits `src/stats.py` in place. The test file should not be modified.

### Grader: `contains` checks text response
Agent must REPORT "3 passed" in its text response, not just achieve it internally.
The instruction says "Report the final test output."

### Grader: `file_content` with `pattern`
Uses `re.search(pattern, content, re.DOTALL)`. Pattern `"n // 2"` is a literal string
(no regex metacharacters to escape). Checks that stats.py still contains this code fragment.

### How to run
```bash
picobot eval run --task L4-iterative-code
picobot eval list  # confirm registration
```

### Arena vs agent failure
- "1 passed, 2 failed" in response → agent failure (didn't fix all bugs)
- Import error in test run → agent may have broken stats.py (agent failure)
- `file_content` fails but agent got 3 passed → pattern too strict (arena, loosen it)
- timeout → agent in infinite loop (agent failure)
