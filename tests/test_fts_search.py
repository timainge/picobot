"""Tests for FTS5 full-text search."""
from picobot.agent.knowledge import WorkspaceIndex
from tests.kb_helpers import write_kb_entry


def test_fts_bm25_ordering(tmp_path):
    """BM25 should rank more relevant documents higher."""
    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    write_kb_entry(kb.base, "domains", "Python basics", "Introduction to Python programming language.", tags=["python"])
    write_kb_entry(kb.base, "domains", "Python testing guide", "How to test Python code with pytest and testing best practices.", tags=["python", "testing"])
    write_kb_entry(kb.base, "domains", "JavaScript intro", "Introduction to JavaScript for web development.", tags=["javascript"])

    result = kb.search("python testing")
    assert "Python testing" in result
    # The testing guide should appear before basics
    testing_pos = result.find("Python testing guide")
    basics_pos = result.find("Python basics")
    assert testing_pos < basics_pos, "More relevant doc should rank first"


def test_fts_stemming(tmp_path):
    """Porter stemming should match word variants."""
    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    write_kb_entry(kb.base, "domains", "Running Guide", "How to run programs efficiently.", tags=["performance"])

    result = kb.search("running")
    assert "Running Guide" in result


def test_fts_topic_scoping(tmp_path):
    """FTS search with topic should only return entries from that topic."""
    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    write_kb_entry(kb.base, "user", "User likes Python", "The user prefers Python.", tags=["python"])
    write_kb_entry(kb.base, "domains", "Domain Python guide", "Python best practices.", tags=["python"])

    result = kb.search("python", topic="user")
    assert "User likes Python" in result
    assert "Domain Python" not in result


def test_fts_index_invalidation(tmp_path):
    """Writing new entry should be found on next search (index rebuilt)."""
    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    write_kb_entry(kb.base, "user", "First entry", "Some initial content.", tags=["first"])

    # First search to build index
    kb.search("first entry")

    # Write new entry and invalidate index
    write_kb_entry(kb.base, "user", "Second entry about Rust", "Rust programming language is great.", tags=["rust"])
    kb._invalidate_fts()
    kb._indexes_ready = False

    # Search should find the new entry
    result = kb.search("Rust programming")
    assert "Rust" in result


def test_fts_no_results(tmp_path):
    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    result = kb.search("xyznonexistent12345")
    assert "No results" in result


def test_tools_topic_exists(tmp_path):
    """The tools topic should be created by ensure_structure."""
    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()
    assert (tmp_path / "knowledge" / "tools").is_dir()
    assert (tmp_path / "knowledge" / "tools" / "README.md").exists()
