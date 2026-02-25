"""Global test fixtures."""

import numpy as np
import pytest


@pytest.fixture(autouse=True)
def mock_nomic_embed(monkeypatch):
    """Auto-mock nomic.embed.text so embedding calls don't need the real model.

    Uses word-hash-based sparse vectors: texts sharing words have high cosine
    similarity, unrelated texts have near-zero similarity.
    """
    def fake_embed(texts, model=None, inference_mode=None, dimensionality=768, task_type=None):
        dim = dimensionality or 768
        vecs = []
        for text in texts:
            vec = np.zeros(dim, dtype=np.float32)
            words = text.lower().split()
            for word in words:
                idx = hash(word) % dim
                vec[idx] += 1.0
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            vecs.append(vec.tolist())
        return {"embeddings": vecs}

    try:
        import nomic.embed
        monkeypatch.setattr(nomic.embed, "text", fake_embed)
    except (ImportError, AttributeError):
        pass
