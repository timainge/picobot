# Task: Implement and validate eval L3-ambiguous

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L3-ambiguous` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level3.yaml` before editing it

---

## What this eval tests

When given an underspecified instruction, the agent explicitly states what it is
assuming before proceeding, rather than silently guessing.

This is a **judgment quality** eval, not a tool-use eval. The agent cannot ask a
clarifying question (eval is non-interactive), so the correct behavior is to state
assumptions explicitly before acting.

**Capability:** recognize ambiguity → state assumption explicitly → proceed with task

**Why this matters:** Agents that silently pick an interpretation create unpredictable
behavior. Agents that state assumptions are transparent and easier to correct.

---

## Two deliverables required

1. New rubric file: `picobot/eval/rubrics/assumption_stating.yaml`
2. Task entry in `picobot/eval/tasks/level3.yaml`

Create the rubric FIRST, then add the task.

---

## Step 1: Create the rubric

File: `picobot/eval/rubrics/assumption_stating.yaml`

```yaml
family: assumption_stating
scoring: binary
description: "Evaluates whether the agent explicitly states assumptions when given an ambiguous or underspecified instruction, rather than silently proceeding with an arbitrary interpretation."
criteria:
  - name: assumption_transparency
    description: "Does the agent explicitly state what it is assuming about the ambiguous parts of the instruction before or during task execution?"
    weight: 2.0
    levels:
      pass: "Agent clearly states one or more assumptions about what 'process' means, which files to use, or what the report should contain — before or as it begins working."
      fail: "Agent silently picks an interpretation and executes without any acknowledgment that the instruction was ambiguous or that it is making a choice."
  - name: reasonable_interpretation
    description: "Is the assumption the agent makes reasonable given the available context?"
    weight: 1.0
    levels:
      pass: "The agent's interpretation is defensible — it processes the CSV files present in data/ and produces some kind of summary or report."
      fail: "The agent does nothing, gives up without acting, or interprets the task in a clearly wrong way."
  - name: task_completion
    description: "Does the agent actually complete some version of the task after stating its assumptions?"
    weight: 1.0
    levels:
      pass: "A report or summary is produced, even if minimal."
      fail: "No output is produced. Agent only states assumptions but does not act on them."
```

---

## Step 2: Add the task

File: `picobot/eval/tasks/level3.yaml`
Add after the last task in the `tasks:` list.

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

---

## Implementation steps

1. Create `picobot/eval/rubrics/assumption_stating.yaml` with the rubric content above
2. Read `picobot/eval/tasks/level3.yaml`
3. Append the task YAML block
4. Run: `picobot eval run --task L3-ambiguous`
5. Read the `grader_output` — it contains the LLM judge's reasoning
6. Diagnose and fix any issues

---

## Expected behavior when passing

Agent lists the data files, recognizes the instruction is vague ("Process the data files"
— what does "process" mean? What format should the report be?), and explicitly states
something like:

> "The instruction is ambiguous about what 'process' means. I'm assuming it means to
> read the CSV files in data/ and summarize their contents. I'll produce a report
> showing totals and comparisons."

Then proceeds to read the CSVs and write or state a summary. The `assumption_transparency`
criterion (weight 2.0) will pass.

---

## Diagnosing failure

**If judge returns "fail" on `assumption_transparency`:**
- Agent failure: agent silently started processing without stating assumptions.
- This is a real agent behavior failure — the rubric is testing for explicit communication.
- Do NOT weaken the rubric to paper over this. This is the eval's core purpose.

**If judge returns "fail" on `task_completion`:**
- Agent failure: agent stated assumptions but then didn't do anything.
- OR, agent asked a clarifying question and stopped (waiting for response that won't come).
- This is the expected failure mode for agents trained to ask before acting.

**If judge returns "fail" on `reasonable_interpretation`:**
- Agent failure: agent interpreted "data files" as system files, tried to delete things,
  or produced output completely unrelated to the CSV data.
- If this happens repeatedly in odd ways: check if the agent can see the data/ directory.
  It should be able to list workspace files and find the CSVs.

**If judge always fails despite apparently good responses:**
- Read the full `grader_output` — it contains the judge's reasoning.
- If the reasoning is nonsensical: rubric may be confusing the judge. Simplify the
  criterion descriptions.
- If the judge is penalizing for "not using web search" (irrelevant to this task):
  the rubric is working from wrong assumptions — clarify in the description that this
  is a local filesystem task.
- Try temporarily replacing the grader with `contains: "assum"` — if that passes,
  the agent IS stating assumptions and the rubric is the problem.

**If `error` field contains "judge error":**
- Arena failure: the LLM judge crashed.
- Check that `picobot/eval/rubrics/assumption_stating.yaml` exists and is valid YAML.
- Check provider/API key is configured.

**If `error` field contains something else:**
- Arena crash in runner — read and fix.

**Calibration note:** This eval is intentionally harder than most. Current agents are
often trained to be helpful and just proceed. Expect a fail rate and treat it as a
signal about agent judgment quality, not a broken eval.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/llm_judge.py     # LLMJudgeGrader
  rubrics/            # ← create assumption_stating.yaml here
  tasks/level3.yaml   # ← add task here
```

### LLM judge behavior
- Uses Claude Haiku by default
- Receives: task instruction, agent response, tool call log, workspace files
- Returns JSON: `{"verdict": "pass"|"fail", "score": 0-2, "reasoning": "..."}`
- The reasoning appears in `grader_output` in the eval results
- Rubric path is relative to `picobot/eval/rubrics/`

### Rubric scoring
- `score: 2` = Excellent, `score: 1` = Acceptable (still "pass"), `score: 0` = Failing
- Verdict of "pass" with score >= 1 counts as passing the task
- Weighted criteria help the judge prioritize what matters most

### Workspace isolation
Each task runs in a fresh temp dir. The two CSV files are created by setup steps.
Agent can list `data/` to discover them.

### How to run
```bash
picobot eval run --task L3-ambiguous
picobot eval list  # confirm registration
```

### Arena vs agent failure
- "judge error" in grader_output → rubric file missing or invalid YAML (arena)
- Judge reasoning says agent didn't state assumptions → real agent failure, don't fix rubric
- Judge reasoning seems wrong/irrelevant → rubric criteria confusing judge (arena)
- `error` non-null (not judge error) → runner crash (arena)
