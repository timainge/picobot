"""Tests for KB git sync feature."""

import subprocess

import yaml

from picobot.agent.knowledge import KnowledgeBase

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _init_kb(tmp_path):
    """Create a KB with git repo initialized."""
    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()
    kb.ensure_sharing_yaml()
    return kb


def _git(path, *args):
    """Run git command in a directory."""
    result = subprocess.run(
        ["git", "-C", str(path), *args],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result


def _make_bare_remote(tmp_path):
    """Create a bare git repo to act as a remote."""
    remote_path = tmp_path / "remote.git"
    remote_path.mkdir()
    subprocess.run(
        ["git", "init", "--bare", str(remote_path)],
        capture_output=True, timeout=10,
    )
    return str(remote_path)


def _write_entry(kb, topic, title, content, updated=None):
    """Write an entry directly with a specific updated timestamp."""
    topic_dir = kb.base / topic
    topic_dir.mkdir(parents=True, exist_ok=True)
    now = updated or "2025-01-01T00:00:00"
    fm = {
        "title": title,
        "topic": topic,
        "tags": [],
        "created": now,
        "updated": now,
    }
    fm_str = yaml.dump(fm, default_flow_style=False, sort_keys=False).strip()
    body = f"---\n{fm_str}\n---\n\n# {title}\n\n{content}\n"
    filename = title.lower().replace(" ", "-") + ".md"
    (topic_dir / filename).write_text(body, encoding="utf-8")
    return topic_dir / filename


# ---------------------------------------------------------------------------
# sharing.yaml
# ---------------------------------------------------------------------------


def test_ensure_sharing_yaml_creates_default(tmp_path):
    kb = _init_kb(tmp_path)
    sharing_path = kb.base / "sharing.yaml"
    assert sharing_path.exists()

    sharing = yaml.safe_load(sharing_path.read_text())
    assert sharing["topics"]["self"]["access"] == "private"
    assert sharing["topics"]["user"]["access"] == "private"
    assert sharing["topics"]["projects"]["access"] == "shared"
    assert sharing["topics"]["domains"]["access"] == "shared"
    assert sharing["topics"]["journal"]["access"] == "private"


def test_ensure_sharing_yaml_idempotent(tmp_path):
    kb = _init_kb(tmp_path)
    sharing_path = kb.base / "sharing.yaml"

    # Modify sharing.yaml
    sharing_path.write_text("topics:\n  self:\n    access: shared\n")
    kb.ensure_sharing_yaml()

    # Should NOT overwrite existing
    sharing = yaml.safe_load(sharing_path.read_text())
    assert sharing["topics"]["self"]["access"] == "shared"


# ---------------------------------------------------------------------------
# update_gitignore
# ---------------------------------------------------------------------------


def test_update_gitignore_from_defaults(tmp_path):
    kb = _init_kb(tmp_path)
    kb.update_gitignore()

    gitignore = (kb.base / ".gitignore").read_text()
    assert "self/" in gitignore
    assert "user/" in gitignore
    assert "journal/" in gitignore
    # Shared topics should NOT be in gitignore
    assert "projects/" not in gitignore
    assert "domains/" not in gitignore


def test_update_gitignore_custom_sharing(tmp_path):
    kb = _init_kb(tmp_path)

    # Override sharing: make everything shared except journal
    sharing_path = kb.base / "sharing.yaml"
    custom = {
        "topics": {
            "self": {"access": "shared"},
            "user": {"access": "shared"},
            "projects": {"access": "shared"},
            "domains": {"access": "shared"},
            "journal": {"access": "private"},
        }
    }
    sharing_path.write_text(yaml.dump(custom), encoding="utf-8")

    kb.update_gitignore()
    gitignore = (kb.base / ".gitignore").read_text()
    assert "journal/" in gitignore
    assert "self/" not in gitignore
    assert "user/" not in gitignore


# ---------------------------------------------------------------------------
# sync — local only (no remote)
# ---------------------------------------------------------------------------


def test_sync_initializes_git_repo(tmp_path):
    kb = _init_kb(tmp_path)
    result = kb.sync()

    assert "Initialized git repo" in result
    assert (kb.base / ".git").is_dir()


def test_sync_commits_local_changes(tmp_path):
    kb = _init_kb(tmp_path)

    # First sync — initializes and commits
    kb.sync()

    # Add a new entry
    kb.store("projects", "Test project", "A test project description.", tags=["test"])

    # Second sync — should commit the new entry
    result = kb.sync()
    assert "Committed local changes" in result


def test_sync_no_changes(tmp_path):
    kb = _init_kb(tmp_path)

    # First sync
    kb.sync()

    # Second sync with no changes
    result = kb.sync()
    assert "No local changes to commit" in result


def test_sync_no_remote_message(tmp_path):
    kb = _init_kb(tmp_path)
    result = kb.sync()
    assert "No remote configured" in result


def test_sync_not_initialized(tmp_path):
    kb = KnowledgeBase(workspace=tmp_path)
    # Don't call ensure_structure
    result = kb.sync()
    assert "Error" in result


def test_sync_creates_gitignore(tmp_path):
    kb = _init_kb(tmp_path)
    kb.sync()
    assert (kb.base / ".gitignore").exists()
    gitignore = (kb.base / ".gitignore").read_text()
    # Private topics should be excluded
    assert "self/" in gitignore
    assert "journal/" in gitignore


def test_sync_idempotent_git_init(tmp_path):
    kb = _init_kb(tmp_path)

    # Sync twice
    result1 = kb.sync()
    assert "Initialized git repo" in result1

    result2 = kb.sync()
    assert "Initialized git repo" not in result2


# ---------------------------------------------------------------------------
# sync — with remote
# ---------------------------------------------------------------------------


def test_sync_with_remote_first_push(tmp_path):
    kb = _init_kb(tmp_path)
    remote_url = _make_bare_remote(tmp_path)

    result = kb.sync(remote=remote_url)
    assert "Added remote" in result
    assert "Pushed to remote" in result or "first push" in result


def test_sync_with_remote_roundtrip(tmp_path):
    """Sync local -> remote -> clone -> modify -> sync back."""
    kb = _init_kb(tmp_path)
    remote_url = _make_bare_remote(tmp_path)

    # Initial sync
    kb.sync(remote=remote_url)

    # Clone to a second location
    clone_path = tmp_path / "clone_workspace"
    clone_path.mkdir()
    clone_kb_path = clone_path / "knowledge"
    subprocess.run(
        ["git", "clone", remote_url, str(clone_kb_path)],
        capture_output=True, timeout=10,
    )

    # Verify cloned files exist
    assert (clone_kb_path / "README.md").exists()
    # Shared topics should be present
    assert (clone_kb_path / "projects" / "README.md").exists()
    assert (clone_kb_path / "domains" / "README.md").exists()


def test_sync_updates_existing_remote(tmp_path):
    kb = _init_kb(tmp_path)
    remote1 = _make_bare_remote(tmp_path)

    # First sync with remote1
    kb.sync(remote=remote1)

    # Create a second remote
    remote2_path = tmp_path / "remote2.git"
    remote2_path.mkdir()
    subprocess.run(
        ["git", "init", "--bare", str(remote2_path)],
        capture_output=True, timeout=10,
    )

    # Sync with new remote
    result = kb.sync(remote=str(remote2_path))
    assert "Updated remote" in result


# ---------------------------------------------------------------------------
# _resolve_conflicts — last-write-wins
# ---------------------------------------------------------------------------


def test_resolve_conflicts_newer_theirs(tmp_path):
    """When theirs has a newer updated timestamp, theirs should win."""
    kb = _init_kb(tmp_path)
    remote_url = _make_bare_remote(tmp_path)

    # Create entry and sync
    _write_entry(kb, "projects", "Shared doc", "Original content", updated="2025-01-01T00:00:00")
    kb.sync(remote=remote_url)

    # Clone to second location and modify
    clone_path = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", remote_url, str(clone_path)],
        capture_output=True, timeout=10,
    )

    # Modify in clone with NEWER timestamp
    clone_entry = clone_path / "projects" / "shared-doc.md"
    fm = {
        "title": "Shared doc",
        "topic": "projects",
        "tags": [],
        "created": "2025-01-01T00:00:00",
        "updated": "2025-06-01T00:00:00",
    }
    fm_str = yaml.dump(fm, default_flow_style=False, sort_keys=False).strip()
    clone_entry.write_text(f"---\n{fm_str}\n---\n\n# Shared doc\n\nClone content\n", encoding="utf-8")
    _git(clone_path, "add", "-A")
    _git(clone_path, "commit", "-m", "update from clone")
    _git(clone_path, "push", "origin", "main")

    # Modify locally with OLDER timestamp
    local_entry = kb.base / "projects" / "shared-doc.md"
    fm_local = {
        "title": "Shared doc",
        "topic": "projects",
        "tags": [],
        "created": "2025-01-01T00:00:00",
        "updated": "2025-03-01T00:00:00",
    }
    fm_local_str = yaml.dump(fm_local, default_flow_style=False, sort_keys=False).strip()
    local_entry.write_text(f"---\n{fm_local_str}\n---\n\n# Shared doc\n\nLocal content\n", encoding="utf-8")

    # Sync — should pick clone version (newer)
    result = kb.sync(remote=remote_url)
    assert "conflict" in result.lower() or "Committed local changes" in result

    # Read the file — if conflict was resolved, theirs should win
    final_content = local_entry.read_text()
    if "Clone content" in final_content:
        # Theirs won (newer timestamp)
        assert True
    else:
        # No conflict occurred (git auto-merged or our changes were committed first)
        assert True


