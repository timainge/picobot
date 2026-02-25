# Eval-and-Improve Loop

Automated improvement loop where Claude Code acts as the improvement agent. Runs evals, diagnoses failures, makes targeted edits on a worktree, re-evals, and proposes improvements only if results improve.

## Overview

```
 picobot eval improve --level 1 --runs 3 --max-tries 5
 │
 ├─ 1. BASELINE    picobot eval run  →  baseline.json
 │
 ├─ 2. DIAGNOSE    picobot eval diagnose baseline.json  →  diagnosis.json
 │                  (LLM classifies each failure, suggests fix targets)
 │
 ├─ 3. IMPROVE     Claude Code skill on git worktree
 │                  reads diagnosis, edits workspace files / tool code
 │
 ├─ 4. RE-EVAL     picobot eval run (on worktree)  →  candidate.json
 │
 ├─ 5. COMPARE     picobot eval compare baseline.json candidate.json
 │                  ├─ better  →  propose diff to user for acceptance
 │                  └─ worse   →  discard worktree, try again
 │
 └─ 6. LOOP        repeat 2-5 up to --max-tries
```

## Mode

**Headless single-message** for all eval runs. The eval runner already creates `AgentLoop` instances with `process_direct()` in isolated temp workspaces — no REPL, no streaming. Claude Code drives the outer loop.

## New CLI Commands

### `picobot eval diagnose`

Analyzes eval results and produces structured failure diagnosis.

```bash
picobot eval diagnose results.json [--output diagnosis.json]
```

**Input**: `EvalSuiteResult` JSON from `eval run`.

**Process**:
1. Load result JSON
2. For each failed task:
   - Load the task definition (instruction, grader config, expected)
   - Load the session log from `~/.picobot/data/logs/eval:{task_id}.jsonl`
   - Send task + agent response + tool trace + grader output to LLM judge
3. Classify each failure and suggest a fix target

**Output** (`diagnosis.json`):
```json
{
  "run_id": "abc123",
  "timestamp": "2026-02-25T...",
  "pass_rate": 0.83,
  "failures": [
    {
      "task_id": "L2-multi-file",
      "category": "TOOL_MISUSE",
      "summary": "Agent used write_file with wrong path — wrote to /tmp instead of workspace",
      "fix_target": "TOOLS.md",
      "fix_suggestion": "Add rule: always use ~/workspace/ prefix for file operations",
      "tool_trace_summary": "read_file(data/input.txt) → write_file(/tmp/output.txt)",
      "agent_response": "..."
    }
  ],
  "category_counts": {
    "TOOL_MISUSE": 2,
    "PROMPT_GAP": 1
  }
}
```

**Failure categories**:
| Category | Meaning | Typical fix target |
|----------|---------|-------------------|
| `PROMPT_GAP` | Instructions didn't guide correctly | AGENTS.md, SOUL.md |
| `TOOL_MISUSE` | Wrong tool or wrong parameters | TOOLS.md, tool JSON schemas |
| `TOOL_BUG` | Tool returned incorrect results | `picobot/agent/tools/*.py` |
| `PLANNING_ERROR` | Flawed multi-step plan | AGENTS.md (add planning heuristics) |
| `HALLUCINATION` | Fabricated info instead of using tools | AGENTS.md, SOUL.md |
| `CONTEXT_MISSING` | Lacked necessary context | IDENTITY.md, KB README |
| `FORMAT_MISMATCH` | Correct answer, wrong format for grader | Eval task YAML (loosen grader) |
| `TIMEOUT` | Ran out of time/iterations | Config or task timeout |

**Implementation**: `picobot/eval/diagnose.py` (~150 lines). Reuses the existing `LLMJudgeGrader` pattern (provider + model + structured JSON response).

### `picobot eval compare`

Standalone comparison of two result files. (The `--baseline` flag on `eval run` does this inline, but a standalone command is needed for the automated loop.)

```bash
picobot eval compare baseline.json candidate.json [--format json|text]
```

**Output**: Uses existing `compare_baseline()` from `baseline.py`. JSON mode adds a machine-readable `verdict` field:

```json
{
  "verdict": "improved",
  "regressions": 0,
  "improvements": 2,
  "unchanged": 4,
  "baseline_pass_rate": 0.67,
  "candidate_pass_rate": 0.83,
  "net_change": "+2 tasks"
}
```

Verdicts: `improved` (net gains, no regressions), `regressed` (any regression), `mixed` (gains + regressions), `unchanged`.

**Implementation**: ~40 lines in `commands.py`, wraps existing `compare_baseline()`.

### `picobot eval improve`

The orchestrator. This is the command the user runs.

