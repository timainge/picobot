"""Tests for the embedding index."""

import numpy as np
import pytest

from picobot.agent.knowledge_embeddings import EmbeddingIndex


@pytest.fixture
def mock_embed(monkeypatch):
    """Mock nomic.embed.text to return deterministic random vectors."""
    call_count = {"n": 0}

    def fake_embed(texts, model, inference_mode, dimensionality):
        call_count["n"] += len(texts)
        rng = np.random.RandomState(42)
        vecs = rng.randn(len(texts), dimensionality).astype(np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vecs = vecs / norms
        return {"embeddings": vecs.tolist()}

    import nomic.embed
    monkeypatch.setattr(nomic.embed, "text", fake_embed)
    return call_count


def _make_entries(n):
    """Create n test entries."""
    return [
        {
            "doc_id": f"topics/entry-{i}.md",
            "title": f"Entry {i}",
            "tags": [f"tag{i}"],
            "body": f"This is the body content for entry number {i}.",
        }
        for i in range(n)
    ]


def test_build_and_search(tmp_path, mock_embed):
    """Build index from 5 entries, search, verify return shape and types."""
    entries = _make_entries(5)
    idx = EmbeddingIndex(tmp_path / "data")
    idx.build(entries)

    results = idx.search("entry content", top_k=3)
    assert isinstance(results, list)
    assert len(results) <= 3
    for doc_id, score in results:
        assert isinstance(doc_id, str)
        assert isinstance(score, float)


def test_cache_roundtrip(tmp_path, mock_embed):
    """Build index, reload from cache, verify vectors match."""
    data_dir = tmp_path / "data"
    entries = _make_entries(5)

    idx = EmbeddingIndex(data_dir)
    idx.build(entries)
    original_vectors = idx.vectors.copy()

    idx2 = EmbeddingIndex(data_dir)
    loaded = idx2.load()
    assert loaded is True
    assert idx2.vectors is not None
    np.testing.assert_array_almost_equal(idx2.vectors, original_vectors)
    assert idx2.doc_ids == [e["doc_id"] for e in entries]


def test_update_only_changed(tmp_path, mock_embed):
    """Update re-embeds only changed/new entries."""
    data_dir = tmp_path / "data"
    entries = _make_entries(5)

    idx = EmbeddingIndex(data_dir)
    idx.build(entries)

    # Reset call count after initial build
    mock_embed["n"] = 0

    # Change body of one entry, add one new entry
    updated = list(entries)
    updated[2] = {**entries[2], "body": "Completely different body text now."}
    updated.append({
        "doc_id": "topics/entry-5.md",
        "title": "Entry 5",
        "tags": ["tag5"],
        "body": "Brand new sixth entry.",
    })

    count = idx.update(updated)
    # Should have re-embedded 1 changed + 1 new = 2
    assert count == 2
    assert mock_embed["n"] == 2


def test_content_hash():
    """content_hash returns deterministic MD5 hex; different inputs differ."""
    h1 = EmbeddingIndex.content_hash("hello")
    h2 = EmbeddingIndex.content_hash("hello")
    h3 = EmbeddingIndex.content_hash("world")

    assert h1 == h2
    assert h1 != h3
    assert len(h1) == 32
    assert all(c in "0123456789abcdef" for c in h1)


def test_search_empty_index(tmp_path, mock_embed):
    """Search on an unbuilt index returns empty list."""
    idx = EmbeddingIndex(tmp_path / "data")
    results = idx.search("anything")
    assert results == []


def test_data_dir_created(tmp_path, mock_embed):
    """build() creates the data_dir if it does not exist."""
    data_dir = tmp_path / "nested" / "subdir" / "data"
    assert not data_dir.exists()

    idx = EmbeddingIndex(data_dir)
    idx.build(_make_entries(2))

    assert data_dir.exists()
    assert (data_dir / "embeddings.npz").exists()


def test_embedding_text_format(tmp_path):
    """_embedding_text() produces the expected format."""
    idx = EmbeddingIndex(tmp_path)
    entry = {
        "title": "My Title",
        "tags": ["tag1", "tag2"],
        "body": "Body text here.",
    }
    result = idx._embedding_text(entry)
    assert result == "My Title. Tags: tag1, tag2. Body text here."


def test_update_from_empty(tmp_path, mock_embed):
    """update() with no cache calls build() and returns full count."""
    data_dir = tmp_path / "data"
    entries = _make_entries(3)

    idx = EmbeddingIndex(data_dir)
    count = idx.update(entries)

    assert count == 3
    assert idx._loaded is True
    assert len(idx.doc_ids) == 3


def test_load_missing_cache(tmp_path):
    """load() returns False when cache file is absent."""
    idx = EmbeddingIndex(tmp_path / "nonexistent")
    result = idx.load()
    assert result is False
    assert idx._loaded is False