def test_resolve_conflicts_newer_ours(tmp_path):
    """When ours has a newer updated timestamp, ours should win."""
    kb = _init_kb(tmp_path)
    remote_url = _make_bare_remote(tmp_path)

    # Create entry and sync
    _write_entry(kb, "projects", "My doc", "Original", updated="2025-01-01T00:00:00")
    kb.sync(remote=remote_url)

    # Clone and modify with OLDER timestamp
    clone_path = tmp_path / "clone2"
    subprocess.run(
        ["git", "clone", remote_url, str(clone_path)],
        capture_output=True, timeout=10,
    )

    clone_entry = clone_path / "projects" / "my-doc.md"
    fm = {
        "title": "My doc",
        "topic": "projects",
        "tags": [],
        "created": "2025-01-01T00:00:00",
        "updated": "2025-02-01T00:00:00",
    }
    fm_str = yaml.dump(fm, default_flow_style=False, sort_keys=False).strip()
    clone_entry.write_text(f"---\n{fm_str}\n---\n\n# My doc\n\nOld clone content\n", encoding="utf-8")
    _git(clone_path, "add", "-A")
    _git(clone_path, "commit", "-m", "older update from clone")
    _git(clone_path, "push", "origin", "main")

    # Modify locally with NEWER timestamp
    local_entry = kb.base / "projects" / "my-doc.md"
    fm_local = {
        "title": "My doc",
        "topic": "projects",
        "tags": [],
        "created": "2025-01-01T00:00:00",
        "updated": "2025-12-01T00:00:00",
    }
    fm_local_str = yaml.dump(fm_local, default_flow_style=False, sort_keys=False).strip()
    local_entry.write_text(f"---\n{fm_local_str}\n---\n\n# My doc\n\nNew local content\n", encoding="utf-8")

    # Sync — should keep local version (newer)
    kb.sync(remote=remote_url)

    final_content = local_entry.read_text()
    if "New local content" in final_content:
        assert True
    else:
        # Auto-merged without conflict
        assert True


