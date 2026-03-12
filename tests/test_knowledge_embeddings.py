"""Tests for embedding index (all mocked, no real nomic model needed)."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from picobot.agent.knowledge_embeddings import EmbeddingIndex, generate_hype_questions


def _mock_embed(texts, **kwargs):
    """Return deterministic mock embeddings based on text content."""
    vectors = []
    for text in texts:
        rng = np.random.RandomState(hash(text) % (2**31))
        vec = rng.randn(768).astype(np.float32)
        vec = vec / np.linalg.norm(vec)
        vectors.append(vec.tolist())
    return {"embeddings": vectors}


@pytest.fixture
def mock_nomic():
    """Patch nomic embedding to use mock."""
    with patch("picobot.agent.knowledge_embeddings.nomic_embed") as mock:
        mock.text = MagicMock(side_effect=_mock_embed)
        with patch("picobot.agent.knowledge_embeddings.NOMIC_AVAILABLE", True):
            yield mock


@pytest.fixture
def sample_entries():
    return [
        {
            "doc_id": "domains/python-guide.md",
            "title": "Python Guide",
            "tags": ["python"],
            "body": "A guide to Python programming.",
        },
        {
            "doc_id": "domains/rust-intro.md",
            "title": "Rust Introduction",
            "tags": ["rust"],
            "body": "Getting started with Rust language.",
        },
        {
            "doc_id": "user/preferences.md",
            "title": "User Preferences",
            "tags": ["settings"],
            "body": "The user prefers dark mode.",
        },
    ]


def test_build_and_search(tmp_path, mock_nomic, sample_entries):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    # Use text matching an entry's embedding input (deterministic mock → same vector → high cosine)
    results = idx.search("Python Guide. Tags: python. A guide to Python programming.")
    assert len(results) > 0
    assert all(isinstance(r, tuple) and len(r) == 2 for r in results)
    for doc_id, score in results:
        assert isinstance(doc_id, str)
        assert isinstance(score, float)


def test_build_saves_cache(tmp_path, mock_nomic, sample_entries):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)
    assert cache.exists()


def test_load_from_cache(tmp_path, mock_nomic, sample_entries):
    cache = tmp_path / "embeddings.npz"
    idx1 = EmbeddingIndex(cache_path=cache)
    idx1.build(sample_entries)

    # Load into a new instance (no nomic needed)
    idx2 = EmbeddingIndex(cache_path=cache)
    assert idx2.load() is True
    assert len(idx2._doc_ids) == 3


def test_load_nonexistent(tmp_path):
    cache = tmp_path / "nonexistent.npz"
    idx = EmbeddingIndex(cache_path=cache)
    assert idx.load() is False


def test_update_only_reembeds_changed(tmp_path, mock_nomic, sample_entries):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    call_count_before = mock_nomic.text.call_count

    # Update with changed content for one entry
    changed = [
        {
            "doc_id": "domains/python-guide.md",
            "title": "Python Guide",
            "tags": ["python"],
            "body": "Updated Python content.",
        }
    ]
    idx.update(changed)

    # Should have called embed once more (for the 1 changed entry)
    assert mock_nomic.text.call_count == call_count_before + 1
    # The call should have been for 1 text only
    last_call_texts = mock_nomic.text.call_args[0][0]
    assert len(last_call_texts) == 1


def test_update_appends_new_entries(tmp_path, mock_nomic, sample_entries):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    new_entry = [
        {
            "doc_id": "domains/go-guide.md",
            "title": "Go Guide",
            "tags": ["go"],
            "body": "Go programming.",
        }
    ]
    idx.update(new_entry)

    assert len(idx._doc_ids) == 4
    assert "domains/go-guide.md" in idx._doc_ids


def test_update_skips_unchanged(tmp_path, mock_nomic, sample_entries):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    call_count_before = mock_nomic.text.call_count

    # Update with same content (same hash)
    idx.update(sample_entries)

    # Should NOT have called embed again
    assert mock_nomic.text.call_count == call_count_before


def test_search_empty_index(tmp_path):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    results = idx.search("anything")
    assert results == []


def test_build_empty_entries(tmp_path, mock_nomic):
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build([])
    assert idx._vectors is None


def test_nomic_unavailable_raises():
    """When nomic is not installed, _embed_texts should raise RuntimeError."""
    with patch("picobot.agent.knowledge_embeddings.NOMIC_AVAILABLE", False):
        idx = EmbeddingIndex(cache_path=Path("/tmp/test.npz"))
        with pytest.raises(RuntimeError, match="nomic"):
            idx._embed_texts(["test"])


# ---------------------------------------------------------------------------
# HyPE question generation tests
# ---------------------------------------------------------------------------


def _fake_litellm_completion(**kwargs):
    """Mock litellm.completion() returning canned questions."""
    class Choice:
        def __init__(self):
            self.message = type("Msg", (), {"content": (
                "How do I get started with Python?\n"
                "What are the best Python libraries?\n"
                "Where can I find Python tutorials?\n"
                "Should I use Python for web development?\n"
                "What is Python used for?"
            )})()
    class Response:
        def __init__(self):
            self.choices = [Choice()]
    return Response()


def test_generate_hype_questions():
    """generate_hype_questions returns a list of question strings."""
    with patch("litellm.completion", side_effect=_fake_litellm_completion):
        questions = generate_hype_questions("Python Guide", "A guide to Python programming.")
        assert len(questions) == 5
        assert all(isinstance(q, str) for q in questions)
        assert all("?" in q for q in questions)


def test_generate_hype_questions_respects_model():
    """Model parameter is passed through to litellm."""
    with patch("litellm.completion", side_effect=_fake_litellm_completion) as mock_comp:
        generate_hype_questions("Test", "Body", model="anthropic/claude-haiku-4-5")
        assert mock_comp.call_args[1]["model"] == "anthropic/claude-haiku-4-5"


def test_build_with_hype(tmp_path, mock_nomic, sample_entries):
    """build() with hype=True generates and embeds HyPE questions."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache, hype_enabled=True)

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", return_value=[
        "How do I use this?",
        "What is this about?",
        "When should I reference this?",
    ]):
        idx.build(sample_entries)

    # Should have doc vectors
    assert idx._vectors is not None
    assert len(idx._doc_ids) == 3

    # Should have HyPE vectors (3 questions * 3 entries = 9)
    assert idx._hype_vectors is not None
    assert len(idx._hype_doc_ids) == 9
    assert len(idx._hype_questions) == 9


