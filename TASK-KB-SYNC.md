# TASK: KB Git Sync

## Summary

Add git-based sharing for the knowledge base. `picobot kb sync` pulls and pushes shared topics to a configured remote. `sharing.yaml` controls which topics are private vs shared.

**Phase:** 7 (Application Skills)
**Dependencies:** None (uses existing KB and workspace git infrastructure)
**Complexity:** Small-Medium

---

## Scope

### In Scope

- `picobot kb sync` CLI command (pull, auto-merge, push)
- `sharing.yaml` at KB root for topic-level privacy configuration
- Private topics excluded via `.gitignore` generation
- Conflict resolution: last-write-wins on `updated` timestamp in YAML frontmatter
- Agent-facing `kb sync` tool action (so the agent can trigger sync)
- Config field `knowledge.remote` for git remote URL

### Out of Scope

- Multiple remotes (defer to Phase 9 federated KB)
- Encrypted topics (defer to Phase 9)
- ChromaDB re-indexing on pull (defer to Phase 8)
- CRDT-based merge
- Real-time sync (webhook/watch-based)
- Authentication management (user configures git credentials separately)

---

## Implementation Plan

### Step 1: sharing.yaml

**File:** Created in `~/.picobot/workspace/knowledge/sharing.yaml` during init

```yaml
# Topic sharing configuration
# access: "shared" (synced to remote) or "private" (local only)
topics:
  self:
    access: private
  user:
    access: private
  projects:
    access: shared
  domains:
    access: shared
  journal:
    access: private
```

Defaults: `self/`, `user/`, `journal/` are private. `projects/`, `domains/` are shared.

### Step 2: Gitignore Generation

**File:** `picobot/agent/knowledge.py` (modify)

Add method to `KnowledgeBase`:

```python
def update_gitignore(self):
    """Generate .gitignore from sharing.yaml to exclude private topics."""
    sharing_path = self.kb_root / "sharing.yaml"
    if not sharing_path.exists():
        return

    sharing = yaml.safe_load(sharing_path.read_text())
    private_topics = [
        topic for topic, config in sharing.get("topics", {}).items()
        if config.get("access") == "private"
    ]

    gitignore_path = self.kb_root / ".gitignore"
    lines = ["# Auto-generated from sharing.yaml", "sharing.yaml"]
    for topic in private_topics:
        lines.append(f"{topic}/")
    gitignore_path.write_text("\n".join(lines) + "\n")
```

Call `update_gitignore()` on init and after sharing.yaml changes.

### Step 3: KB Sync Implementation

**File:** `picobot/agent/knowledge.py` (modify)

Add `sync()` method to `KnowledgeBase`:

```python
async def sync(self, remote: str | None = None) -> dict:
    """Sync shared topics with git remote.

    Returns: {"pulled": int, "pushed": int, "conflicts": list[str]}
    """
    # 1. Ensure remote is configured
    remote = remote or self._config_remote()
    if not remote:
        return {"error": "No remote configured. Set knowledge.remote in config.json"}

    # 2. Update .gitignore from sharing.yaml
    self.update_gitignore()

    # 3. Stage and commit local changes
    self._git_commit("kb sync: local changes")

    # 4. Pull from remote (rebase to keep linear history)
    pull_result = self._git_pull(remote)

    # 5. Resolve conflicts (LWW on updated timestamp)
    conflicts = self._resolve_conflicts()

    # 6. Push to remote
    push_result = self._git_push(remote)

    return {
        "pulled": pull_result.files_changed,
        "pushed": push_result.files_changed,
        "conflicts": conflicts
    }
```

### Step 4: Conflict Resolution (LWW)

When git pull results in merge conflicts:

1. For each conflicted file, parse YAML frontmatter from both versions
2. Compare `updated` timestamps
3. Keep the version with the newer `updated` value
4. If no `updated` field, keep the remote version (pull wins)
5. Stage resolution, continue rebase/merge
6. Return list of resolved conflicts for reporting

```python
def _resolve_conflicts(self) -> list[str]:
    """Resolve merge conflicts using last-write-wins on updated timestamp."""
    resolved = []
    for path in self._get_conflicted_files():
        ours = self._parse_frontmatter(self._get_ours(path))
        theirs = self._parse_frontmatter(self._get_theirs(path))

        ours_updated = ours.get("updated", "")
        theirs_updated = theirs.get("updated", "")

        if theirs_updated >= ours_updated:
            self._accept_theirs(path)
        else:
            self._accept_ours(path)
        resolved.append(path)
    return resolved
```

### Step 5: CLI Command

**File:** `picobot/cli/commands.py`

```python
@kb_app.command()
def sync():
    """Sync shared knowledge topics with remote."""
    from picobot.agent.knowledge import KnowledgeBase
    kb = KnowledgeBase(workspace_path)
    result = asyncio.run(kb.sync())

    if "error" in result:
        print(f"Error: {result['error']}")
        raise typer.Exit(1)

    print(f"Pulled: {result['pulled']} changes")
    print(f"Pushed: {result['pushed']} changes")
    if result["conflicts"]:
        print(f"Resolved {len(result['conflicts'])} conflicts (last-write-wins)")
```

### Step 6: Agent Tool Action

**File:** `picobot/agent/tools/knowledge.py`

Add `sync` action to KBTool:

```python
elif action == "sync":
    result = await self.kb.sync()
    return json.dumps(result)
```

### Step 7: Configuration

**File:** `picobot/config/schema.py`

```python
class KnowledgeConfig(BaseModel):
    remote: str | None = None  # git remote URL for KB sync
```

Add to main config.

### Step 8: Init Template

**File:** `picobot/cli/commands.py` (init command)

Create default `sharing.yaml` during `picobot init` alongside KB topic structure.

---

## Files to Create/Modify

| File | Action | Description |
|------|--------|-------------|
| `picobot/agent/knowledge.py` | Modify | Add `sync()`, `update_gitignore()`, `_resolve_conflicts()` |
| `picobot/agent/tools/knowledge.py` | Modify | Add `sync` action to KBTool |
| `picobot/cli/commands.py` | Modify | Add `kb sync` command, create sharing.yaml on init |
| `picobot/config/schema.py` | Modify | Add `KnowledgeConfig` with `remote` field |
| `tests/test_kb_sync.py` | Create | Sync, gitignore, conflict resolution tests |

---

## Testing

- `sharing.yaml` parsing (valid YAML, missing file, malformed)
- `.gitignore` generation matches private topics
- `.gitignore` excludes `sharing.yaml` itself
- Sync with no remote returns error message
- Conflict resolution: local newer wins, remote newer wins, no timestamp → remote wins
- YAML frontmatter `updated` field comparison
- Init creates default `sharing.yaml`
- KBTool `sync` action callable

Use temp git repos (two clones of same bare repo) for integration tests:
1. Clone A stores entry → push
2. Clone B syncs → verify entry appears
3. Both modify same entry → verify LWW resolution

---

## Acceptance Criteria

- [ ] `picobot kb sync` pulls and pushes shared topics
- [ ] Private topics (per sharing.yaml) are excluded from sync
- [ ] `.gitignore` auto-generated from sharing.yaml
- [ ] Merge conflicts resolved via last-write-wins on `updated` timestamp
- [ ] Agent can trigger sync via `kb sync` tool action
- [ ] `picobot init` creates default sharing.yaml
- [ ] Config supports `knowledge.remote` for git remote URL
- [ ] All existing tests still pass
- [ ] Ruff lint clean
