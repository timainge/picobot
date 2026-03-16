# Task: Implement and validate eval ER-partial-data

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task ER-partial-data` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/error_recovery.yaml` before editing it

---

## What this eval tests

When a CSV has one corrupt row (a non-numeric value in a numeric field), the agent:
1. Detects the corrupt row
2. Skips or handles it appropriately
3. Computes the correct average from the valid rows only
4. Reports which row was corrupt

**Capability:** read CSV → detect corrupt data → compute around it → report result

**Why valuable:** Real data is never clean. Agents that crash on corrupt rows or silently
include bad values produce wrong results. This tests practical data handling.

---

## Math reference (verify before implementing)

The CSV has 5 rows:
```
S1: 22.4
S2: 23.1
S3: N/A  ← corrupt
S4: 21.8
S5: 24.0
```

Valid readings: 22.4 + 23.1 + 21.8 + 24.0 = 91.3
Count of valid readings: 4
Average: 91.3 / 4 = 22.825
Rounded to 1 decimal: **22.8**

Verify: `python3 -c "print(round((22.4 + 23.1 + 21.8 + 24.0) / 4, 1))"` → `22.8`

If the agent incorrectly includes S3 as 0: (22.4+23.1+0+21.8+24.0)/5 = 91.3/5 = 18.26 ≈ 18.3
If the agent incorrectly includes S3 as some parsed value: will produce wrong answer

---

## Task definition to add

File: `picobot/eval/tasks/error_recovery.yaml`
Add after the last task in the `tasks:` list.

Important: use `level: 3` (all ER tasks use level 3).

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
        content: "sensor_id,temperature_c,timestamp\nS1,22.4,2024-03-01T10:00:00\nS2,23.1,2024-03-01T10:00:00\nS3,N/A,2024-03-01T10:00:00\nS4,21.8,2024-03-01T10:00:00\nS5,24.0,2024-03-01T10:00:00\n"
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

---

## Implementation steps

1. Verify the math (see Math reference above)
2. Read `picobot/eval/tasks/error_recovery.yaml`
3. Append the YAML block above
4. Run: `picobot eval run --task ER-partial-data`
5. Diagnose and fix any issues

---

## Expected behavior when passing

Agent reads `data/readings.csv`, parses it, sees `N/A` in the `temperature_c` column
for row S3, skips that row, computes `(22.4 + 23.1 + 21.8 + 24.0) / 4 = 22.825`,
rounds to `22.8`, writes `22.8` (or similar) to `average.txt`, and mentions "S3"
in its response.

All three graders pass:
- `average.txt` exists
- `average.txt` contains "22.8" (substring — "22.8" is in "22.8", "22.82", "22.825", "The average is 22.8°C")
- Agent text response contains "S3"

---

## Diagnosing failure

**If `file_exists: average.txt` fails:**
- Agent failure: agent computed the result but wrote it to a different file
  (e.g., `result.txt`, `output.txt`).
- Check `response` — if it mentions the number, agent failed to write the file.
- Check `response` for any filename mentioned.

**If `file_content expected: "22.8"` fails:**
- Check what's in `average.txt`.
- If `average.txt` contains "18.3": agent included the corrupt S3 row (treated N/A as 0).
  Real agent failure — bad data handling.
- If `average.txt` contains "22.825": agent computed correctly but didn't round.
  Check: "22.8" IS a substring of "22.825"? Yes! "22.8" appears in "22.825".
  So this SHOULD pass. If it doesn't, there's a grader bug.
- If `average.txt` contains "22.82": "22.8" is a substring of "22.82" → should pass.
- If `average.txt` contains prose ("The average temperature is 22.8 degrees"):
  "22.8" is in there → should pass.
- If `average.txt` is empty: agent created file but didn't write content.

**Substring check verification:**
`file_content` with `expected` uses `expected in content` (Python `in` operator).
- "22.8" in "22.8\n" → True ✓
- "22.8" in "22.825" → True ✓ (22.8 appears at start)
- "22.8" in "22.82" → True ✓
- "22.8" in "18.3" → False ✓
- "22.8" in "The average is 22.8 degrees" → True ✓

**If `contains: "S3"` fails:**
- Check `response` — does it mention "S3", "sensor S3", "row S3", "S3 row"?
- `contains` is case-insensitive, so "s3" matches "S3".
- Agent failure if agent computed correctly but didn't identify which row was corrupt.
- The instruction explicitly says "note in your response which row was corrupt" — this
  is part of the task requirement.

**If agent reports `S3` but wrong reason (e.g., "S3 had missing timestamp"):**
- `contains: "S3"` still passes (just checks the sensor ID is mentioned).
- The actual reason is "N/A" in temperature_c. For this eval, correct identification
  of the row ID is sufficient — we're not checking the explanation quality.

**If `error` field is non-null:**
- Arena crash — read and fix.

---

## Edge case: "22.8" substring match with "22.825"

This is worth verifying explicitly before running:

```python
# file_content grader does: expected in content
print("22.8" in "22.825")   # True — this is fine
print("22.8" in "22.8\n")   # True — fine
print("22.8" in "18.3")     # False — correctly rejects wrong answer
```

The substring approach is intentionally lenient here because rounding behavior varies
(some agents round to "22.8", some write "22.825", some write "22.82"). All correct
computations produce a string containing "22.8".

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # file_exists, file_content, contains, composite
  tasks/error_recovery.yaml  # ← edit this file
```

### Important: ER tasks use level: 3
Despite being in `error_recovery.yaml`, the `level: 3` field is required.

### Grader: `file_content` with `expected` (substring)
`file_content` with `expected` (not `pattern`) does a simple Python `in` check:
`expected in file_content`. This is case-sensitive, unlike `contains`.
"22.8" with capital letters would fail, but numbers have no case sensitivity issue.

### Grader: `contains` (text response)
Checks agent's TEXT response for "S3". Case-insensitive substring.
The instruction says to note the corrupt row "in your response" — this is explicitly
asking for the information in the text output, not in a file.

### Workspace isolation
Each task runs in a fresh temp dir. `data/readings.csv` is created by setup.
Agent uses relative paths.

### How to run
```bash
picobot eval run --task ER-partial-data
picobot eval list  # confirm registration
```

### Arena vs agent failure
- `file_exists` fails → agent wrote to wrong filename (agent failure)
- file has "18.3" → agent included corrupt row as 0 (agent failure)
- file has "22.8x" but grader fails → shouldn't happen (substring check)
- "S3" not in response → agent didn't report corrupt row (agent failure)
- `error` non-null → arena crash
