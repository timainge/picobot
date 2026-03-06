"""Embedding index for semantic KB search with HyPE question generation."""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path

import numpy as np

# Guard for optional nomic dependency
NOMIC_AVAILABLE = False
try:
    from nomic import embed as nomic_embed

    NOMIC_AVAILABLE = True
except ImportError:
    nomic_embed = None

logger = logging.getLogger(__name__)

HYPE_PROMPT_TEMPLATE = """Given this knowledge base entry, generate 5-10 questions an AI agent might ask when it needs this information. Focus on:
- Task-oriented: "How do I...", "What's the best way to..."
- Lookup: "What is...", "Where is..."
- Decision: "Should I...", "When should I..."

Title: {title}
Content: {body}

Return only the questions, one per line, no numbering."""


def generate_hype_questions(title: str, body: str, model: str | None = None) -> list[str]:
    """Generate hypothetical questions a document could answer using an LLM.

    Uses litellm.completion() (sync) to keep the pipeline sync-compatible.
    """
    from litellm import completion

    effective_model = model or "openai/gpt-5.2-mini"
    prompt = HYPE_PROMPT_TEMPLATE.format(title=title, body=body[:2000])

    response = completion(
        model=effective_model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=500,
        temperature=0.3,
    )
    text = response.choices[0].message.content
    return [q.strip() for q in text.strip().splitlines() if q.strip()]


