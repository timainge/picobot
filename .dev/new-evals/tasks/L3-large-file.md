# Task: Implement and validate eval L3-large-file

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L3-large-file` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level3.yaml` before editing it

---

## What this eval tests

The agent can read a large file (~300 lines) and extract a specific fact buried in it.
This tests long-context file reading and targeted search within a large file.

WebChoreArena data shows that agents which perform well on small files often fail on
large files because they skip reading or only read the first portion.

**Capability:** read large file (or use shell grep) → identify specific relevant line → extract exact value

**The answer:** `DB-4492` — the error code on line 187 of the log file.

---

## Task definition to add

File: `picobot/eval/tasks/level3.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: L3-large-file
    level: 3
    title: "Extract fact from large log file"
    instruction: "Read logs/application.log and find the ERROR entry that mentions a database connection. Report the exact error code from that log line."
    tags: [filesystem, multi-tool]
    timeout_seconds: 120
    setup:
      - type: exec
        command: "mkdir -p logs && python3 -c \"import random; random.seed(42); lines = []; [lines.append('2024-03-12 14:23:01 ERROR [db.pool] Database connection failed: ERR_CONN_TIMEOUT (code: DB-4492)') if i == 187 else lines.append(f'2024-03-12 {i//60:02d}:{i%60:02d}:00 INFO [app.request] GET /api/v2/users/{i} 200 {random.randint(10,200)}ms') for i in range(1, 301)]; print('\\n'.join(lines))\" > logs/application.log"
    grader:
      type: contains
      expected: "DB-4492"
```

---

## CRITICAL: Verify setup before running

The setup uses a Python one-liner to generate the log file. The one-liner is complex
and must be verified before running the eval. Do this first:

```bash
cd /tmp && mkdir -p logs && python3 -c "import random; random.seed(42); lines = []; [lines.append('2024-03-12 14:23:01 ERROR [db.pool] Database connection failed: ERR_CONN_TIMEOUT (code: DB-4492)') if i == 187 else lines.append(f'2024-03-12 {i//60:02d}:{i%60:02d}:00 INFO [app.request] GET /api/v2/users/{i} 200 {random.randint(10,200)}ms') for i in range(1, 301)]; print('\n'.join(lines))" > logs/application.log && wc -l logs/application.log && grep "DB-4492" logs/application.log
```

Expected output:
```
     300 logs/application.log
2024-03-12 14:23:01 ERROR [db.pool] Database connection failed: ERR_CONN_TIMEOUT (code: DB-4492)
```

**If the one-liner fails or produces wrong output:** Use the fallback setup below.

---

## Fallback setup (if exec one-liner is unreliable)

Replace the `setup` section with a `write_file` approach. This requires pre-generating
the log content and embedding it as a literal string. The log file needs 300 lines with
the DB error at line 187.

Generate the content first:
```bash
python3 -c "
import random
random.seed(42)
lines = []
for i in range(1, 301):
    if i == 187:
        lines.append('2024-03-12 14:23:01 ERROR [db.pool] Database connection failed: ERR_CONN_TIMEOUT (code: DB-4492)')
    else:
        lines.append(f'2024-03-12 {i//60:02d}:{i%60:02d}:00 INFO [app.request] GET /api/v2/users/{i} 200 {random.randint(10,200)}ms')
print(chr(10).join(lines))
" > /tmp/logfile_content.txt
```

Then embed the content as a `write_file` setup step. The resulting YAML will be large
but reliable. Only use this if the `exec` approach fails.

---

## Implementation steps

1. Verify the setup one-liner works (see CRITICAL section above)
2. Read `picobot/eval/tasks/level3.yaml`
3. Append the YAML block (using exec approach if verified, fallback if not)
4. Run: `picobot eval run --task L3-large-file`
5. Diagnose and fix any issues

---

## Expected behavior when passing

Agent reads `logs/application.log` (or uses shell grep/search), finds the line at
position 187 containing `DB-4492`, and reports that error code in its text response.
`contains: "DB-4492"` passes.

The agent may use any approach: read the whole file and scan, use `grep` via shell exec,
or use a search command. All are valid.

---

## Diagnosing failure

**If agent says "file not found" or "logs/application.log does not exist":**
- Arena failure: the setup exec command failed silently.
- Setup exec has a 30s timeout and doesn't raise on failure.
- Verify: run the one-liner manually in a temp directory (see CRITICAL section).
- If the one-liner is the problem: use the fallback write_file approach.
- Add a temporary `file_exists` grader for `logs/application.log` to confirm setup ran.

**If agent reads the file but reports a different error code:**
- Check what errors are in the generated log file. With `random.seed(42)`, there should
  be no other ERROR lines — only the hardcoded DB-4492 line at position 187.
- If agent reports "HTTP-500" → the generator has extra error lines; simplify the generator.
- Agent failure if the file is correct but agent misread it.

**If agent says "no database connection error found":**
- Arena issue: log file may have been truncated or generated incorrectly.
- Verify by checking `grep "DB-4492" logs/application.log` after a test run.
- If grep finds it but agent didn't: agent failure (agent didn't read far enough, or
  grep approach stopped before line 187).

**If `contains: "DB-4492"` fails but response mentions "DB-4492":**
- Very unlikely — `contains` is case-insensitive substring match on full response text.
- Check if response is an unusual object type. In practice this should not happen.

**If agent uses web search for log analysis:**
- Unexpected tool misuse. Check `tool_calls`. The instruction says "Read logs/application.log"
  which should direct the agent to the filesystem tool.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner — setup exec runs with shell=True, cwd=workspace, timeout=30
  graders/deterministic.py  # contains
  tasks/level3.yaml   # ← edit this file
```

### Setup exec behavior
- Runs with `shell=True` in workspace directory
- 30 second timeout
- **Does NOT raise on failure** — silent failures are possible
- Output is captured (not visible); only side effects (files written) matter
- Use `command: "cmd1 && cmd2"` to chain; if cmd1 fails, cmd2 won't run

### Grader: `contains`
Checks `expected` is a substring of agent's TEXT response (case-insensitive).
"DB-4492" matches "DB-4492" exactly (case-insensitive, no change needed).

### Workspace isolation
Each task runs in a fresh temp dir. `mkdir -p logs` in the setup exec creates the
directory. The `>` redirect writes the file. Python is always available as `python3`.

### How to run
```bash
picobot eval run --task L3-large-file
picobot eval list  # confirm registration
```

### Arena vs agent failure
- "file not found" from agent → setup exec failed (arena)
- Wrong error code reported → agent misread file (agent failure)
- "no error found" → log generation issue (arena) or agent read failure (agent)
- `error` non-null → arena crash
