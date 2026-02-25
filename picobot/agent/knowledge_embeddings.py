"""Embedding index for semantic KB search."""

import hashlib
from pathlib import Path

import numpy as np


class EmbeddingIndex:
    """Embeds KB documents, caches vectors, provides cosine similarity search."""

    def __init__(self, data_dir: Path, inference_mode: str = "local"):
        self.data_dir = data_dir
        self.inference_mode = inference_mode
        self.cache_path = data_dir / "embeddings.npz"
        self.vectors = None       # (N, 768) float32
        self.doc_ids = None       # list[str]
        self.content_hashes = None  # list[str]
        self._loaded = False

    def build(self, entries: list[dict]) -> None:
        """Build the index from scratch from a list of entries."""
        self.data_dir.mkdir(parents=True, exist_ok=True)

        texts = [self._embedding_text(e) for e in entries]
        vecs = self._embed_texts(texts)

        doc_ids = [e["doc_id"] for e in entries]
        content_hashes = [self.content_hash(e["body"]) for e in entries]

        np.savez_compressed(
            self.cache_path,
            vectors=vecs,
            doc_ids=np.array(doc_ids),
            content_hashes=np.array(content_hashes),
        )

        self.vectors = vecs
        self.doc_ids = doc_ids
        self.content_hashes = content_hashes
        self._loaded = True

    def load(self) -> bool:
        """Load cached index from disk. Returns True on success."""
        if not self.cache_path.exists():
            return False

        data = np.load(self.cache_path, allow_pickle=True)
        self.vectors = data["vectors"].astype(np.float32)
        self.doc_ids = list(data["doc_ids"].astype(str))
        self.content_hashes = list(data["content_hashes"].astype(str))
        self._loaded = True
        return True

    def update(self, entries: list[dict]) -> int:
        """Incrementally update index, re-embedding only changed/new entries."""
        if not self._loaded:
            if not self.load():
                self.build(entries)
                return len(entries)

        existing_ids = {doc_id: i for i, doc_id in enumerate(self.doc_ids)}

        # Categorise entries
        to_embed_indices = []   # indices into entries list
        for idx, entry in enumerate(entries):
            doc_id = entry["doc_id"]
            new_hash = self.content_hash(entry["body"])
            if doc_id not in existing_ids:
                to_embed_indices.append(idx)
            elif self.content_hashes[existing_ids[doc_id]] != new_hash:
                to_embed_indices.append(idx)

        if not to_embed_indices:
            return 0

        # Embed only changed/new entries
        texts = [self._embedding_text(entries[i]) for i in to_embed_indices]
        new_vecs = self._embed_texts(texts)

        # Build updated arrays from current state
        updated_ids = list(self.doc_ids)
        updated_hashes = list(self.content_hashes)
        updated_vecs = list(self.vectors)

        id_to_pos = {doc_id: i for i, doc_id in enumerate(updated_ids)}

        for batch_pos, entry_idx in enumerate(to_embed_indices):
            entry = entries[entry_idx]
            doc_id = entry["doc_id"]
            new_hash = self.content_hash(entry["body"])
            vec = new_vecs[batch_pos]

            if doc_id in id_to_pos:
                pos = id_to_pos[doc_id]
                updated_vecs[pos] = vec
                updated_hashes[pos] = new_hash
            else:
                id_to_pos[doc_id] = len(updated_ids)
                updated_ids.append(doc_id)
                updated_hashes.append(new_hash)
                updated_vecs.append(vec)

        self.vectors = np.array(updated_vecs, dtype=np.float32)
        self.doc_ids = updated_ids
        self.content_hashes = updated_hashes

        self.data_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            self.cache_path,
            vectors=self.vectors,
            doc_ids=np.array(self.doc_ids),
            content_hashes=np.array(self.content_hashes),
        )

        return len(to_embed_indices)

    def search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        """Return top-k (doc_id, score) pairs for a query string."""
        if self.vectors is None or len(self.vectors) == 0:
            return []

        query_vecs = self._embed_texts([query])
        query_vec = query_vecs[0]  # shape (768,)

        scores = self.vectors @ query_vec
        top_k_idx = np.argsort(scores)[-top_k:][::-1]

        return [
            (self.doc_ids[i], float(scores[i]))
            for i in top_k_idx
            if scores[i] > 0
        ]

    @staticmethod
    def content_hash(text: str) -> str:
        """Return MD5 hex digest of text for change detection."""
        return hashlib.md5(text.encode()).hexdigest()

    def _embed_texts(self, texts: list[str]) -> np.ndarray:
        """Embed a list of texts using Nomic, return L2-normalised (N, 768) array."""
        from nomic import embed

        output = embed.text(
            texts,
            model="nomic-embed-text-v1.5",
            inference_mode=self.inference_mode,
            dimensionality=768,
        )
        vecs = np.array(output["embeddings"], dtype=np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1
        return vecs / norms

    def _embedding_text(self, entry: dict) -> str:
        """Construct the text to embed for a KB entry."""
        title = entry.get("title", "")
        tags_csv = ", ".join(entry.get("tags", []))
        body = entry.get("body", "")
        return f"{title}. Tags: {tags_csv}. {body}"