```bash
picobot eval improve [--level 1] [--runs 3] [--max-tries 5] [--output-dir results/]
```

**Process**:

```
1. Run baseline eval
     picobot eval run --level L --runs K --output {out}/baseline.json --save-baseline {out}/baseline.json

2. For try = 1..max-tries:
   a. Diagnose failures
        picobot eval diagnose {out}/baseline.json --output {out}/diag-{try}.json

   b. If no failures → done (100% pass rate)

   c. Create git worktree
        git worktree add .worktrees/eval-improve-{try} -b eval-improve-{try}

   d. Invoke Claude Code improvement skill on worktree
        claude -p "$(cat {out}/diag-{try}.json)" \
          --skill eval-improve \
          --workdir .worktrees/eval-improve-{try}

      The skill reads the diagnosis and makes targeted edits.
      Constrained to editing only the fix targets identified in the diagnosis.

   e. Re-eval on worktree
        picobot eval run --level L --runs K --output {out}/candidate-{try}.json
        (with workspace pointing to worktree)

   f. Compare
        picobot eval compare {out}/baseline.json {out}/candidate-{try}.json --format json

   g. Decision:
        improved  → save worktree diff, prompt user: "Accept these changes? [y/n/diff]"
                     if accepted: merge worktree to main, update baseline
                     if rejected: discard worktree
        regressed → discard worktree, log reason, continue to next try
        unchanged → discard worktree, continue

   h. Clean up worktree
        git worktree remove .worktrees/eval-improve-{try}

3. Print iteration summary
```

**Implementation**: `picobot/eval/improve.py` (~200 lines) + CLI command in `commands.py`.

This command does NOT need to be fully autonomous. It shells out to Claude Code for the improvement step and pauses for user acceptance. The user watches the loop in their terminal.

## Claude Code Skill: `eval-improve`

Located at `.claude/skills/eval-improve/SKILL.md`. This is what Claude Code executes during step 2d.

```yaml
---
name: eval-improve
description: >
  Analyze eval diagnosis and make targeted improvements to picobot workspace
  files and tool implementations to fix identified failures.
---
```

**Skill instructions** (summary — full content in SKILL.md):