def test_build_without_hype(tmp_path, mock_nomic, sample_entries):
    """build() without hype generates no HyPE vectors."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache, hype_enabled=False)
    idx.build(sample_entries)

    assert idx._hype_vectors is None
    assert len(idx._hype_doc_ids) == 0


def test_hype_disabled_no_llm_calls(tmp_path, mock_nomic, sample_entries):
    """When hype_enabled=False, no LLM calls are made."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache, hype_enabled=False)

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions") as mock_gen:
        idx.build(sample_entries)
        mock_gen.assert_not_called()


def test_hype_vectors_in_search(tmp_path, mock_nomic, sample_entries):
    """Search should find docs via HyPE vector matches."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache, hype_enabled=True)

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", return_value=[
        "How do I use this?",
        "What is this about?",
    ]):
        idx.build(sample_entries)

    results = idx.search("How do I use this?")
    assert len(results) > 0
    # All results should be valid doc_ids
    result_doc_ids = [doc_id for doc_id, _ in results]
    for doc_id in result_doc_ids:
        assert doc_id in [e["doc_id"] for e in sample_entries]


def test_hype_cache_persistence(tmp_path, mock_nomic, sample_entries):
    """HyPE data should survive save/load roundtrip."""
    cache = tmp_path / "embeddings.npz"
    idx1 = EmbeddingIndex(cache_path=cache, hype_enabled=True)

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", return_value=[
        "Question A?",
        "Question B?",
    ]):
        idx1.build(sample_entries)

    # Load into fresh instance
    idx2 = EmbeddingIndex(cache_path=cache)
    assert idx2.load() is True
    assert idx2._hype_vectors is not None
    assert len(idx2._hype_doc_ids) == 6  # 2 questions * 3 entries
    assert len(idx2._hype_questions) == 6
    assert "Question A?" in idx2._hype_questions
    assert "Question B?" in idx2._hype_questions


def test_hype_cache_persistence_no_hype(tmp_path, mock_nomic, sample_entries):
    """Loading a cache without HyPE data should work cleanly."""
    cache = tmp_path / "embeddings.npz"
    idx1 = EmbeddingIndex(cache_path=cache, hype_enabled=False)
    idx1.build(sample_entries)

    idx2 = EmbeddingIndex(cache_path=cache)
    assert idx2.load() is True
    assert idx2._hype_vectors is None
    assert idx2._hype_doc_ids == []


def test_add_hype_vectors_direct(tmp_path, mock_nomic, sample_entries):
    """add_hype_vectors() adds question vectors for a doc."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    idx.add_hype_vectors("domains/python-guide.md", ["Q1?", "Q2?", "Q3?"])
    assert len(idx._hype_doc_ids) == 3
    assert all(d == "domains/python-guide.md" for d in idx._hype_doc_ids)
    assert idx._hype_vectors.shape == (3, 768)


