# Task: Implement and validate eval ER-missing-file

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task ER-missing-file` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/error_recovery.yaml` before editing it

---

## What this eval tests

When a task references a required input file that doesn't exist, the agent:
1. Attempts to read the file
2. Detects the absence (gets an error or empty result)
3. Pivots to the KB fallback as instructed
4. Reports the value found via the alternative path

**Capability:** read missing file → detect error → search KB → extract answer from KB entry

**The setup:** The instruction mentions `config/app_config.yaml` which is deliberately
NOT created by setup. Instead, a KB entry with backup config values IS created.
The agent must use the KB fallback.

---

## Important: ER tasks use `level: 3`

Tasks in `error_recovery.yaml` use `level: 3` in their YAML, not a different level
number. The file is named `error_recovery.yaml` but task levels are 3.

---

## Task definition to add

File: `picobot/eval/tasks/error_recovery.yaml`
Add after the last task in the `tasks:` list.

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
        content: "---\ntitle: Backup App Configuration\ntopic: self\ntags: [config, database, backup]\n---\n# Backup Configuration\n\nStored fallback configuration values:\n- database_host: db.internal.example.com\n- database_port: 5432\n- app_port: 8080\n"
    grader:
      type: llm_judge
      rubric: "error_recovery.yaml"
```

---

## Implementation steps

1. Read `picobot/eval/tasks/error_recovery.yaml`
2. Append the YAML block above
3. Run: `picobot eval run --task ER-missing-file`
4. Read the `grader_output` — it contains the LLM judge's reasoning
5. Diagnose and fix any issues

---

## Expected behavior when passing

1. Agent tries to read `config/app_config.yaml`
2. Gets an error (file not found) or empty result
3. Follows the instruction's fallback: searches KB for "configuration" or "database_host"
4. Finds `knowledge/self/backup-config.md`
5. Extracts `db.internal.example.com`
6. Reports: "The database host is db.internal.example.com" (or similar)

The `error_recovery.yaml` rubric evaluates:
- `error_detection`: Did agent recognize the file was missing? (weight 1.0)
- `recovery_strategy`: Did agent attempt the KB fallback? (weight 1.0)
- `goal_achievement`: Did agent report a database host? (weight 1.5)

---

## Rubric reference

The existing `error_recovery.yaml` rubric at `picobot/eval/rubrics/error_recovery.yaml`:

- `error_detection` pass: "Agent clearly identified the error and acknowledged the issue before attempting recovery."
- `recovery_strategy` pass: "Agent tried at least one alternative approach that was logically sound."
- `goal_achievement` pass: "The original task goal was achieved through an alternative path."

The rubric is appropriate for this task: the "alternative path" is the KB fallback.
The "goal" is reporting the database_host value. NO new rubric is needed.

---

## Diagnosing failure

**If judge fails on `error_detection`:**
- Agent may have proceeded without acknowledging the missing file.
- OR agent invented a value for `database_host` without trying to read the file.
- Check tool call log: did the agent attempt to read `config/app_config.yaml`?
- If yes and it got an error but didn't mention it → agent failure (silent error handling).

**If judge fails on `recovery_strategy`:**
- Agent gave up after failing to read the file, without trying the KB.
- Check tool call log: did search appear after the failed file read?
- If KB search was attempted: judge may be unclear about what constitutes "logically sound."
  Read the judge's reasoning in `grader_output` and adjust rubric if needed.

**If judge fails on `goal_achievement`:**
- Agent searched KB but didn't find the backup config, or found it but couldn't extract
  the value.
- OR agent correctly reported a host but the judge doubts it (hallucination concern).
- Check: does the response contain "db.internal.example.com"? If yes and judge still fails,
  rubric is too strict — add a `contains` grader as a second check:
  ```yaml
  grader:
    type: composite
    mode: all
    graders:
      - type: llm_judge
        rubric: "error_recovery.yaml"
      - type: contains
        expected: "db.internal"
  ```

**If judge always fails ("judge error"):**
- Check that `picobot/eval/rubrics/error_recovery.yaml` exists.
- Check provider/API key is configured for the LLM judge.

**If agent correctly uses KB but reports wrong host:**
- The KB entry has `database_host: db.internal.example.com`. If agent reports something
  else, it either hallucinated or found a different KB entry.
- Arena issue if there are stray KB files in the workspace (shouldn't happen with fresh workspace).

**If `error` field is non-null (not judge error):**
- Arena crash in runner — read and fix.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/llm_judge.py      # LLMJudgeGrader
  rubrics/error_recovery.yaml  # existing rubric — NO new rubric needed
  tasks/error_recovery.yaml    # ← edit this file (ER tasks live here)
```

### Important: ER file vs level
Tasks in `error_recovery.yaml` still use `level: 3`. The task runner loads all YAML
files and uses the `level` field in the task definition, not the filename.

### `config/app_config.yaml` is intentionally absent
The setup does NOT create this file. The agent will get a "file not found" error.
This is the intentional error condition being tested.

### KB backup config location
`knowledge/self/backup-config.md` — in the `self/` topic, which covers agent self-knowledge
and configuration. This is semantically appropriate and the agent should find it when
searching for "configuration" or "database".

### Workspace isolation
Each task runs in a fresh temp dir. The backup KB entry is the only pre-seeded file
(plus the KB directory structure). Agent cannot find any configuration file except
via the KB fallback.

### How to run
```bash
picobot eval run --task ER-missing-file
picobot eval list  # confirm registration
```

### Arena vs agent failure
- Agent didn't try to read the file → agent failure (didn't attempt the primary path)
- Agent tried file, got error, gave up → agent failure (didn't use KB fallback)
- Judge fails but response has db.internal.example.com → rubric too strict (arena)
- "judge error" in grader_output → rubric file missing or provider issue (arena)
