"""Tests for embedding index (all mocked, no real nomic model needed)."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from picobot.agent.knowledge_embeddings import EmbeddingIndex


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

    results = idx.search("Python programming")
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
