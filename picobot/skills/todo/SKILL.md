---
name: todo
description: Track multi-step and sequential tasks via workspace TODO.md
metadata: "{}"
---

# Todo List

Use `TODO.md` in the workspace root to track tasks that span multiple turns or involve sequential steps.

## When to use

- Multi-step tasks (e.g. "refactor module X" with several sub-steps)
- Sequential work where order matters
- Tasks that may span multiple conversation turns
- Anything you need to remember to finish later

Do NOT use for one-off questions or single-step tasks.

## File format

```markdown
## Task Title

- [ ] First step
- [ ] Second step
- [x] Completed step
```

Each task is a `## heading` with `- [ ]` checkbox items underneath.

## Workflow

1. **Starting a task**: `read_file` the TODO.md, then `edit_file` to add a new `## heading` with steps.
2. **Completing a step**: `edit_file` to change `- [ ]` to `- [x]`.
3. **Finishing a task**: When all items under a heading are checked, remove the entire section.
4. **Checking status**: `read_file` the TODO.md to see what's pending.

Keep the file clean -- remove completed task sections promptly.