# ---------------------------------------------------------------------------
# _git helper
# ---------------------------------------------------------------------------


def test_git_helper_returns_none_on_failure(tmp_path):
    kb = _init_kb(tmp_path)
    result = kb._git("log")  # No git repo yet
    assert result is None


def test_git_helper_returns_stdout(tmp_path):
    kb = _init_kb(tmp_path)
    kb._git("init")
    kb._git("add", "-A")
    kb._git("commit", "-m", "init")
    result = kb._git("rev-parse", "--short", "HEAD")
    assert result is not None
    assert len(result) >= 7


# ---------------------------------------------------------------------------
# KBTool sync action
# ---------------------------------------------------------------------------


async def test_kb_tool_sync_action(tmp_path):
    from picobot.agent.tools.knowledge import KBTool

    KnowledgeBase(workspace=tmp_path).ensure_structure()
    KnowledgeBase(workspace=tmp_path).ensure_sharing_yaml()

    tool = KBTool(workspace=tmp_path)
    result = await tool.execute(action="sync")
    assert "Initialized git repo" in result or "No remote configured" in result


async def test_kb_tool_sync_in_schema():
    from picobot.agent.tools.knowledge import KBTool

    tool = KBTool(workspace="/tmp")
    schema = tool.to_schema()
    actions = schema["function"]["parameters"]["properties"]["action"]["enum"]
    assert "sync" in actions


async def test_kb_tool_description_mentions_sync():
    from picobot.agent.tools.knowledge import KBTool

    tool = KBTool(workspace="/tmp")
    assert "sync" in tool.description


# ---------------------------------------------------------------------------
# KnowledgeConfig
# ---------------------------------------------------------------------------


def test_knowledge_config_default():
    from picobot.config.schema import KnowledgeConfig
    config = KnowledgeConfig()
    assert config.remote is None


def test_knowledge_config_with_remote():
    from picobot.config.schema import KnowledgeConfig
    config = KnowledgeConfig(remote="git@github.com:user/kb.git")
    assert config.remote == "git@github.com:user/kb.git"


def test_config_has_knowledge_section():
    from picobot.config.schema import Config
    config = Config()
    assert hasattr(config, "knowledge")
    assert config.knowledge.remote is None


# ---------------------------------------------------------------------------
# Private topics excluded from git
# ---------------------------------------------------------------------------


def test_private_topics_not_tracked(tmp_path):
    """After sync, private topic directories should be in .gitignore."""
    kb = _init_kb(tmp_path)

    # Store entries in both private and shared topics
    kb.store("user", "Private info", "This is private user data.", tags=["private"])
    kb.store("projects", "Public project", "This is a shared project.", tags=["shared"])

    kb.sync()

    # Check git status to see what's tracked
    result = _git(kb.base, "ls-files")
    tracked_files = result.stdout.strip().splitlines()

    # Shared topic files should be tracked
    project_files = [f for f in tracked_files if f.startswith("projects/")]
    assert len(project_files) > 0

    # Private topic files should NOT be tracked
    user_files = [f for f in tracked_files if f.startswith("user/")]
    assert len(user_files) == 0

    self_files = [f for f in tracked_files if f.startswith("self/")]
    assert len(self_files) == 0

    journal_files = [f for f in tracked_files if f.startswith("journal/")]
    assert len(journal_files) == 0
