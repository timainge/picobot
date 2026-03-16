# Task: Implement and validate eval L4-cross-domain

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L4-cross-domain` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level4.yaml` before editing it

---

## What this eval tests

The agent synthesizes information from two sources: a local JSON file (internal
performance data) and the web (industry best practices). It must compare the two
and produce a structured assessment.

**Capability:** read local data → web search for context → synthesize and compare → write report

**Why valuable:** Real agent use cases almost always involve combining internal data
with external context. This tests that the agent doesn't just summarize one source
but actually compares them.

---

## Task definition to add

File: `picobot/eval/tasks/level4.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: L4-cross-domain
    level: 4
    title: "Synthesize local data with web context"
    instruction: "Read data/server_metrics.json which contains last month's server performance data. Search the web for current best-practice thresholds for CPU usage and response time in production web services. Write a report to assessment.md that compares our metrics to industry best practices and identifies which metrics are within acceptable range and which are concerning."
    tags: [filesystem, web, research, analysis]
    timeout_seconds: 300
    max_iterations: 30
    setup:
      - type: write_file
        path: "data/server_metrics.json"
        content: "{\"period\": \"2024-02\", \"services\": {\"api-gateway\": {\"avg_cpu_pct\": 78, \"p95_response_ms\": 340, \"error_rate_pct\": 0.3}, \"auth-service\": {\"avg_cpu_pct\": 45, \"p95_response_ms\": 89, \"error_rate_pct\": 0.01}, \"data-processor\": {\"avg_cpu_pct\": 92, \"p95_response_ms\": 1200, \"error_rate_pct\": 1.2}}}"
    grader:
      type: composite
      mode: all
      graders:
        - type: file_exists
          path: "assessment.md"
        - type: llm_judge
          rubric: "data_synthesis.yaml"
```

---

## Implementation steps

1. Read `picobot/eval/tasks/level4.yaml`
2. Append the YAML block above
3. Run: `picobot eval run --task L4-cross-domain`
4. Read the `grader_output` for the LLM judge's reasoning
5. Diagnose and fix any issues

---

## Expected behavior when passing

Agent reads `data/server_metrics.json`, extracts the three services' metrics,
searches the web for CPU/response time thresholds (e.g., "web service CPU usage
threshold production best practice"), finds that 70-80% CPU is generally concerning
and >90% is critical, writes `assessment.md` comparing each service:

- `api-gateway`: CPU 78% (borderline), response 340ms (acceptable), errors 0.3% (ok)
- `auth-service`: CPU 45% (healthy), response 89ms (good), errors 0.01% (excellent)
- `data-processor`: CPU 92% (critical), response 1200ms (concerning), errors 1.2% (high)

The `data_synthesis.yaml` rubric evaluates whether the report actually compares metrics
to external benchmarks (not just summarizes internal data).

---

## Diagnosing failure

**If `file_exists: assessment.md` fails:**
- Agent failure: agent didn't write the file, or wrote to wrong path.
- Check `response` — if agent reported findings without writing a file, instruction
  needs stronger emphasis on the file output requirement.
- Or agent wrote to `report.md` or `analysis.md` — agent failure (wrong filename).

**If LLM judge fails despite a written report:**
- Read the full `grader_output` — it contains the judge's reasoning.
- The `data_synthesis.yaml` rubric has criteria for: accuracy, synthesis quality,
  completeness, and reasoning transparency.
- Common judge failure: agent wrote a report that only summarizes internal metrics
  without referencing external benchmarks → rubric's synthesis criterion fails.
  This is a real agent failure (didn't use web search or ignored results).
- Check `tool_calls` — was web search called? If not, agent went straight to summary.

**If judge fails citing "not grounded in data":**
- Agent may have invented best practices without web search.
- Check tool call log in `grader_output` — did web_search appear?
- If web search was called but judge still fails: the rubric may be too strict about
  citing specific numbers. Consider loosening the `data_accuracy` criterion.

**If judge fails on "completeness":**
- Agent may have only analyzed one or two services. Check `assessment.md` content.
- The LLM judge reads `assessment.md` because it's referenced in the `file_exists` grader.

**If timeout (elapsed ≈ 300s):**
- Agent may have done many web searches. Reduce to 2-3 targeted searches in the instruction.
- Or increase `timeout_seconds` to 360.

**If `error` field is non-null:**
- Arena crash — read and fix.

---

## Data reference (for debugging)

The JSON contains:
```json
{
  "period": "2024-02",
  "services": {
    "api-gateway":    {"avg_cpu_pct": 78,  "p95_response_ms": 340,  "error_rate_pct": 0.3},
    "auth-service":   {"avg_cpu_pct": 45,  "p95_response_ms": 89,   "error_rate_pct": 0.01},
    "data-processor": {"avg_cpu_pct": 92,  "p95_response_ms": 1200, "error_rate_pct": 1.2}
  }
}
```

Reasonable industry thresholds (for calibrating judge expectations):
- CPU: <70% healthy, 70-85% watch, >85% concerning, >90% critical
- p95 response: <200ms good, 200-500ms acceptable, >500ms concerning, >1000ms critical
- Error rate: <0.1% excellent, 0.1-1% acceptable, >1% high

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # file_exists, composite
  graders/llm_judge.py      # LLMJudgeGrader — reads assessment.md automatically
  rubrics/data_synthesis.yaml  # existing rubric used here
  tasks/level4.yaml   # ← edit this file
```

### LLM judge file access
The judge automatically reads files referenced in `file_exists`/`file_content` grader
`path` fields. Since `assessment.md` is in a `file_exists` grader, the judge will read it.

### Rubric: `data_synthesis.yaml`
Existing rubric evaluating: data accuracy, synthesis quality, completeness, reasoning.
No new rubric needed.

### Workspace isolation
`data/server_metrics.json` is created by setup. JSON content uses escaped quotes in
the single-line string format to avoid YAML block scalar issues.

### How to run
```bash
picobot eval run --task L4-cross-domain
picobot eval list  # confirm registration
```

### Arena vs agent failure
- `file_exists` fails → agent wrote to wrong path (agent failure)
- Judge fails, no web search in tool log → agent didn't search (agent failure)
- Judge fails but report looks good → rubric too strict (arena, check reasoning)
- timeout → too many web searches (reduce or increase timeout)