class EmbeddingIndex:
    """
    Embedding-based search index for KB documents.

    Embeds documents using nomic-embed-text-v1.5, caches vectors in .npz format,
    and provides cosine similarity search. Optionally generates HyPE (Hypothetical
    Question Embedding) vectors for intent-based retrieval.
    """

    DIMENSIONS = 768  # nomic-embed-text-v1.5

    def __init__(self, cache_path: Path, inference_mode: str = "local",
                 hype_enabled: bool = False, hype_model: str | None = None):
        self.cache_path = cache_path
        self.inference_mode = inference_mode
        self.hype_enabled = hype_enabled
        self.hype_model = hype_model
        self._vectors: np.ndarray | None = None  # (N, 768)
        self._doc_ids: list[str] = []
        self._content_hashes: list[str] = []
        # HyPE state
        self._hype_vectors: np.ndarray | None = None  # (M, 768)
        self._hype_doc_ids: list[str] = []  # maps each HyPE vector to its source doc_id
        self._hype_questions: list[str] = []  # the question text for each HyPE vector
        self._hype_content_hashes: dict[str, str] = {}  # doc_id -> content_hash at HyPE gen time

    def build(self, entries: list[dict], hype: bool | None = None) -> None:
        """
        Embed all entries and save to .npz cache.

        entries: list of {doc_id: str, title: str, tags: list[str], body: str}
        hype: override hype_enabled for this call (None = use self.hype_enabled)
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

        # Generate HyPE questions if enabled
        do_hype = hype if hype is not None else self.hype_enabled
        if do_hype:
            self._build_hype(entries)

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
            # Load HyPE data if present
            if "hype_vectors" in data and data["hype_vectors"].size > 0:
                self._hype_vectors = data["hype_vectors"]
                self._hype_doc_ids = data["hype_doc_ids"].tolist()
                self._hype_questions = data["hype_questions"].tolist()
                hype_hash_keys = data.get("hype_hash_keys")
                hype_hash_vals = data.get("hype_hash_vals")
                if hype_hash_keys is not None and hype_hash_vals is not None:
                    self._hype_content_hashes = dict(zip(
                        hype_hash_keys.tolist(), hype_hash_vals.tolist()
                    ))
            return True
        except Exception:
            return False

    def update(self, changed_entries: list[dict], hype: bool | None = None) -> None:
        """
        Re-embed only entries with changed content hash.

        Entries not in changed_entries are kept as-is.
        New entries are appended. Changed entries are re-embedded in place.
        """
        if self._vectors is None:
            self.build(changed_entries, hype=hype)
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

        # Update HyPE for changed entries
        do_hype = hype if hype is not None else self.hype_enabled
        if do_hype:
            self._update_hype(to_embed)

        self._save_cache()

    def search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        """
        Cosine similarity search over doc + HyPE vectors. Returns [(doc_id, score)].

        Searches both document vectors and HyPE question vectors.
        For each doc_id, takes the max score across doc and HyPE hits.
        """
        if self._vectors is None or len(self._doc_ids) == 0:
            return []

        query_vec = self._embed_texts([query])[0]
        norm = np.linalg.norm(query_vec)
        if norm > 0:
            query_vec = query_vec / norm

        # Score against document vectors
        doc_scores: dict[str, float] = {}
        scores = self._vectors @ query_vec
        for i, s in enumerate(scores):
            if s > 0:
                doc_id = self._doc_ids[i]
                doc_scores[doc_id] = max(doc_scores.get(doc_id, 0), float(s))

        # Score against HyPE vectors
        if self._hype_vectors is not None and len(self._hype_doc_ids) > 0:
            hype_scores = self._hype_vectors @ query_vec
            for i, s in enumerate(hype_scores):
                if s > 0:
                    doc_id = self._hype_doc_ids[i]
                    doc_scores[doc_id] = max(doc_scores.get(doc_id, 0), float(s))

        # Sort by score descending, take top_k
        ranked = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
        return ranked[:top_k]

    def add_hype_vectors(self, doc_id: str, questions: list[str]) -> None:
        """Add HyPE question vectors for a single document.

        Embeds the questions and appends to the HyPE index.
        Removes any existing HyPE vectors for this doc_id first.
        """
        if not questions:
            return

        # Remove existing HyPE vectors for this doc
        self._remove_hype_for_doc(doc_id)

        # Embed questions
        q_vectors = self._embed_texts(questions)
        norms = np.linalg.norm(q_vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        q_vectors = q_vectors / norms

        if self._hype_vectors is None:
            self._hype_vectors = q_vectors
        else:
            self._hype_vectors = np.vstack([self._hype_vectors, q_vectors])

        self._hype_doc_ids.extend([doc_id] * len(questions))
        self._hype_questions.extend(questions)

    def _build_hype(self, entries: list[dict]) -> None:
        """Generate and embed HyPE questions for all entries."""
        self._hype_vectors = None
        self._hype_doc_ids = []
        self._hype_questions = []
        self._hype_content_hashes = {}

        for entry in entries:
            doc_id = entry["doc_id"]
            try:
                questions = generate_hype_questions(
                    entry.get("title", ""),
                    entry.get("body", ""),
                    model=self.hype_model,
                )
                if questions:
                    self.add_hype_vectors(doc_id, questions)
                    self._hype_content_hashes[doc_id] = self._content_hash(entry["body"])
            except Exception:
                logger.warning("HyPE generation failed for %s, skipping", doc_id)

    def _update_hype(self, changed_entries: list[dict]) -> None:
        """Regenerate HyPE questions only for entries whose content changed."""
        for entry in changed_entries:
            doc_id = entry["doc_id"]
            new_hash = self._content_hash(entry["body"])
            old_hash = self._hype_content_hashes.get(doc_id)

            if old_hash == new_hash:
                continue

            try:
                questions = generate_hype_questions(
                    entry.get("title", ""),
                    entry.get("body", ""),
                    model=self.hype_model,
                )
                if questions:
                    self.add_hype_vectors(doc_id, questions)
                    self._hype_content_hashes[doc_id] = new_hash
            except Exception:
                logger.warning("HyPE generation failed for %s, skipping", doc_id)

    def _remove_hype_for_doc(self, doc_id: str) -> None:
        """Remove all HyPE vectors for a given doc_id."""
        if self._hype_vectors is None or not self._hype_doc_ids:
            return

        keep_mask = [did != doc_id for did in self._hype_doc_ids]
        if all(keep_mask):
            return  # nothing to remove

        if not any(keep_mask):
            # All removed
            self._hype_vectors = None
            self._hype_doc_ids = []
            self._hype_questions = []
            return

        keep_indices = [i for i, keep in enumerate(keep_mask) if keep]
        self._hype_vectors = self._hype_vectors[keep_indices]
        self._hype_doc_ids = [self._hype_doc_ids[i] for i in keep_indices]
        self._hype_questions = [self._hype_questions[i] for i in keep_indices]

    def _embed_texts(self, texts: list[str]) -> np.ndarray:
        """Embed texts using nomic model. Returns (N, 768) array."""
        if not NOMIC_AVAILABLE:
            raise RuntimeError(
                "Embedding requires nomic[local]. Install with: "
                "uv pip install 'nomic[local]'"
            )

        # Suppress nomic's tqdm "Embedding texts: ..." progress bar
        old_val = os.environ.get("TQDM_DISABLE")
        os.environ["TQDM_DISABLE"] = "1"
        try:
            output = nomic_embed.text(
                texts,
                model="nomic-embed-text-v1.5",
                task_type="search_document",
                inference_mode=self.inference_mode,
            )
        finally:
            if old_val is None:
                os.environ.pop("TQDM_DISABLE", None)
            else:
                os.environ["TQDM_DISABLE"] = old_val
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

        save_kwargs = {
            "vectors": self._vectors,
            "doc_ids": np.array(self._doc_ids, dtype=object),
            "content_hashes": np.array(self._content_hashes, dtype=object),
        }

        # Save HyPE data
        if self._hype_vectors is not None and len(self._hype_doc_ids) > 0:
            save_kwargs["hype_vectors"] = self._hype_vectors
            save_kwargs["hype_doc_ids"] = np.array(self._hype_doc_ids, dtype=object)
            save_kwargs["hype_questions"] = np.array(self._hype_questions, dtype=object)
            save_kwargs["hype_hash_keys"] = np.array(list(self._hype_content_hashes.keys()), dtype=object)
            save_kwargs["hype_hash_vals"] = np.array(list(self._hype_content_hashes.values()), dtype=object)
        else:
            # Save empty arrays so load() can detect absence
            save_kwargs["hype_vectors"] = np.array([], dtype=np.float32)
            save_kwargs["hype_doc_ids"] = np.array([], dtype=object)
            save_kwargs["hype_questions"] = np.array([], dtype=object)
            save_kwargs["hype_hash_keys"] = np.array([], dtype=object)
            save_kwargs["hype_hash_vals"] = np.array([], dtype=object)

        np.savez(self.cache_path, **save_kwargs)