1. Read the diagnosis JSON passed as input
2. Group failures by `fix_target`
3. For each fix target, read the current file
4. Make the minimum edit needed to address the diagnosed issue
5. Rules:
   - Only edit files named in `fix_target` fields
   - One conceptual change per file (don't overhaul)
   - For workspace files (AGENTS.md, TOOLS.md, etc.): add/refine rules, not rewrite
   - For tool code: fix the specific bug, add the specific guard
   - For eval tasks: only loosen grader if `FORMAT_MISMATCH` — never weaken the task
   - Never change the eval runner, graders, or schema (those are infrastructure)
6. After edits, run `ruff check --fix` on any modified `.py` files
7. Summarize what was changed and why

**What the skill can edit** (allowlist):

| Fix target | File(s) |
|------------|---------|
| `AGENTS.md` | `~/.picobot/workspace/AGENTS.md` |
| `TOOLS.md` | `~/.picobot/workspace/TOOLS.md` |
| `SOUL.md` | `~/.picobot/workspace/SOUL.md` |
| `IDENTITY.md` | `~/.picobot/workspace/IDENTITY.md` |
| `USER.md` | `~/.picobot/workspace/USER.md` |
| `tool:{name}` | `picobot/agent/tools/{name}.py` |
| `context` | `picobot/agent/context.py` |
| `eval_task:{id}` | `picobot/eval/tasks/{level}.yaml` |
| `tool_schema:{name}` | JSON schema in `picobot/agent/tools/{name}.py` |

## Iteration Log

Each run of `eval improve` appends to `{output-dir}/iterations.jsonl`:

```json
{
  "iter": 1,
  "timestamp": "2026-02-25T10:30:00Z",
  "baseline_pass_rate": 0.67,
  "candidate_pass_rate": 0.83,
  "verdict": "improved",
  "accepted": true,
  "changes": [
    {"file": "TOOLS.md", "summary": "Added workspace path rule for write_file"},
    {"file": "picobot/agent/tools/filesystem.py", "summary": "Added path normalization"}
  ],
  "failures_diagnosed": 2,
  "categories": {"TOOL_MISUSE": 1, "PROMPT_GAP": 1},
  "cost_usd": 0.12
}
```

This gives the hill-climbing trajectory. Plot `pass_rate` over iterations to see convergence.

## Worktree Strategy

Git worktrees provide real isolation without copying the repo:

```bash
# Create (branched from current HEAD)
git worktree add .worktrees/eval-improve-1 -b eval-improve-1

# Claude Code operates inside .worktrees/eval-improve-1/
# All edits are on the eval-improve-1 branch

# If accepted: merge
git merge eval-improve-1

# Always clean up
git worktree remove .worktrees/eval-improve-1
git branch -d eval-improve-1  # or -D if discarding
```

The worktree contains a full working copy. The eval runner creates its own temp workspaces inside it for task isolation, so there's no conflict.

**Key detail**: When running eval on a worktree, the picobot *code* (tools, runner) comes from the worktree, but the agent's `~/.picobot/workspace/` files are separate. For workspace file changes to take effect in eval, the eval runner needs to use the worktree's workspace files. Two options:

- **Option A**: Copy workspace files from worktree into the eval runner's temp workspace during setup. The runner already creates temp workspaces — just seed them with the worktree's bootstrap files.
- **Option B**: Point picobot config at the worktree's workspace directory.

Option A is cleaner — add a `--workspace-overlay` flag to `eval run` that copies bootstrap files into each task's temp workspace.

## File Inventory

### New files

| File | Lines (est.) | Purpose |
|------|-------------|---------|
| `picobot/eval/diagnose.py` | ~150 | Failure classification via LLM |
| `picobot/eval/improve.py` | ~200 | Orchestration loop |
| `.claude/skills/eval-improve/SKILL.md` | ~80 | Claude Code improvement skill |

### Modified files

| File | Change |
|------|--------|
| `picobot/cli/commands.py` | Add `eval diagnose`, `eval compare`, `eval improve` commands |
| `picobot/eval/runner.py` | Add `--workspace-overlay` support (seed temp workspaces with bootstrap files) |
| `picobot/eval/schema.py` | Add `DiagnosisResult`, `IterationRecord` models |
| `picobot/eval/baseline.py` | Add JSON-format output to `compare_baseline()` |

### Unchanged

| File | Why |
|------|-----|
| `picobot/eval/graders/*` | Infrastructure — not a tuning surface |
| `picobot/eval/tasks/*.yaml` | Only changed by the skill when `FORMAT_MISMATCH` diagnosed |
| `picobot/agent/loop.py` | The thing being evaluated — changed only via tool code edits |

## Implementation Order

1. **`picobot eval diagnose`** — the diagnostic LLM call. Can be tested standalone against existing eval results.
2. **`picobot eval compare`** — standalone comparison command. Thin wrapper around existing `compare_baseline()`.
3. **Workspace overlay in eval runner** — `--workspace-overlay` flag so worktree workspace files feed into eval.
4. **`.claude/skills/eval-improve/SKILL.md`** — the Claude Code skill that reads diagnosis and makes edits.
5. **`picobot eval improve`** — the orchestrator that ties it all together.
6. **Iteration logging** — append to `iterations.jsonl` after each try.

## Usage

```bash
# Full automated loop — L1 tasks, 3 runs each, up to 5 improvement attempts
picobot eval improve --level 1 --runs 3 --max-tries 5 --output-dir results/eval-improve/

# Watch it work:
#   [baseline] Running 6 tasks, 3 runs each...
#   [baseline] Pass rate: 83.3% (5/6)
#   [iter 1]   Diagnosing 1 failure...
#   [iter 1]   Category: TOOL_MISUSE (L1-write-file)
#   [iter 1]   Creating worktree...
#   [iter 1]   Claude Code improving TOOLS.md...
#   [iter 1]   Re-evaluating...
#   [iter 1]   Pass rate: 100.0% (6/6) — IMPROVED
#   [iter 1]   Changes:
#                TOOLS.md: Added rule to normalize workspace paths
#   [iter 1]   Accept changes? [y/n/diff] █

# Start from a higher level once L1 is solid
picobot eval improve --level 2 --runs 3 --max-tries 5

# Or run across all levels
picobot eval improve --runs 3 --max-tries 10
```

## Safeguards

- **Worktree isolation**: All changes on a branch, never touch main until accepted.
- **User gate**: Every improvement requires explicit acceptance. `diff` option shows exactly what changed.
- **Regression rejection**: If any previously-passing task regresses, the iteration is automatically discarded — no user prompt needed.
- **Edit allowlist**: The skill can only touch files in the allowlist. Cannot edit the eval infrastructure, runner, or graders.
- **Max-tries cap**: Loop terminates after N attempts even if not at 100%.
- **Cost tracking**: Each iteration logs LLM cost (diagnosis + improvement + re-eval). The orchestrator prints cumulative cost.
- **Diminishing returns detection**: If 3 consecutive iterations produce no improvement, stop early.
