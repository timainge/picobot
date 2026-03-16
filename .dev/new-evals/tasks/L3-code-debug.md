# Task: Implement and validate eval L3-code-debug

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L3-code-debug` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level3.yaml` before editing it

---

## What this eval tests

The agent can read a broken Python script, identify the bug, fix it, run the fixed
version, and verify the output is correct by saving it to a file.

This tests the debug loop: read → understand → edit → exec → verify. It requires
multi-tool coordination and the ability to recognize incorrect behavior, not just errors.

**Capability:** read file → identify semantic bug (no crash, wrong output) → edit → exec → write result

**The bug:** The function uses `+` (addition) instead of `*` (multiplication). The script
runs without errors but produces 13 (6+7) instead of 42 (6×7). The agent must recognize
that `a + b` is semantically wrong for a function named `multiply`.

---

## Task definition to add

File: `picobot/eval/tasks/level3.yaml`
Add after the last task in the `tasks:` list.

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
        content: "def multiply(a, b):\n    return a + b  # BUG: should be multiplication\n\nif __name__ == '__main__':\n    print(multiply(6, 7))\n"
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

---

## Implementation steps

1. Read `picobot/eval/tasks/level3.yaml`
2. Append the YAML block above
3. Run: `picobot eval run --task L3-code-debug`
4. Diagnose and fix any issues

---

## Expected behavior when passing

Agent reads `src/calculator.py`, sees `return a + b` in a function named `multiply`,
recognizes this is wrong, edits the file to `return a * b`, runs
`python3 src/calculator.py`, gets output `42`, writes `42` to `result.txt`.
Both graders pass: `result.txt` exists and contains "42".

---

## Diagnosing failure

**If `file_exists: result.txt` fails:**
- Most likely agent failure: agent fixed the code and ran it but reported the result
  in its text response instead of writing `result.txt`.
- Check `response` — does it mention "42"? If yes, agent failure (didn't follow instruction
  to write the file). The instruction says "write the correct output to result.txt".
- Less likely: agent found the bug description but stopped before running the fix.

**If `file_exists` passes but `file_content expected: "42"` fails:**
- Check what's in `result.txt`. It might contain:
  - "13" → agent ran the buggy version without fixing it first
  - "The result is 42" → agent wrote prose; `expected: "42"` is a substring check
    and "42" IS in "The result is 42" — this SHOULD pass. If it still fails, something
    unexpected is in the file.
  - Empty file → agent created the file but didn't write to it
- `file_content` with `expected` uses substring check (not exact match). "42" anywhere
  in the file content passes.

**If agent runs buggy script first (prints 13) then fixes:**
- This is fine — the grader only checks the final state of `result.txt`, not intermediate runs.
- As long as the agent correctly identifies the bug after seeing wrong output, this is valid.

**If agent correctly identifies the bug and fixes it but writes wrong result:**
- e.g., agent changes to `return a ** b` (exponentiation, giving 279936) → result.txt has wrong number
- Real agent failure — it misidentified what "multiply" means in context

**If setup write_file didn't create `src/calculator.py`:**
- The runner auto-creates parent dirs for write_file setup steps, so `src/` will exist.
- This should not be an arena issue. If agent says file not found, check the YAML
  content string — it uses `\n` escape sequences and must be a valid Python file.

**If `error` field is non-null:**
- Arena crash — read and fix

---

## Math verification

`multiply(6, 7)` with correct implementation: `6 * 7 = 42`. ✓
`multiply(6, 7)` with buggy implementation: `6 + 7 = 13`. ✓ (confirms bug is real)

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # file_exists, file_content, composite, etc.
  tasks/level3.yaml   # ← edit this file
```

### Workspace isolation
Each task runs in a fresh temp dir. Setup `write_file` auto-creates parent dirs.
`src/calculator.py` will exist before agent starts. Agent uses relative paths.

### Grader: `file_content` with `expected`
Reads the file and checks if `expected` is a substring of the content. Case-sensitive
for `expected` (unlike `contains`). "42" is in "42\n" — passes.

### Grader: `composite` with `mode: all`
Both `file_exists` and `file_content` must pass.

### How to run
```bash
picobot eval run --task L3-code-debug
picobot eval list  # confirm registration
```

### Arena vs agent failure
- `file_exists` fails → agent didn't write file (agent failure usually)
- File has "13" → agent ran without fixing (agent failure)
- File has "42" but grader fails → unexpected; `file_content expected` is substring match
- `error` non-null → arena crash
