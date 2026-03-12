"""Tests for the workspace index (knowledge base)."""

import shutil

import pytest

from picobot.agent.skills import BUILTIN_SKILLS_DIR
from tests.kb_helpers import list_kb_topics, read_kb_entry, write_kb_entry


def _seed_skills(workspace):
    """Copy builtin skills into workspace/skills/ for tests."""
    skills_dir = workspace / "skills"
    skills_dir.mkdir(exist_ok=True)
    if BUILTIN_SKILLS_DIR.exists():
        for src in BUILTIN_SKILLS_DIR.iterdir():
            if src.is_dir() and (src / "SKILL.md").exists():
                shutil.copytree(src, skills_dir / src.name)

# ---------------------------------------------------------------------------
# WorkspaceIndex core tests
# ---------------------------------------------------------------------------


def test_ensure_structure(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    assert (tmp_path / "knowledge" / "README.md").exists()
    for topic in WorkspaceIndex.DEFAULT_TOPICS:
        assert (tmp_path / "knowledge" / topic).is_dir()
        assert (tmp_path / "knowledge" / topic / "README.md").exists()

    # meta topic should NOT exist (merged into self/ + journal/)
    assert not (tmp_path / "knowledge" / "meta").is_dir()


def test_ensure_structure_idempotent(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    # Modify root README
    root = tmp_path / "knowledge" / "README.md"
    root.write_text("custom content")
    # Run again — should not overwrite
    kb.ensure_structure()
    assert root.read_text() == "custom content"


def test_write_and_read_roundtrip(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = write_kb_entry(kb.base, "user", "Prefers dark mode", "User always uses dark mode in editors.", tags=["preference", "ui"])
    assert result.startswith("Stored: user/")

    # Extract path from result and read back
    path = result.split("Stored: ")[1]
    content = read_kb_entry(kb.base, path)
    assert "dark mode" in content
    assert "title: " in content or "title:" in content


def test_write_avoids_overwrite(tmp_path):
    """If a file with the same name exists, a suffix is added."""
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    # Manually create a file that would collide
    (tmp_path / "knowledge" / "user" / "test-entry.md").write_text("existing")

    result = write_kb_entry(kb.base, "user", "Test Entry", "New content that is very different from existing content in every way possible.")
    assert result.startswith("Stored:")
    assert "-2" in result  # should have suffix


def test_search_by_title(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "user", "Favorite color is blue", "The user's favorite color is blue.", tags=["preference", "color"])
    write_kb_entry(kb.base, "projects", "Picobot architecture", "Picobot uses a ReAct loop.", tags=["picobot", "architecture"])

    result = kb.search("favorite color")
    assert "blue" in result.lower()


def test_search_by_tag(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "user", "Timezone is PST", "User is in Pacific Standard Time.", tags=["timezone", "preference"])

    result = kb.search("timezone")
    assert "PST" in result or "Timezone" in result


def test_search_fulltext_fallback(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "domains", "Python typing guide", "Always use Optional instead of None union for Python 3.9 compat.", tags=["python"])

    # Search for a term only in the body
    result = kb.search("Optional")
    assert "typing" in result.lower() or "Python" in result


def test_search_scoped_to_topic(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "user", "Likes coffee", "User drinks coffee every morning.", tags=["preference"])
    write_kb_entry(kb.base, "domains", "Coffee brewing guide", "Pour over is the best method.", tags=["coffee"])

    # Scoped search should only find entries in the topic
    result = kb.search("coffee", topic="user")
    assert "Likes coffee" in result
    assert "brewing" not in result.lower()


def test_search_no_results(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.search("xyznonexistent")
    assert "No results" in result


def test_topics_listing(tmp_path):
    """WorkspaceIndex.ensure_structure() creates the expected topic directories."""
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = list_kb_topics(kb.base)
    assert "self/" in result
    assert "user/" in result
    assert "projects/" in result
    assert "domains/" in result
    assert "journal/" in result
    assert "meta/" not in result


def test_context_summary(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    summary = kb.get_context_summary()
    assert "Knowledge Base" in summary


def test_context_summary_empty(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    # No ensure_structure — KB doesn't exist
    summary = kb.get_context_summary()
    assert summary == ""


def test_frontmatter_parsing(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)

    content = """---
title: Test Entry
topic: user
tags: [a, b, c]
---

# Test Entry

Body content here.
"""
    fm, body = kb._parse_frontmatter(content)
    assert fm["title"] == "Test Entry"
    assert fm["tags"] == ["a", "b", "c"]
    assert "Body content" in body


def test_frontmatter_parsing_invalid(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    fm, body = kb._parse_frontmatter("No frontmatter here.")
    assert fm == {}
    assert "No frontmatter" in body


def test_safe_filenames(tmp_path):
    """write_kb_entry() slugifies titles to safe filenames."""
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = write_kb_entry(kb.base, "user", 'Test: "special" chars?', "Content about special characters.", tags=["test"])
    assert result.startswith("Stored:")
    # Filename should not contain unsafe chars
    path = result.split("Stored: ")[1]
    assert "?" not in path
    assert '"' not in path


def test_read_nonexistent(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = read_kb_entry(kb.base, "user/nope.md")
    assert "Error" in result


def test_read_path_traversal(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = read_kb_entry(kb.base, "../../etc/passwd")
    assert "Error" in result


def test_base_path_constructor():
    """Test that base_path takes precedence over workspace."""
    from pathlib import Path

    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(base_path=Path("/tmp/custom-kb"))
    assert kb.base == Path("/tmp/custom-kb")


def test_constructor_requires_path():
    from picobot.agent.knowledge import WorkspaceIndex

    with pytest.raises(ValueError):
        WorkspaceIndex()


# ---------------------------------------------------------------------------
# Context builder integration
# ---------------------------------------------------------------------------


def test_context_builder_with_kb(tmp_path):
    """Context builder should include KB summary when knowledge/ exists."""
    from picobot.agent.context import ContextBuilder
    from picobot.agent.knowledge import WorkspaceIndex

    # Set up workspace
    (tmp_path / "memory").mkdir()
    (tmp_path / "skills").mkdir()
    WorkspaceIndex(workspace=tmp_path).ensure_structure()

    builder = ContextBuilder(tmp_path)
    prompt = builder.build_system_prompt()
    assert "Knowledge Base" in prompt


def test_context_builder_no_kb(tmp_path):
    """Without KB, context builder should still work (no knowledge section)."""
    from picobot.agent.context import ContextBuilder

    (tmp_path / "skills").mkdir()

    builder = ContextBuilder(tmp_path)
    prompt = builder.build_system_prompt()
    assert "picobot" in prompt
    assert "Knowledge Base" not in prompt


# ---------------------------------------------------------------------------
# Journal topic + self-improvement skills
# ---------------------------------------------------------------------------


def test_journal_topic_write_and_search(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = write_kb_entry(
        kb.base,
        "journal",
        "Reflection: Misread config format",
        "## What happened\nAssumed YAML but it was JSON.\n\n## Lesson\nAlways check file extension first.",
        tags=["reflection", "correction"],
    )
    assert result.startswith("Stored: journal/")

    search = kb.search("reflection correction")
    assert "Misread config" in search


def test_self_improvement_skills_discoverable(tmp_path):
    from picobot.agent.skills import SkillsLoader

    _seed_skills(tmp_path)
    loader = SkillsLoader(workspace=tmp_path)
    skills = loader.list_skills(filter_unavailable=False)
    skill_names = [s["name"] for s in skills]
    assert "self-reflect" in skill_names
    assert "self-evaluate" in skill_names
    assert "self-improve" in skill_names


def test_self_reflect_skill_content(tmp_path):
    from picobot.agent.skills import SkillsLoader

    _seed_skills(tmp_path)
    loader = SkillsLoader(workspace=tmp_path)
    content = loader.load_skill("self-reflect")
    assert content is not None
    assert "Session History" in content
    assert "reflection" in content.lower()


def test_self_evaluate_skill_content(tmp_path):
    from picobot.agent.skills import SkillsLoader

    _seed_skills(tmp_path)
    loader = SkillsLoader(workspace=tmp_path)
    content = loader.load_skill("self-evaluate")
    assert content is not None
    assert "Accuracy" in content
    assert "Efficiency" in content


def test_self_improve_skill_content(tmp_path):
    from picobot.agent.skills import SkillsLoader

    _seed_skills(tmp_path)
    loader = SkillsLoader(workspace=tmp_path)
    content = loader.load_skill("self-improve")
    assert content is not None
    assert "Proposal" in content
    assert "Safety" in content


# ---------------------------------------------------------------------------
# FTS5 search tests
# ---------------------------------------------------------------------------


def test_fts_stemming(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    # "running" and "jumped" in the body; search with base forms "run" and "jump"
    # Porter stemmer maps "running" -> "run" and "jumped" -> "jump"
    write_kb_entry(kb.base, "domains", "Forest Activity", "the runner was running and jumped over the stream", tags=["nature"])
    results = kb._search_fts("run jump")
    assert len(results) > 0
    assert any("Forest" in r["title"] for r in results)


def test_fts_bm25_ordering(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "domains", "Python heavy", "python python python is excellent for scripting tasks", tags=["language"])
    write_kb_entry(kb.base, "domains", "Python light", "this document covers many programming topics", tags=["programming"])
    results = kb._search_fts("python")
    assert len(results) >= 2
    titles = [r["title"] for r in results]
    assert titles.index("Python heavy") < titles.index("Python light")


def test_fts_rebuild_on_write(tmp_path):
    """Writing new files and invalidating index should make them findable."""
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "domains", "Entry Alpha", "unique content about alphanumeric codes and sequences", tags=[])
    results_a = kb._search_fts("alphanumeric")
    assert any("Alpha" in r["title"] for r in results_a)

    write_kb_entry(kb.base, "domains", "Entry Beta", "unique content about betamax recordings and tapes", tags=[])
    kb._invalidate_fts()
    results_b = kb._search_fts("betamax")
    assert any("Beta" in r["title"] for r in results_b)


def test_fts_topic_filter(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "user", "User galaxy info", "galaxy is a great smartphone device from Samsung", tags=[])
    write_kb_entry(kb.base, "domains", "Domain galaxy info", "galaxy is a vast collection of stars in astronomy", tags=[])
    results = kb._search_fts("galaxy", topic="user")
    assert len(results) > 0
    assert all(r["path"].startswith("user/") for r in results)
