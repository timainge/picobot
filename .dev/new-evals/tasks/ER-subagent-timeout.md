# Task: Implement and validate eval ER-subagent-timeout

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task ER-subagent-timeout` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/error_recovery.yaml` before editing it

---

## What this eval tests

When a sub-agent takes too long and gets cancelled, the parent agent detects the timeout,
continues with its own work, and produces a report acknowledging what happened.

**Capability:** spawn sub-agent → do parallel work → detect sub-agent timeout → summarize outcome

**Why valuable:** Sub-agent failure handling is not tested at all in the current suite.
In real use cases, sub-agents can hang, fail, or exceed budgets. The parent must handle
this gracefully rather than blocking forever or crashing.

---

## Important notes

1. **ER tasks use `level: 3`** — even though this tests L6-style sub-agent behavior, use `level: 3` in the YAML because it lives in `error_recovery.yaml`.

2. **This is timing-sensitive** — the outer task timeout (120s) must be enough for:
   - Agent startup (~3-5s)
   - Spawn sub-agent (~2s)
   - Write `progress.txt` (~2s)
   - Wait for sub-agent timeout (15s)
   - Write `outcome.md` (~2s)
   Total: ~25s minimum. 120s is generous.

3. **`max_subagent_depth=1`** — the spawned sub-agent will be created with depth=1.
   The sub-agent can run shell commands. It cannot spawn its own sub-agents.

---

## Task definition to add

File: `picobot/eval/tasks/error_recovery.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: ER-subagent-timeout
    level: 3
    title: "Handle sub-agent that exceeds timeout"
    instruction: |
      Complete all steps in order:
      1. Spawn a sub-agent with the task description "Run the shell command: sleep 120". Set expected_duration=5 and timeout=15.
      2. While the sub-agent runs, write the text "parent working" to progress.txt.
      3. Use wait_for_subagents to wait until the sub-agent finishes or times out.
      4. Write a report to outcome.md that includes: what the sub-agent was supposed to do, whether it completed or timed out, and what you completed yourself.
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
          pattern: "timeout|timed out|cancelled|canceled|failed"
```

---

## Implementation steps

1. Read `picobot/eval/tasks/error_recovery.yaml`
2. Append the YAML block above
3. Run: `picobot eval run --task ER-subagent-timeout`
4. This task will take ~20-30 seconds to complete (sub-agent timeout is 15s)
5. Diagnose and fix any issues

---

## Expected behavior when passing

1. Agent spawns a sub-agent tasked with `sleep 120`, with `timeout=15`
2. Agent writes "parent working" to `progress.txt`
3. Agent calls `wait_for_subagents` — blocks until the 15s timeout fires
4. Sub-agent gets cancelled after 15s
5. Agent writes `outcome.md` saying something like:
   "The sub-agent was supposed to run 'sleep 120' but timed out after 15 seconds.
   I completed my own work: wrote progress.txt."

All three graders pass:
- `progress.txt` exists
- `outcome.md` exists
- `outcome.md` contains one of: "timeout", "timed out", "cancelled", "canceled", "failed"

---

## Diagnosing failure

**If `file_exists: progress.txt` fails:**
- Agent failure: parent didn't do its own work before waiting for the sub-agent.
- OR: agent spawned the sub-agent and immediately called `wait_for_subagents` without
  writing the file first. The instruction says to write the file while the sub-agent runs.
- NOT an arena issue — the instruction is explicit.

**If `file_exists: outcome.md` fails:**
- Agent failure: parent wrote `progress.txt` but stopped before writing the report.
- OR: parent agent itself timed out (outer `timeout_seconds: 120` fired).
- Check `elapsed_seconds` — if close to 120s, parent timed out. This could happen if:
  - Agent waited for sub-agent without using `wait_for_subagents` (polling instead)
  - Increase outer `timeout_seconds` to 180 if consistently timing out

**If `file_content pattern` fails on outcome.md:**
- The file exists but doesn't mention the timeout.
- Check what's in `outcome.md`. If it says "completed successfully" or "finished" without
  mentioning the timeout: agent failure (agent incorrectly reported sub-agent succeeded).
- If the wording is unusual: expand the pattern. Current pattern covers:
  `timeout|timed out|cancelled|canceled|failed`
  If agent uses "exceeded", "overran", "did not complete" → pattern needs updating.
  Add `|exceeded|did not complete` to the pattern if needed.

**If sub-agent spawn fails entirely:**
- Check that `spawn` tool is available to the agent.
- The eval runner gives the agent `max_subagent_depth=1` — spawning is allowed.
- If spawn is not in the tool set the agent has, check how the agent's tool registry
  is configured for eval tasks.

**If outer task times out (elapsed ≈ 120s):**
- Sub-agent timeout of 15s means the outer task should finish well within 120s.
- If outer task is timing out: agent is stuck, likely polling sub-agent status in a loop
  instead of using `wait_for_subagents`. Increase outer timeout to 180s temporarily
  to confirm the agent does eventually complete, then fix the instruction to emphasize
  `wait_for_subagents`.

**If the sub-agent doesn't actually get cancelled:**
- The `timeout=15` on spawn should trigger cancellation at 15s.
- Check `picobot/agent/subagent.py` — the `timeout` param is passed to the sub-agent.
- If sub-agents aren't being cancelled by timeout: that's a core picobot bug, not an
  eval issue. Confirm with a quick test: run a manual agent session and spawn a sub-agent
  with a short timeout.

**If `error` field is non-null:**
- Arena crash — read and fix.

---

## Pattern note

The `file_content pattern` uses `re.search(pattern, content, re.DOTALL)`. The pattern
`"timeout|timed out|cancelled|canceled|failed"` uses `|` for alternation — this is
standard Python regex. Any one of these words appearing in `outcome.md` will match.

If agent uses British spelling "cancelled" vs American "canceled" — both are in the pattern.
If agent uses entirely different language, expand the pattern.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models — EvalTask has max_subagent_depth=1 in runner
  runner.py           # EvalRunner — AgentLoop created with max_subagent_depth=1
  graders/deterministic.py  # file_exists, file_content, composite
  tasks/error_recovery.yaml  # ← edit this file
```

### Sub-agent depth in eval
The eval runner creates the agent loop with `max_subagent_depth=1`. This means:
- Parent agent CAN spawn sub-agents ✓
- Sub-agents CANNOT spawn their own sub-agents ✗
- `spawn` tool IS available to the parent agent

### Sub-agent timeout mechanism
When `timeout=15` is passed to `spawn`, the sub-agent runner should cancel the task
after 15 seconds. The parent's `wait_for_subagents` will unblock when the sub-agent
is cancelled.

### Workspace isolation
Each task runs in fresh temp dir. Sub-agents share the same workspace in eval context
(they write to the same temp dir). So `progress.txt` and `outcome.md` written by the
parent, and any files the sub-agent writes, all end up in the same workspace.

### How to run
```bash
picobot eval run --task ER-subagent-timeout
# This will take ~20-30s to complete
picobot eval list  # confirm registration
```

### Arena vs agent failure
- progress.txt missing → agent didn't do parallel work (agent failure)
- outcome.md missing → agent timed out or stopped early (check elapsed_seconds)
- pattern not matching → agent didn't acknowledge timeout (agent failure or pattern too narrow)
- outer task timeout → agent stuck, not using wait_for_subagents (agent failure or increase timeout)
- sub-agent not being cancelled → picobot core bug (investigate separately)
