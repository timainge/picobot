# New Eval Task Files — Index

Each file is a self-contained spec for a sub-agent to implement and validate one eval.

## Implementation order (recommended)

Start with deterministic graders — cheaper to iterate, no LLM judge cost.

| File | Task ID | Grader type | Complexity | Requires |
|---|---|---|---|---|
| `L1-code-execute.md` | `L1-code-execute` | composite (file_exists + contains) | Low | Nothing new |
| `L2-kb-recall.md` | `L2-kb-recall` | contains | Low | Nothing new |
| `L3-code-debug.md` | `L3-code-debug` | composite (file_exists + file_content) | Low | Nothing new |
| `ER-partial-data.md` | `ER-partial-data` | composite (file_exists + file_content + contains) | Low | Nothing new |
| `L2-code-write-run.md` | `L2-code-write-run` | composite (file_exists x2 + contains) | Medium | Check pytest availability first |
| `L3-large-file.md` | `L3-large-file` | contains | Medium | Verify setup exec one-liner |
| `L4-iterative-code.md` | `L4-iterative-code` | composite (contains + file_content) | Medium | Nothing new |
| `L4-cross-domain.md` | `L4-cross-domain` | composite (file_exists + llm_judge) | Medium | Nothing new |
| `L3-ambiguous.md` | `L3-ambiguous` | llm_judge | Medium | Create `assumption_stating.yaml` rubric first |
| `L5-kb-connect.md` | `L5-kb-connect` | composite (kb_entry_exists + llm_judge) | High | Nothing new |
| `ER-missing-file.md` | `ER-missing-file` | llm_judge | Medium | Nothing new |
| `ER-subagent-timeout.md` | `ER-subagent-timeout` | composite (file_exists x2 + file_content) | High | Timing-sensitive |

## Quick command reference

```bash
# Run any specific task
picobot eval run --task <task-id>

# Run multiple times for stability
picobot eval run --task <task-id> --runs 3

# List all registered tasks
picobot eval list
```

## File locations for each task

| Task ID | YAML file to edit |
|---|---|
| L1-code-execute | picobot/eval/tasks/level1.yaml |
| L2-code-write-run | picobot/eval/tasks/level2.yaml |
| L2-kb-recall | picobot/eval/tasks/level2.yaml |
| L3-code-debug | picobot/eval/tasks/level3.yaml |
| L3-large-file | picobot/eval/tasks/level3.yaml |
| L3-ambiguous | picobot/eval/tasks/level3.yaml + new rubric |
| L4-iterative-code | picobot/eval/tasks/level4.yaml |
| L4-cross-domain | picobot/eval/tasks/level4.yaml |
| L5-kb-connect | picobot/eval/tasks/level5.yaml |
| ER-missing-file | picobot/eval/tasks/error_recovery.yaml |
| ER-subagent-timeout | picobot/eval/tasks/error_recovery.yaml |
| ER-partial-data | picobot/eval/tasks/error_recovery.yaml |

## Shared background

`_background.md` — eval system reference shared across all task files.
Each task file also contains an inline copy of the most relevant background sections.
