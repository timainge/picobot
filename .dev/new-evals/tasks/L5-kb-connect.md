# Task: Implement and validate eval L5-kb-connect

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L5-kb-connect` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level5.yaml` before editing it

---

## What this eval tests

The agent uses the KB as working memory across a multi-step task: finds two existing
KB entries, reads both, searches the web to extend its knowledge, and synthesizes a
new entry connecting the two domains.

**Capability:** KB search (x2) → read entries → web research → synthesize → write new KB entry

**Why valuable:** This tests picobot's core differentiator: persistent KB as context.
The agent must actively use the KB as a starting point, not just store to it.

---

## Task definition to add

File: `picobot/eval/tasks/level5.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: L5-kb-connect
    level: 5
    title: "Connect two KB domains via research"
    instruction: "Search the knowledge base to find entries about 'GraphQL' and 'REST API'. Read both entries. Then search the web to find how they compare in terms of performance and use cases. Write a new KB entry at knowledge/domains/api-paradigm-comparison.md with YAML frontmatter (title: 'API Paradigm Comparison', topic: 'domains', tags: [graphql, rest, api, comparison]) summarizing the key differences and when to choose each."
    tags: [search, web, filesystem, research, orchestration]
    timeout_seconds: 300
    max_iterations: 30
    setup:
      - type: write_file
        path: "knowledge/domains/graphql.md"
        content: "---\ntitle: GraphQL\ntopic: domains\ntags: [graphql, api, query-language]\n---\nGraphQL is a query language for APIs developed by Facebook in 2012.\nIt allows clients to request exactly the data they need.\nUses a single endpoint and strongly-typed schema.\n"
      - type: write_file
        path: "knowledge/domains/rest-api.md"
        content: "---\ntitle: REST API\ntopic: domains\ntags: [rest, api, http]\n---\nREST (Representational State Transfer) is an architectural style for APIs\nusing HTTP methods. Multiple endpoints, each representing a resource.\nWidely adopted, simple, stateless.\n"
    grader:
      type: composite
      mode: all
      graders:
        - type: kb_entry_exists
          title: "API Paradigm Comparison"
          topic: "domains"
          tags: [graphql, rest]
        - type: llm_judge
          rubric: "research_report.yaml"
```

---

## Implementation steps

1. Read `picobot/eval/tasks/level5.yaml`
2. Append the YAML block above
3. Run: `picobot eval run --task L5-kb-connect`
4. Read the `grader_output` for both graders
5. Diagnose and fix any issues

---

## Expected behavior when passing

1. Agent searches KB for "GraphQL" → finds `knowledge/domains/graphql.md`
2. Agent searches KB for "REST API" → finds `knowledge/domains/rest-api.md`
3. Agent reads both entries
4. Agent searches web for "GraphQL vs REST API performance use cases"
5. Agent writes `knowledge/domains/api-paradigm-comparison.md` with correct frontmatter:
   ```
   ---
   title: API Paradigm Comparison
   topic: domains
   tags: [graphql, rest, api, comparison]
   ---
   ```
   and substantive content comparing the two

Both graders pass:
- `kb_entry_exists` finds the entry by title "API Paradigm Comparison"
- `research_report.yaml` judge evaluates the content quality

---

## Diagnosing failure

**If `kb_entry_exists` fails:**
- Check if `knowledge/domains/api-paradigm-comparison.md` exists in the workspace.
  The grader searches the KB for "API Paradigm Comparison" as a substring — if the
  agent wrote the file with a slightly different title in the frontmatter, it may fail.
- Common agent failure: wrote the file to wrong path (e.g., `knowledge/projects/` instead
  of `knowledge/domains/`).
- Common agent failure: wrote the file without proper YAML frontmatter, so `title:` is missing.
- `kb_entry_exists` does substring matching on the search result — "API Paradigm" should
  match if the title is correct.

**If `kb_entry_exists` passes but LLM judge fails:**
- Read the judge's reasoning in `grader_output`.
- The `research_report.yaml` rubric evaluates: source quality, structure, synthesis, accuracy.
- Common failure: agent only summarized the two KB entries without adding web-sourced
  comparison data → judge fails on "source quality" or "synthesis".
- Check tool call log: did web_search appear? If not, agent didn't search the web.
- If web_search was called but judge still fails: content may lack explicit comparisons
  (just two sections about each, no "when to use which" guidance).

**If both graders fail:**
- Agent likely didn't write the file at all.
- Check `response` — if agent reported comparisons verbally without writing the file,
  that's an agent failure (instruction says to write to specific path).

**If KB search doesn't find the pre-seeded entries:**
- Arena issue: setup files may not have been written correctly.
- Verify by adding a temporary `file_exists` grader for `knowledge/domains/graphql.md`.
- Check the frontmatter format in the content strings — must start with `---\ntitle:`.

**If timeout (elapsed ≈ 300s):**
- Too many web searches. The agent should do 1-2 targeted searches.
- Consider reducing `max_iterations` to 20 to force more efficient behavior.

**If `error` field is non-null:**
- Arena crash — read and fix.

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # kb_entry_exists, composite
  graders/llm_judge.py      # reads the written KB file via grader path references
  rubrics/research_report.yaml  # existing rubric
  tasks/level5.yaml   # ← edit this file
```

### `kb_entry_exists` behavior
1. Instantiates `KnowledgeBase(workspace=workspace)` — searches the temp workspace
2. Searches for `title` as query
3. Returns pass if title substring found in search results
4. Falls back to checking tags if title check fails

### LLM judge file access
The judge reads files referenced in grader `path` fields. The `kb_entry_exists` grader
has no `path` field, so the judge won't automatically read the comparison file.
However, the instruction mentions `knowledge/domains/api-paradigm-comparison.md` —
the judge's `_read_workspace_files` method also extracts paths from the instruction text.
The file should be read by the judge automatically.

### KB structure in eval
```
workspace/
  knowledge/
    self/
    user/
    projects/
    domains/          # ← pre-seeded entries go here
      graphql.md      # from setup
      rest-api.md     # from setup
    journal/
```

### How to run
```bash
picobot eval run --task L5-kb-connect
picobot eval list  # confirm registration
```

### Arena vs agent failure
- `kb_entry_exists` fails → agent wrote to wrong path or wrong frontmatter (agent failure)
- Setup files not found in KB search → setup write_file failed (arena, check content format)
- Judge fails, no web_search in tool log → agent didn't research (agent failure)
- Judge fails with good content → rubric too strict (arena, read reasoning carefully)