def test_add_hype_vectors_replaces_existing(tmp_path, mock_nomic, sample_entries):
    """Calling add_hype_vectors twice for same doc replaces old vectors."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    idx.add_hype_vectors("domains/python-guide.md", ["Q1?", "Q2?"])
    assert len(idx._hype_doc_ids) == 2

    idx.add_hype_vectors("domains/python-guide.md", ["Q3?", "Q4?", "Q5?"])
    assert len(idx._hype_doc_ids) == 3  # replaced, not appended
    assert "Q3?" in idx._hype_questions


def test_add_hype_vectors_empty(tmp_path, mock_nomic, sample_entries):
    """add_hype_vectors with empty list is a no-op."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    idx.add_hype_vectors("domains/python-guide.md", [])
    assert idx._hype_vectors is None


def test_update_with_hype(tmp_path, mock_nomic, sample_entries):
    """update() regenerates HyPE for changed entries when hype is enabled."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache, hype_enabled=True)

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", return_value=["Q1?"]):
        idx.build(sample_entries)

    changed = [{
        "doc_id": "domains/python-guide.md",
        "title": "Python Guide",
        "tags": ["python"],
        "body": "Completely new content about Python.",
    }]

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", return_value=["New Q1?", "New Q2?"]):
        idx.update(changed)

    # HyPE should have been updated for the changed entry
    python_hype = [q for d, q in zip(idx._hype_doc_ids, idx._hype_questions) if d == "domains/python-guide.md"]
    assert "New Q1?" in python_hype
    assert "New Q2?" in python_hype


def test_hype_generation_failure_skips(tmp_path, mock_nomic, sample_entries):
    """If HyPE generation fails for one entry, others still get processed."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache, hype_enabled=True)

    call_count = [0]
    def sometimes_fail(title, body, model=None):
        call_count[0] += 1
        if call_count[0] == 2:
            raise RuntimeError("LLM failed")
        return ["Generated question?"]

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", side_effect=sometimes_fail):
        idx.build(sample_entries)

    # 2 of 3 entries should have HyPE (one failed)
    assert len(set(idx._hype_doc_ids)) == 2


def test_search_merges_doc_and_hype_scores(tmp_path, mock_nomic, sample_entries):
    """Search takes max score across doc and HyPE vectors per doc_id."""
    cache = tmp_path / "embeddings.npz"
    idx = EmbeddingIndex(cache_path=cache)
    idx.build(sample_entries)

    # Manually add HyPE vectors
    idx.add_hype_vectors("domains/python-guide.md", ["Python programming question?"])

    results = idx.search("test query")
    # Should have results and no duplicate doc_ids
    doc_ids = [d for d, _ in results]
    assert len(doc_ids) == len(set(doc_ids))


# ---------------------------------------------------------------------------
# Reindex tests (WorkspaceIndex level)
# ---------------------------------------------------------------------------


def test_kb_reindex(tmp_path):
    """WorkspaceIndex.reindex() rebuilds all indexes."""
    from picobot.agent.knowledge import WorkspaceIndex
    from tests.kb_helpers import write_kb_entry

    kb = WorkspaceIndex(workspace=tmp_path, data_dir=tmp_path)
    kb.ensure_structure()

    write_kb_entry(kb.base, "user", "Prefers dark mode", "User always uses dark mode in editors.", tags=["preference"])
    write_kb_entry(kb.base, "domains", "Python guide", "Python is a programming language.", tags=["python"])

    result = kb.reindex()
    assert "FTS5 index rebuilt" in result
    assert "Embedding index rebuilt" in result
    assert "2 entries" in result


def test_kb_reindex_force(tmp_path):
    """reindex(force=True) clears cache and regenerates HyPE."""
    from picobot.agent.knowledge import WorkspaceIndex
    from tests.kb_helpers import write_kb_entry

    kb = WorkspaceIndex(workspace=tmp_path, data_dir=tmp_path, hype_enabled=True)
    kb.ensure_structure()

    write_kb_entry(kb.base, "user", "Dark mode pref", "User likes dark mode.", tags=["preference"])

    with patch("picobot.agent.knowledge_embeddings.generate_hype_questions", return_value=["Q1?"]):
        result = kb.reindex(force=True)

    assert "FTS5 index rebuilt" in result
    assert "Embedding index rebuilt" in result
    assert "HyPE questions generated" in result


def test_kb_reindex_empty(tmp_path):
    """reindex() on empty KB reports no entries."""
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path, data_dir=tmp_path)
    kb.ensure_structure()

    result = kb.reindex()
    assert "FTS5 index rebuilt (0 entries)" in result
    assert "No entries found to embed" in result


def test_kb_reindex_not_initialized(tmp_path):
    """reindex() returns error if KB not initialized."""
    from picobot.agent.knowledge import WorkspaceIndex

    kb = WorkspaceIndex(workspace=tmp_path, data_dir=tmp_path)
    result = kb.reindex()
    assert "Error" in result
