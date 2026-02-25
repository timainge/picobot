"""Embedding index for semantic KB search."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

# Guard for optional nomic dependency
NOMIC_AVAILABLE = False
try:
    from nomic import embed as nomic_embed

    NOMIC_AVAILABLE = True
except ImportError:
    nomic_embed = None


class EmbeddingIndex:
    """
    Embedding-based search index for KB documents.

    Embeds documents using nomic-embed-text-v1.5, caches vectors in .npz format,
    and provides cosine similarity search.
    """

    DIMENSIONS = 768  # nomic-embed-text-v1.5

    def __init__(self, cache_path: Path, inference_mode: str = "local"):
        self.cache_path = cache_path
        self.inference_mode = inference_mode
        self._vectors: np.ndarray | None = None  # (N, 768)
        self._doc_ids: list[str] = []
        self._content_hashes: list[str] = []

    def build(self, entries: list[dict]) -> None:
        """
        Embed all entries and save to .npz cache.

        entries: list of {doc_id: str, title: str, tags: list[str], body: str}
        """
        if not entries:
            return

        texts = [self._entry_to_text(e) for e in entries]
        vectors = self._embed_texts(texts)

        # Normalize for cosine similarity via dot product
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)  # avoid division by zero
        self._vectors = vectors / norms

        self._doc_ids = [e["doc_id"] for e in entries]
        self._content_hashes = [self._content_hash(e["body"]) for e in entries]

        self._save_cache()

    def load(self) -> bool:
        """Load cached .npz. Returns True if loaded successfully."""
        if not self.cache_path.exists():
            return False
        try:
            data = np.load(self.cache_path, allow_pickle=True)
            self._vectors = data["vectors"]
            self._doc_ids = data["doc_ids"].tolist()
            self._content_hashes = data["content_hashes"].tolist()
            return True
        except Exception:
            return False

    def update(self, changed_entries: list[dict]) -> None:
        """
        Re-embed only entries with changed content hash.

        Entries not in changed_entries are kept as-is.
        New entries are appended. Changed entries are re-embedded in place.
        """
        if self._vectors is None:
            self.build(changed_entries)
            return

        existing_map = {did: i for i, did in enumerate(self._doc_ids)}

        to_embed = []
        embed_indices = []  # index in self._vectors to update, or -1 for new

        for entry in changed_entries:
            doc_id = entry["doc_id"]
            new_hash = self._content_hash(entry["body"])

            if doc_id in existing_map:
                idx = existing_map[doc_id]
                if self._content_hashes[idx] != new_hash:
                    to_embed.append(entry)
                    embed_indices.append(idx)
            else:
                to_embed.append(entry)
                embed_indices.append(-1)

        if not to_embed:
            return

        texts = [self._entry_to_text(e) for e in to_embed]
        new_vectors = self._embed_texts(texts)
        norms = np.linalg.norm(new_vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        new_vectors = new_vectors / norms

        for i, (entry, idx) in enumerate(zip(to_embed, embed_indices)):
            if idx >= 0:
                # Update existing
                self._vectors[idx] = new_vectors[i]
                self._content_hashes[idx] = self._content_hash(entry["body"])
            else:
                # Append new
                self._vectors = np.vstack([self._vectors, new_vectors[i : i + 1]])
                self._doc_ids.append(entry["doc_id"])
                self._content_hashes.append(self._content_hash(entry["body"]))

        self._save_cache()

    def search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        """
        Cosine similarity search. Returns [(doc_id, score)].

        Scores are cosine similarities in [-1, 1], higher is better.
        """
        if self._vectors is None or len(self._doc_ids) == 0:
            return []

        query_vec = self._embed_texts([query])[0]
        norm = np.linalg.norm(query_vec)
        if norm > 0:
            query_vec = query_vec / norm

        scores = self._vectors @ query_vec
        top_indices = np.argsort(scores)[-top_k:][::-1]

        return [(self._doc_ids[i], float(scores[i])) for i in top_indices if scores[i] > 0]

    def add_hype_vectors(self, doc_id: str, questions: list[str]) -> None:
        """Add HyPE question vectors for a document. (Used by T3 later)"""
        # Placeholder for T3 integration
        pass

    def _embed_texts(self, texts: list[str]) -> np.ndarray:
        """Embed texts using nomic model. Returns (N, 768) array."""
        if not NOMIC_AVAILABLE:
            raise RuntimeError(
                "Embedding requires nomic[local]. Install with: "
                "uv pip install 'nomic[local]'"
            )

        output = nomic_embed.text(
            texts,
            model="nomic-embed-text-v1.5",
            task_type="search_document",
            inference_mode=self.inference_mode,
        )
        return np.array(output["embeddings"], dtype=np.float32)

    def _entry_to_text(self, entry: dict) -> str:
        """Format an entry for embedding."""
        tags_csv = ", ".join(entry.get("tags", []))
        title = entry.get("title", "")
        body = entry.get("body", "")
        return f"{title}. Tags: {tags_csv}. {body}"

    @staticmethod
    def _content_hash(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            self.cache_path,
            vectors=self._vectors,
            doc_ids=np.array(self._doc_ids, dtype=object),
            content_hashes=np.array(self._content_hashes, dtype=object),
        )
