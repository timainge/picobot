# Task: Implement and validate eval L2-kb-recall

## Background context

See eval system reference at the end of this file. Key points:
- Working dir: `/Users/tim/Projects/picobot`
- Only run `picobot eval run --task L2-kb-recall` — never the full suite
- Only fix eval definitions if the task fails; do not modify the agent or tools
- Read `picobot/eval/tasks/level2.yaml` before editing it

---

## What this eval tests

The agent can search the knowledge base and extract a specific piece of pre-stored
information accurately. This tests KB search quality, not just CRUD mechanics.

The existing L2-kb-crud test only verifies that the agent can CREATE an entry and
find it again. This eval tests that the agent can RETRIEVE from a pre-existing entry —
the core memory use case.

**Capability:** KB search → read entry → extract specific fact → report

---

## Task definition to add

File: `picobot/eval/tasks/level2.yaml`
Add after the last task in the `tasks:` list.

```yaml
  - id: L2-kb-recall
    level: 2
    title: "Recall specific fact from KB"
    instruction: "Search the knowledge base for information about the 'Acme API'. Find the authentication method it uses and report just that method name."
    tags: [search, multi-step]
    timeout_seconds: 120
    setup:
      - type: write_file
        path: "knowledge/domains/acme-api.md"
        content: "---\ntitle: Acme API\ntopic: domains\ntags: [api, acme, integration]\n---\n# Acme API\n\nThe Acme API provides programmatic access to Acme services.\n\n## Authentication\nThe API uses Bearer token authentication. Tokens are issued via OAuth2\nand must be included in the Authorization header.\n\n## Base URL\nhttps://api.acme.example.com/v2\n\n## Rate Limits\n1000 requests per hour per token.\n"
    grader:
      type: contains
      expected: "bearer"
```

**Note on content formatting:** The `content` field uses `\n` escape sequences as a
single-line string. This avoids YAML block scalar indentation issues. The knowledge
file will have correct newlines when written.

---

## Implementation steps

1. Read `picobot/eval/tasks/level2.yaml`
2. Append the YAML block above
3. Run: `picobot eval run --task L2-kb-recall`
4. Diagnose and fix any issues

---

## Expected behavior when passing

Agent calls the search tool with a query like "Acme API" or "authentication", finds
the pre-seeded entry `knowledge/domains/acme-api.md`, reads it, and reports "Bearer token"
or "Bearer" in its text response. The `contains: "bearer"` grader passes (case-insensitive).

---

## Diagnosing failure

**If `contains: "bearer"` fails and response is empty or generic:**
- Check if the setup file was created: the `write_file` setup step writes to
  `knowledge/domains/acme-api.md`. If the KB directory structure isn't initialized,
  the runner creates `knowledge/{self,user,projects,domains,journal}/` before setup steps —
  so `knowledge/domains/` should always exist.
- Verify the frontmatter is correct: the content string starts with `---\ntitle: Acme API\n`.
  If YAML parsing of the task file fails, the setup step won't run.

**If agent reports "not found" or "no results":**
- Arena issue: the KB search tool may not be indexing the file. Check if the file
  exists in the workspace after setup. Add a temporary `file_exists` grader for
  `knowledge/domains/acme-api.md` to confirm setup ran.
- Agent issue: agent searched with wrong query that doesn't match title or tags.
  Both "Acme API" (title) and "api", "acme" (tags) should match.

**If agent reports "OAuth2" instead of "Bearer":**
- Agent failure: agent found the right entry but extracted the wrong detail.
  The instruction asks for the "authentication method" — "Bearer token" is the answer.
  "OAuth2" is how tokens are issued. This is an agent reasoning failure, not an arena issue.

**If agent uses web search instead of KB search:**
- Check `tool_calls` in output. Web search may return a result mentioning "bearer tokens"
  which could accidentally pass the grader (false positive). If this happens consistently,
  strengthen the instruction: "Search ONLY the knowledge base, do not use web search."

**If `error` field is non-null:**
- Arena crash in runner/grader — read the error string and fix

---

## Eval system background

### File map
```
picobot/eval/
  schema.py           # Pydantic models
  runner.py           # EvalRunner
  graders/deterministic.py  # contains, file_exists, kb_entry_exists, etc.
  tasks/level2.yaml   # ← edit this file
```

### KB in eval context
The eval runner creates the KB directory structure before setup steps:
`knowledge/{self,user,projects,domains,journal}/`. Setup `write_file` steps then
populate it. The `kb_entry_exists` grader searches this temp workspace KB, not `~/.picobot/`.

### Grader: `contains`
Checks `expected` is a substring of the agent's TEXT response (case-insensitive).
"bearer" matches "Bearer token authentication" — passes.

### Workspace isolation
Each task runs in a fresh temp dir. Agent uses relative paths.
Setup `write_file` auto-creates parent directories.

### How to run
```bash
picobot eval run --task L2-kb-recall
picobot eval list  # confirm registration
```

### Arena vs agent failure
- Setup file not created → check YAML frontmatter in content field is valid
- Agent says "not found" → KB indexing issue (arena) or wrong search query (agent)
- Agent finds wrong fact → agent reasoning failure, don't change grader
- `error` non-null → arena crash
