# Eval System — Status & Plan

Last updated: 2026-02-27

## Current State

### Task Suite

31 tasks across 7 files, 6 difficulty levels plus error recovery:

| Level | Tasks | Grader types | Description |
|-------|-------|-------------|-------------|
| L1 | 6 | exact_match, contains, file_content | Single-step: web fact, read file, shell cmd, KB search, write file, list dir |
| L2 | 4 | llm_judge, exact_match, file_content, composite | Multi-step: multi-web, multi-file, shell pipeline, KB CRUD |
| L3 | 5 | composite, kb_entry_exists | Multi-tool workflows: web-to-file, fetch-to-KB, CSV transform, config-driven, KB augment |
| L4 | 3 | composite (llm_judge + file checks) | Research/analysis: framework comparison, code audit, data pipeline |
| L5 | 4 | composite (llm_judge + file checks) | Complex orchestration: project setup, multi-phase research, system diagnostic, scripting |
| L6 | 2 | composite (llm_judge + file checks) | Sub-agent coordination: parallel research, monitoring pipeline |
| ER | 2 | llm_judge, composite | Error recovery: 404 fallback, malformed input |

Missing: no L1 task for basic math/reasoning, no L2 task for KB update (only create+verify), no ER task for tool timeout/rate-limit recovery.

### Graders

7 types implemented: `exact_match`, `contains`, `file_exists`, `file_content`, `kb_entry_exists`, `llm_judge`, `composite`.

4 rubrics for llm_judge: `tool_grounded`, `research_report`, `data_synthesis`, `error_recovery`.

### Latest Baseline (2026-02-27)

- **Pass rate: 100.0%** (26/26 tasks)
- 0 failures
- Cost per full run: ~$0.11
- Mean task time: 25.0s

Previous baseline (2026-02-26): 73.1% (19/26). All 7 failures were framework grading bugs, not agent deficiencies.

### Fixes Applied (2026-02-27)

Three framework bugs fixed — no agent behavior changes, no workspace doc edits:

1. **Subprocess eval import fix** — `_subprocess_eval.py` imported `picobot.providers.litellm` (doesn't exist) instead of `picobot.providers.litellm_provider`. This broke every improve loop re-eval, making candidates always score 0%.

2. **Tool call log forwarding to LLM judge** — The `tool_grounded` rubric asks the judge to verify tool usage, but the judge only received the agent's text response (`AgentResult.__str__()` → `self.response`). The agent was calling tools correctly; the framework discarded the evidence. Fix:
   - `AgentResult` gained a `tool_call_log: list[dict]` field (tool name, args, truncated result)
   - Agent loop populates it after each tool execution
   - `LLMJudgeGrader` formats it as a `## Tool Call Log` section in the judge prompt
   - Judge system prompt updated to use tool call log as ground truth for tool usage criteria
   - Verified: L2-multi-web flipped from FAIL to PASS with no other changes

3. **Workspace file content forwarding to LLM judge** — The remaining 6 failures (L4/L5/L6) all use composite graders with `file_exists` + `llm_judge`. The `file_exists` checks pass in every case — the agent writes files correctly. But the `llm_judge` couldn't read those files to evaluate content quality. Fix:
   - `LLMJudgeGrader` extracts `~/workspace/<path>` references from `task.instruction`
   - Reads matching files from the eval workspace (up to 4KB each)
   - Injects content as `## Workspace Output Files` section in the judge prompt
   - Judge system prompt updated to use file contents as primary evidence for content quality
   - Instruction path normalization: `~/workspace/` substituted to temp path so judge sees same paths as agent
   - Verified: L4-data-pipeline flipped from FAIL to PASS — judge correctly verified computed averages

**Expected impact:** All 7 failures were framework/grading bugs, not picobot deficiencies. The agent performed correctly in every case (files exist, content is complete). A new baseline run should show ~100% pass rate.

### Failure Analysis (2026-02-27)

Comprehensive audit of all 7 failures from the 73.1% baseline. **All 7 are framework bugs.**

| Task | Level | Agent behavior | file_exists | llm_judge | Root cause |
|------|-------|---------------|-------------|-----------|------------|
| L2-multi-web | 2 | Called web_search, correct answer | N/A | FAIL | Judge couldn't see tool calls |
| L4-comparison-report | 4 | Wrote 9,820-byte report | PASS | FAIL | Judge couldn't read file |
| L4-code-audit | 4 | Read 3 files, wrote 8,803-byte audit | PASS | FAIL | Judge couldn't read file |
| L4-data-pipeline | 4 | Read CSV, computed averages, wrote report | PASS | FAIL | Judge couldn't read file |
| L5-multi-phase-research | 5 | 17+ web fetches, wrote 7,248-byte report | PASS | FAIL | Judge couldn't read file |
| L5-system-diagnostic | 5 | Ran shell cmds + web search, wrote diagnostic | PASS | FAIL | Judge couldn't read file |
| L6-parallel-research | 6 | Spawned 3 sub-agents, aggregated findings | PASS | FAIL | Judge couldn't read file |

The original diagnosis classified all 7 as TOOL_MISUSE — which was itself correct given what the diagnosis could see (agent responses that don't show work). But the underlying cause was the eval framework not providing enough evidence to the judge, not the agent failing to use tools properly.

### Improve Loop Status

One full improve run attempted (2026-02-26). Claude Code made edits to AGENTS.md, IDENTITY.md, SOUL.md, USER.md, and filesystem.py, but re-eval showed **no improvement** (candidate scored 0%). The loop stopped after 1 iteration.

**Root cause identified (2026-02-27):** `_subprocess_eval.py` had a wrong import path (`from picobot.providers.litellm` instead of `from picobot.providers.litellm_provider`). This caused every subprocess re-eval to fail immediately with `ModuleNotFoundError`, producing a 0% candidate score regardless of what changes Claude Code made. The loop then correctly discarded the "regression". Fix verified — subprocess eval now runs and produces valid results.

## Observations

### What's working well

- **L1 tasks are solid** — 6/6 pass. Basic tool dispatch, file I/O, and KB search all work.
- **Diagnosis is accurate** — The LLM classifier correctly identifies TOOL_MISUSE as the dominant category and points to the right fix targets.
- **Grader coverage is good** — Deterministic graders for simple tasks, llm_judge with rubrics for open-ended tasks, composite for multi-criteria.
- **Tool call log forwarding works** — `AgentResult.tool_call_log` captures `{tool, args, result_preview}` for each call during the loop. The LLM judge receives this as a `## Tool Call Log` section, so rubrics like `tool_grounded` can evaluate actual tool usage rather than relying on the agent to self-report. Confirmed: L2-multi-web went from FAIL to PASS with this change alone.
- **Eval-improve architecture is sound** — Worktree isolation, subprocess eval with PYTHONPATH override, workspace overlay, and the skill-based Claude Code invocation are well-designed.

### What needs attention

1. **~~Subprocess eval reliability~~** (RESOLVED) — The import path bug (`litellm` vs `litellm_provider`) in `_subprocess_eval.py` caused the 0% candidate score. Fixed and verified end-to-end: subprocess produces valid JSON results, LLM judge grades correctly.

2. **~~Workspace path confusion~~** (RESOLVED) — Originally thought the agent was writing to wrong paths. Investigation showed `file_exists` graders pass for all tasks — files are in the right place. The issue was the LLM judge seeing `~/workspace/` in the instruction but temp paths in the agent response, creating a false mismatch signal. Fixed by: (a) substituting `~/workspace/` in the instruction passed to the judge, and (b) providing actual file contents so the judge evaluates content rather than paths.

3. **Improve loop prompt quality** — The Claude Code prompt is comprehensive but may overwhelm Sonnet. The 7 simultaneous failures (all TOOL_MISUSE) could be addressed with a single workspace doc edit, but the prompt doesn't prioritize or batch by root cause.

4. **No regression guard** — Running `picobot eval improve --auto-accept` could accept changes that improve L3 but regress L1. The comparison logic detects this (verdict="mixed") but auto-accept doesn't distinguish.

5. **LLM judge cost** — Every llm_judge task adds a grading API call. At scale (many runs, many iterations), judge costs could exceed agent costs. The judge uses Haiku which helps, but composite graders with multiple llm_judge sub-graders multiply this.

## Proposed Next Steps

### Near-term (unblock the improve loop)

1. ~~**Verify subprocess eval end-to-end**~~ (DONE) — Import bug fixed, subprocess verified with `--task L2-multi-web`.

2. **Batch diagnosis by root cause** — Instead of sending all 7 failures to Claude Code at once, group by `fix_target` and `category`. The two root causes (path confusion, unsurfaced results) each need one targeted edit, not seven separate fixes.

3. ~~**Fix the workspace path issue at source**~~ (SUPERSEDED) — The "wrong file paths" diagnosis was incorrect. All `file_exists` graders pass — the agent writes to the correct workspace location. The failures were the LLM judge not being able to read files and seeing path mismatches. Both fixed at the framework level.

4. ~~**Add tool_grounded guidance to SOUL.md**~~ (SUPERSEDED) — The tool_grounded failures were caused by the judge not receiving tool call data, not by the agent failing to cite tools. Fixed at the framework level by wiring `tool_call_log` through to the judge prompt. SOUL.md guidance is no longer needed for this failure class.

### Medium-term (eval suite hardening)

5. **Add pass-rate targets per level** — Define expected pass rates (L1: 95%+, L2: 85%+, L3: 70%+, L4: 50%+, L5: 30%+, L6: 10%+) and have the runner report per-level breakdowns. This makes it clear where effort should focus.

6. **Multi-run stability** — Run each task k=3 times and report `pass@k` vs `pass_all_k`. Flaky tasks (pass sometimes) indicate non-determinism that workspace doc changes can't fix — those need tool or loop fixes.

7. **Cost tracking in iterations.jsonl** — The `IterationRecord` has a `cost_usd` field but it's never populated. Track agent cost + judge cost per iteration to monitor improve loop economics.

8. **Improve loop: prioritise cheapest fixes first** — Workspace doc edits are free and reversible. Tool code changes are riskier. The improve loop should attempt workspace-only fixes first, then escalate to code changes only if workspace fixes plateau.

### Longer-term (eval as CI gate)

9. **CI integration** — Run L1–L3 on every PR (~$2–5, <5 min). Block merge on L1 regression. Warn on L2–L3 regression. Full suite (L1–L6) on merge to main.

10. **Baseline pinning** — Save a blessed baseline after each accepted improvement. The compare command already supports this (`save_baseline` / `compare_baseline`), but there's no workflow for promoting a candidate to the blessed baseline.

11. **Task contribution guide** — Document how to add new eval tasks: YAML schema, grader selection, setup steps, expected difficulty calibration. Make it easy to add tasks for new tools or capabilities without touching Python code.
