---
name: eval-improve
description: >
  Analyze eval failure diagnosis and make targeted improvements to picobot
  workspace files and tool implementations. Given structured diagnosis JSON
  with failure categories and fix targets, make the minimum edits needed
  to address each diagnosed issue.
---

# Eval Improve Skill

You are given a diagnosis JSON describing eval failures. Your job is to make the
minimum targeted edits to fix the diagnosed issues, then summarize what you changed.

## Input

The diagnosis JSON is passed as your input context. It has this structure:

```json
{
  "run_id": "...",
  "pass_rate": 0.83,
  "failures": [
    {
      "task_id": "L1-write-file",
      "category": "TOOL_MISUSE",
      "summary": "Agent used write_file with wrong path",
      "fix_target": "TOOLS.md",
      "fix_suggestion": "Add rule: always use ~/workspace/ prefix for file operations",
      "tool_trace_summary": "...",
      "agent_response": "..."
    }
  ]
}
```

Each failure has:
- `task_id` — which eval task failed
- `category` — failure classification (PROMPT_GAP, TOOL_MISUSE, TOOL_BUG, PLANNING_ERROR, HALLUCINATION, CONTEXT_MISSING, FORMAT_MISMATCH, TIMEOUT)
- `summary` — human-readable description of what went wrong
- `fix_target` — which file to edit (see target resolution below)
- `fix_suggestion` — specific suggested fix

## Process

1. Parse the diagnosis JSON from your input.
2. **Understand context first**: Read the target files and any related files to understand how
   they currently work and what role they play in the system. Don't edit blind.
3. Group failures by `fix_target` so you make one pass per file.
4. For each target file:
   a. Resolve the target to an actual file path (see Target Resolution).
   b. Read the file.
   c. Make the minimum edit needed to address all failures targeting that file.
   d. If the file is a `.py` file, run `ruff check --fix` on it after editing.
5. Before finalizing, review each change: would this improvement make sense to someone
   who has never seen the eval tasks? If not, generalize it.
6. After all edits, print the structured summary (see Output).

## Target Resolution

Map each `fix_target` value to a file path. The prompt that invokes you will
specify the exact workspace path — look for the "File path overrides" section.
By default workspace files are at `.eval-workspace/` relative to your cwd.

| fix_target pattern | Default file path |
|---|---|
| `AGENTS.md` | `.eval-workspace/AGENTS.md` |
| `TOOLS.md` | `.eval-workspace/TOOLS.md` |
| `SOUL.md` | `.eval-workspace/SOUL.md` |
| `IDENTITY.md` | `.eval-workspace/IDENTITY.md` |
| `USER.md` | `.eval-workspace/USER.md` |
| `tool:{name}` | `picobot/agent/tools/{name}.py` |
| `tool_schema:{name}` | `picobot/agent/tools/{name}.py` (the JSON schema dict within the file) |
| `context` | `picobot/agent/context.py` |
| `eval_task:{id}` | `picobot/eval/tasks/level{N}.yaml` (extract level from the task id prefix) |

If a `fix_target` does not match any of these patterns, skip it and note it in the summary.
Always check the "File path overrides" section in your prompt for the authoritative paths.

## Edit Rules by Target Type

### Workspace files (AGENTS.md, TOOLS.md, SOUL.md, USER.md, IDENTITY.md)

Location: `.eval-workspace/{filename}` (or as specified in the "File path overrides" prompt section)

- Add or refine rules. Do NOT rewrite the whole file.
- Keep additions concise: 1-3 lines per rule.
- Place new rules in the most relevant existing section.
- If no existing section fits, add a short new section at the end.
- Use the same formatting style as the rest of the file (headings, bullet points, etc.).

### Tool implementations (fix_target = `tool:{name}`)

Location: `picobot/agent/tools/{name}.py`

- Fix the specific bug or add the specific guard described in `fix_suggestion`.
- Do NOT refactor surrounding code.
- Do NOT rename variables or reorganize imports beyond what is needed for the fix.
- After editing, run: `ruff check --fix picobot/agent/tools/{name}.py`

### Tool JSON schemas (fix_target = `tool_schema:{name}`)

Location: `picobot/agent/tools/{name}.py` (the schema/parameters dict)

- Improve parameter descriptions to prevent the misuse described in the diagnosis.
- Do NOT change parameter names (they must remain camelCase per project convention).
- Do NOT change parameter types or add/remove parameters.

### System prompt assembly (fix_target = `context`)

Location: `picobot/agent/context.py`

- Only edit if the diagnosis specifically identifies a context assembly issue.
- Make minimal changes to section ordering or inclusion logic.
- Do NOT restructure the prompt assembly.

### Eval task definitions (fix_target = `eval_task:{id}`)

Location: `picobot/eval/tasks/level{N}.yaml`

- ONLY edit when the failure category is `FORMAT_MISMATCH`.
- Loosen the grader (e.g., change `exact_match` to `contains`), never weaken the task itself.
- Never change the task instruction text.
- If the category is anything other than `FORMAT_MISMATCH`, skip the edit and note why.

## Forbidden Files

Never edit any of these files regardless of what the diagnosis says:

- `picobot/eval/runner.py`
- `picobot/eval/graders/*`
- `picobot/eval/schema.py`
- `picobot/eval/diagnose.py`
- `picobot/eval/improve.py`
- `picobot/eval/baseline.py`
- `picobot/cli/commands.py`
- `picobot/agent/loop.py` (unless `fix_target` is literally `loop`)

If a `fix_target` resolves to a forbidden file, skip it and note in the summary:
"Skipped {fix_target}: forbidden file."

## Output

After all edits are complete, print a structured summary in this exact format:

```
## Changes Made

- **{file}**: {description of change} (fixes {task_id} {category})
- **{file}**: {description of change} (fixes {task_id} {category})
```

If any fixes were skipped, add a section:

```
## Skipped

- **{task_id}**: {reason for skipping}
```

Examples:

```
## Changes Made

- **TOOLS.md**: Added rule to always use ~/workspace/ prefix for file paths (fixes L1-write-file TOOL_MISUSE)
- **picobot/agent/tools/filesystem.py**: Added path normalization in write_file (fixes L2-multi-file TOOL_BUG)

## Skipped

- **L3-eval-runner**: fix_target "runner.py" is a forbidden file
```

## Principles

- **General-purpose fixes only.** Every change must improve the agent for all users and
  scenarios, not just the failing eval task. Ask yourself: "Would this make sense if I
  didn't know the eval existed?" If not, reframe or skip it.
- **No overfitting.** Never add task-specific hacks, hardcoded responses, or special-case
  logic that only helps pass a particular test. The eval tests are samples of real usage —
  fix the underlying capability gap, not the test case.
- **Understand before editing.** Read the target file and its surrounding context before
  making changes. Understand what exists and why before adding or modifying.
- One conceptual change per file. If multiple failures target the same file, combine them into one coherent edit, but keep it focused.
- Minimum viable fix. Do not over-engineer or add speculative improvements.
- If a `fix_suggestion` is unclear or seems risky, skip it and explain why in the Skipped section.
- Prefer workspace file edits (cheap and reversible) over code changes (higher risk).
- When editing workspace docs, write instructions that read naturally as agent guidance,
  not as responses to specific test failures.
- Do not create new files. Only edit existing ones.
- Do not add tests. The eval loop itself validates whether the fix works.
