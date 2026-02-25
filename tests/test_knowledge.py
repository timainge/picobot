"""Tests for the progressive knowledge base."""

import shutil

import pytest

from picobot.agent.skills import BUILTIN_SKILLS_DIR


def _seed_skills(workspace):
    """Copy builtin skills into workspace/skills/ for tests."""
    skills_dir = workspace / "skills"
    skills_dir.mkdir(exist_ok=True)
    if BUILTIN_SKILLS_DIR.exists():
        for src in BUILTIN_SKILLS_DIR.iterdir():
            if src.is_dir() and (src / "SKILL.md").exists():
                shutil.copytree(src, skills_dir / src.name)

# ---------------------------------------------------------------------------
# KnowledgeBase core tests
# ---------------------------------------------------------------------------


def test_ensure_structure(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    assert (tmp_path / "knowledge" / "README.md").exists()
    for topic in KnowledgeBase.DEFAULT_TOPICS:
        assert (tmp_path / "knowledge" / topic).is_dir()
        assert (tmp_path / "knowledge" / topic / "README.md").exists()

    # meta topic should NOT exist (merged into self/ + journal/)
    assert not (tmp_path / "knowledge" / "meta").is_dir()


def test_ensure_structure_idempotent(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()
    # Modify root README
    root = tmp_path / "knowledge" / "README.md"
    root.write_text("custom content")
    # Run again — should not overwrite
    kb.ensure_structure()
    assert root.read_text() == "custom content"


def test_store_and_read_roundtrip(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.store("user", "Prefers dark mode", "User always uses dark mode in editors.", tags=["preference", "ui"])
    assert result.startswith("Stored: user/")

    # Extract path from result
    path = result.split("Stored: ")[1]
    content = kb.read(path)
    assert "dark mode" in content
    assert "title: " in content or "title:" in content


def test_store_duplicate_prevention(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    # Store first entry
    result1 = kb.store("user", "Prefers dark mode", "User always uses dark mode.", tags=["preference"])
    assert result1.startswith("Stored:")

    # Attempt to store a similar entry
    result2 = kb.store("user", "Prefers dark mode setting", "User always uses dark mode in editors.", tags=["preference"])
    assert "duplicate" in result2.lower()


def test_store_unknown_topic(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.store("nonexistent", "Test", "Content")
    assert "Error" in result


def test_store_avoids_overwrite(tmp_path):
    """If a file with the same name exists, a suffix is added."""
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    # Manually create a file that would collide
    (tmp_path / "knowledge" / "user" / "test-entry.md").write_text("existing")

    result = kb.store("user", "Test Entry", "New content that is very different from existing content in every way possible.")
    assert result.startswith("Stored:")
    assert "-2" in result  # should have suffix


def test_search_by_title(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("user", "Favorite color is blue", "The user's favorite color is blue.", tags=["preference", "color"])
    kb.store("projects", "Picobot architecture", "Picobot uses a ReAct loop.", tags=["picobot", "architecture"])

    result = kb.search("favorite color")
    assert "blue" in result.lower()


def test_search_by_tag(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("user", "Timezone is PST", "User is in Pacific Standard Time.", tags=["timezone", "preference"])

    result = kb.search("timezone")
    assert "PST" in result or "Timezone" in result


def test_search_fulltext_fallback(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("domains", "Python typing guide", "Always use Optional instead of None union for Python 3.9 compat.", tags=["python"])

    # Search for a term only in the body
    result = kb.search("Optional")
    assert "typing" in result.lower() or "Python" in result


def test_search_scoped_to_topic(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("user", "Likes coffee", "User drinks coffee every morning.", tags=["preference"])
    kb.store("domains", "Coffee brewing guide", "Pour over is the best method.", tags=["coffee"])

    # Scoped search should only find entries in the topic
    result = kb.search("coffee", topic="user")
    assert "Likes coffee" in result
    assert "brewing" not in result.lower()


def test_search_no_results(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.search("xyznonexistent")
    assert "No results" in result


def test_topics_listing(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.topics()
    assert "self/" in result
    assert "user/" in result
    assert "projects/" in result
    assert "domains/" in result
    assert "journal/" in result
    assert "meta/" not in result


def test_context_summary(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    summary = kb.get_context_summary()
    assert "Knowledge Base" in summary
    assert "kb" in summary


def test_context_summary_empty(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    # No ensure_structure — KB doesn't exist
    summary = kb.get_context_summary()
    assert summary == ""


def test_frontmatter_parsing(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)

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
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    fm, body = kb._parse_frontmatter("No frontmatter here.")
    assert fm == {}
    assert "No frontmatter" in body


def test_safe_filenames(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.store("user", 'Test: "special" chars?', "Content about special characters.", tags=["test"])
    assert result.startswith("Stored:")
    # Filename should not contain unsafe chars
    path = result.split("Stored: ")[1]
    assert "?" not in path
    assert '"' not in path


def test_read_nonexistent(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.read("user/nope.md")
    assert "Error" in result


def test_read_path_traversal(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.read("../../etc/passwd")
    assert "Error" in result


def test_base_path_constructor():
    """Test that base_path takes precedence over workspace."""
    from pathlib import Path

    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(base_path=Path("/tmp/custom-kb"))
    assert kb.base == Path("/tmp/custom-kb")


def test_constructor_requires_path():
    from picobot.agent.knowledge import KnowledgeBase

    with pytest.raises(ValueError):
        KnowledgeBase()


# ---------------------------------------------------------------------------
# KBTool tests
# ---------------------------------------------------------------------------


async def test_kb_tool_search(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase
    from picobot.agent.tools.knowledge import KBTool

    # Set up KB
    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()
    kb.store("user", "Prefers vim keybindings", "User uses vim keybindings everywhere.", tags=["preference", "editor"])

    tool = KBTool(workspace=tmp_path)
    result = await tool.execute(action="search", query="vim keybindings")
    assert "vim" in result.lower()


async def test_kb_tool_store_and_read(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase
    from picobot.agent.tools.knowledge import KBTool
    KnowledgeBase(workspace=tmp_path).ensure_structure()

    tool = KBTool(workspace=tmp_path)

    # Store
    result = await tool.execute(
        action="store",
        topic="user",
        title="Uses dark theme",
        content="The user prefers dark themes in all applications.",
        tags=["preference", "theme"],
    )
    assert result.startswith("Stored:")

    # Read back
    path = result.split("Stored: ")[1]
    content = await tool.execute(action="read", path=path)
    assert "dark theme" in content.lower()


async def test_kb_tool_topics(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase
    from picobot.agent.tools.knowledge import KBTool

    KnowledgeBase(workspace=tmp_path).ensure_structure()

    tool = KBTool(workspace=tmp_path)
    result = await tool.execute(action="topics")
    assert "user/" in result


async def test_kb_tool_validation(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase
    from picobot.agent.tools.knowledge import KBTool

    KnowledgeBase(workspace=tmp_path).ensure_structure()
    tool = KBTool(workspace=tmp_path)

    # Missing required fields
    assert "Error" in await tool.execute(action="read")
    assert "Error" in await tool.execute(action="store", topic="user")
    assert "Error" in await tool.execute(action="store", topic="user", title="X")
    assert "Error" in await tool.execute(action="search")
    assert "Unknown" in await tool.execute(action="bogus")


async def test_kb_tool_schema():
    from picobot.agent.tools.knowledge import KBTool

    tool = KBTool(workspace="/tmp")
    schema = tool.to_schema()
    assert schema["function"]["name"] == "kb"
    assert "action" in schema["function"]["parameters"]["properties"]


# ---------------------------------------------------------------------------
# Context builder integration
# ---------------------------------------------------------------------------


def test_context_builder_with_kb(tmp_path):
    """Context builder should include KB summary when knowledge/ exists."""
    from picobot.agent.context import ContextBuilder
    from picobot.agent.knowledge import KnowledgeBase

    # Set up workspace
    (tmp_path / "memory").mkdir()
    (tmp_path / "skills").mkdir()
    KnowledgeBase(workspace=tmp_path).ensure_structure()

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


def test_journal_topic_store_and_search(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    result = kb.store(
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
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    # "running" and "jumped" in the body; search with base forms "run" and "jump"
    # Porter stemmer maps "running" -> "run" and "jumped" -> "jump"
    kb.store("domains", "Forest Activity", "the runner was running and jumped over the stream", tags=["nature"])
    results = kb._search_fulltext("run jump")
    assert len(results) > 0
    assert any("Forest" in r["title"] for r in results)


def test_fts_bm25_ordering(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("domains", "Python heavy", "python python python is excellent for scripting tasks", tags=["language"])
    kb.store("domains", "Python light", "this document covers many programming topics", tags=["programming"])
    results = kb._search_fulltext("python")
    assert len(results) >= 2
    titles = [r["title"] for r in results]
    assert titles.index("Python heavy") < titles.index("Python light")


def test_fts_rebuild_on_store(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("domains", "Entry Alpha", "unique content about alphanumeric codes and sequences", tags=[])
    results_a = kb._search_fulltext("alphanumeric")
    assert any("Alpha" in r["title"] for r in results_a)

    kb.store("domains", "Entry Beta", "unique content about betamax recordings and tapes", tags=[])
    results_b = kb._search_fulltext("betamax")
    assert any("Beta" in r["title"] for r in results_b)


def test_fts_topic_filter(tmp_path):
    from picobot.agent.knowledge import KnowledgeBase

    kb = KnowledgeBase(workspace=tmp_path)
    kb.ensure_structure()

    kb.store("user", "User galaxy info", "galaxy is a great smartphone device from Samsung", tags=[])
    kb.store("domains", "Domain galaxy info", "galaxy is a vast collection of stars in astronomy", tags=[])
    results = kb._search_fulltext("galaxy", topic="user")
    assert len(results) > 0
    assert all(r["path"].startswith("user/") for r in results)
