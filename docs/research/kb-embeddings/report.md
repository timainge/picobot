# KB Embedding Strategy for Picobot

**Research Date**: 2026-02-25
**Lines of Enquiry**: 7/7 completed
**Prior Research**: [chromadb-semantic-search](../chromadb-semantic-search/report.md)

---

## Executive Summary

Picobot can have high-quality semantic search with **zero database dependency** and **under 50 MB memory overhead**. The recommended architecture:

1. **Nomic embeddings** (`nomic-embed-text-v1.5`) — MTEB 62.28, Apache 2.0, local+remote from a single API call, Matryoshka dimensions (use 256d for 61.04 MTEB at 1/3 the storage of 768d)
2. **HyPE indexing** — generate 5-10 hypothetical questions per KB entry at write time, embed those (not the document). Up to +42pp context precision for intent-based agent queries
3. **No database** — cache embeddings in a gitignored `.npz` file, load into numpy on init, brute-force cosine similarity. 1000 docs at 256d = 1 MB memory, <0.1ms query time
4. **Three-retriever RRF fusion** — frontmatter tags (Phase 1) + SQLite FTS5 in-memory (Phase 2) + numpy vector search (Phase 3), combined via Reciprocal Rank Fusion (~15 lines of Python)
5. **Don't store embeddings in frontmatter** — re-embedding 1000 docs takes 2-6 seconds on CPU; frontmatter storage adds 273% file size overhead and destroys git diffs for a 3-second optimization

This approach adds **zero new dependencies** to picobot's required install (numpy is already present). Nomic local inference (`nomic[local]`) and faiss-cpu are optional extras for when the KB grows.

---

## 1. Embedding Model: Nomic Wins

### Comparison

| | nomic-embed-text-v1.5 | all-MiniLM-L6-v2 | text-embedding-3-small |
|---|---|---|---|
| **MTEB (avg)** | 62.28 (768d) / 61.04 (256d) | ~56 (384d) | ~62.3 (1536d) |
| **Parameters** | 137M | 22.7M | Unknown |
| **Max tokens** | 8,192 | 256 | 8,191 |
| **Dimensions** | 64-768 (Matryoshka) | 384 (fixed) | 256-3072 |
| **Local inference** | Yes (GPT4All, GGUF) | Yes (sentence-transformers) | No |
| **API** | Nomic Atlas (~$0.10/1M tokens) | No | OpenAI ($0.02/1M tokens) |
| **License** | Apache 2.0 | Apache 2.0 | Proprietary |
| **Model size (local)** | 140 MB (Q8_0 GGUF) | 80 MB (ONNX) | N/A |
| **Local+remote unified** | Yes (inference_mode param) | No | No |

### Why Nomic

- **6 MTEB points above MiniLM** at full dimensionality — that's a meaningful retrieval quality gap
- **Matryoshka dimensions**: at 256d, still 5 points above MiniLM (61.04 vs ~56), at 1/3 the vector size. This means 1/3 the memory, 1/3 the storage, 3x faster brute-force
- **8,192 token context** vs MiniLM's 256 — can embed entire KB documents without truncation
- **Single API for local and remote**: `inference_mode='local'` uses GPT4All (no API key), `inference_mode='remote'` uses Nomic API (faster for batch), `inference_mode='dynamic'` auto-selects. Embeddings are compatible across modes
- **Apache 2.0 with open training data** — fully open, no usage restrictions

### Recommended Configuration

```python
# Local mode (default, no API key needed)
from nomic import embed
output = embed.text(texts, model='nomic-embed-text-v1.5', inference_mode='local', dimensionality=256)

# Remote mode (faster for batch re-embedding)
output = embed.text(texts, model='nomic-embed-text-v1.5', inference_mode='remote', dimensionality=256)
```

Use **256 dimensions** — best quality/size tradeoff for picobot's scale. 1000 docs * 256 dims * 4 bytes = **1 MB** total embedding storage.

---

## 2. Don't Store Embeddings in Frontmatter

This was the user's most creative question, and the answer is clear: **don't do it**.

### The Math

| Metric | Value |
|--------|-------|
| 256-dim float32 vector, base64 | ~1,365 bytes |
| 768-dim float32 vector, base64 | ~4,096 bytes |
| Typical KB file size | ~1,500 bytes |
| Size increase per file (256d) | +91% |
| Size increase per file (768d) | +273% |
| Re-embedding 1000 docs on CPU (MiniLM) | ~1 second |
| Re-embedding 1000 docs on CPU (Nomic) | ~2-4 seconds |
| Model load time | ~1-3 seconds |
| **Total cold start** | **2-6 seconds** |

### Why Not

1. **Git diffs become unreadable** — every content edit produces a multi-KB base64 diff that drowns actual changes
2. **Repository bloat** — 500 docs edited 10 times each = ~20 MB of embedding delta in git history (base64 has poor delta compression)
3. **The model must load anyway** — you need it at query time for embedding the search query, so frontmatter only defers the load cost, doesn't eliminate it
4. **2-6 seconds is not a problem** — this happens once on init, not per-query

### What to Do Instead

Cache embeddings in a **gitignored sidecar file**:

```python
# Save: ~/.picobot/data/embeddings.npz (gitignored)
np.savez_compressed('embeddings.npz',
    vectors=embeddings,        # (N, 256) float32
    doc_ids=doc_ids,           # string array
    content_hashes=hashes)     # for invalidation

# Load: instant on subsequent inits
data = np.load('embeddings.npz')
# Only re-embed docs where content_hash changed
```

Content-hash based invalidation: hash each doc's body, compare to stored hashes, only re-embed changed docs. After the first init, subsequent startups re-embed only new/modified entries.

---

## 3. What to Embed: HyPE (Hypothetical Questions)

### The Problem

Agent queries are intent-based: *"find information about error recovery patterns"*, *"what do I know about deployment"*. These match poorly against document text because the linguistic form of a question is very different from the form of an answer.

### The Solution: Hypothetical Question Embedding (HyPE)

For each KB entry, generate 5-10 questions the document could answer. Embed those questions. At query time, match query against question embeddings (question-to-question matching is much higher fidelity than question-to-document).

**Benchmarks**: HyPE shows up to **+42 percentage points** in context precision and **+45 percentage points** in claim recall vs standard document embedding.

### Implementation

At `kb store` time, after writing the markdown file:

```python
QUESTION_PROMPT = """Given this knowledge base entry, generate 5-10 questions
that an AI agent might ask when it needs this information. Focus on:
- Task-oriented questions ("How do I...", "What's the best way to...")
- Lookup questions ("What is...", "Where is...")
- Decision questions ("Should I...", "When should I...")

Document:
{title}
{body}

Questions (one per line):"""

questions = llm.generate(QUESTION_PROMPT.format(title=title, body=body))
question_embeddings = embed.text(questions.split('\n'), model='nomic-embed-text-v1.5', dimensionality=256)
```

Store the generated questions in the sidecar embeddings file alongside the vectors. Each question maps back to its source document.

### User's "As an Agent I Need To" Idea

The user's intuition was exactly right — but HyPE is the formalized, benchmarked version. Instead of manually writing use-case descriptions, let the LLM generate them. The questions naturally capture agent intent patterns.

### Don't Chunk

At 500-2000 words per KB entry, documents are already coherent semantic units. Chunking yields only 1-4 chunks per doc and provides marginal benefit. Embed the full document alongside the HyPE questions — return the full document on match.

---

## 4. No Database: Numpy Brute-Force

### Architecture

```
Init (2-6 seconds, once):
  1. Load embeddings.npz (or re-embed if stale)
  2. Build in-memory indexes:
     - numpy array for vector search
     - sqlite3 :memory: FTS5 table
     - Python dict for frontmatter

Query (<25ms):
  Phase 1: frontmatter tag/title matching (existing)
  Phase 2: SQLite FTS5 BM25 (new, in-memory)
  Phase 3: numpy cosine similarity (new, in-memory)
  Fuse: RRF across all three phases
```

### Why Not FAISS or Any Library

At 1000 docs with 256-dim vectors:

| Approach | Query time | Memory | Dependencies | LOC |
|----------|-----------|--------|-------------|-----|
| **numpy dot product** | ~0.05 ms | 1 MB | **None (already have numpy)** | ~20 |
| faiss IndexFlatIP | ~0.1 ms | 1 MB + 3.5 MB package | faiss-cpu | ~30 |
| usearch | ~0.05 ms | 1 MB + 400 KB package | usearch | ~25 |
| sqlite-vec | ~5-15 ms | ~1 MB | sqlite-vec | ~40 |

**Numpy wins** — zero new dependencies, 3 lines of search code, fast enough at this scale:

```python
# Search (the entire vector search implementation)
query_vec = embed.text([query], model='nomic-embed-text-v1.5', dimensionality=256)[0]
query_vec = query_vec / np.linalg.norm(query_vec)  # normalize
scores = embeddings @ query_vec  # cosine similarity (embeddings pre-normalized)
top_k = np.argsort(scores)[-10:][::-1]
```

Graduate to faiss-cpu if KB exceeds 5,000 docs. Graduate to HNSW (usearch or faiss IVF) if KB exceeds 50,000 docs. Picobot's 100-1000 doc range is firmly in numpy territory.

### Memory Budget

| Component | Memory |
|-----------|--------|
| Nomic model (local, loaded) | ~140 MB (loaded on demand, unloaded after batch embed) |
| 1000 doc embeddings (256d) | 1 MB |
| 5000 HyPE question embeddings (256d) | 5 MB |
| SQLite FTS5 in-memory | ~2-5 MB |
| Frontmatter index (Python dicts) | ~1 MB |
| **Total (search-time, model unloaded)** | **~10 MB** |

---

## 5. Hybrid Search with RRF

### Three Retrievers

**Retriever 1: Frontmatter** (existing Phase 1)
- Exact match on tags, word overlap on title
- Returns ranked list of doc IDs
- Catches: exact tag matches, title keywords

**Retriever 2: SQLite FTS5** (new, replaces Phase 2 substring search)
- BM25 ranking with Porter stemming
- Built on in-memory `:memory:` SQLite database, rebuilt on init (~50-100ms for 1000 docs)
- Zero new dependencies (Python stdlib `sqlite3`)
- Catches: keyword matches, partial phrases, stemmed variants

**Retriever 3: Numpy vector search** (new Phase 3)
- Cosine similarity on HyPE question embeddings + full-doc embeddings
- Catches: semantic matches, intent alignment, synonym bridging

### Reciprocal Rank Fusion

```python
def rrf_fuse(ranked_lists: list[list[str]], k: int = 60) -> list[str]:
    """Fuse multiple ranked result lists using RRF."""
    scores = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked):
            scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank + 1)
    return sorted(scores, key=scores.get, reverse=True)

# Usage
results = rrf_fuse([
    frontmatter_results,  # Phase 1
    fts_results,          # Phase 2
    vector_results,       # Phase 3
])
```

RRF requires no score normalization, handles different score scales naturally, and is ~15 lines of Python. The `k=60` constant prevents any single retriever from dominating.

---

## 6. ChromaDB: Correcting the Prior Research

The prior research was wrong about ChromaDB's weight. Key corrections:

| Claim | Prior Research | Actual |
|-------|---------------|--------|
| Requires PyTorch | Yes (2.2 GB) | **No** — default uses ONNX (~17 MB) |
| Total install size | 2.2 GB | **~150-180 MB** (with ONNX model cache) |
| Requires server | Implied | **No** — `PersistentClient` is fully embedded |
| Cross-collection search | Not assessed | **Not supported** — use single collection with metadata |

### Should Picobot Use ChromaDB?

**Not for MVP.** The numpy+FTS5 approach is simpler, lighter (~10 MB vs ~180 MB), and adequate at picobot's scale. ChromaDB adds value when:

- KB exceeds 5,000 docs (HNSW beats brute-force)
- You want persistent indexes that survive process restart without re-embedding
- You want built-in metadata filtering integrated with vector search
- You want automatic embedding (pass text, get vectors)

**If ChromaDB is adopted later**, use a single collection with `topic` metadata field, not one collection per topic:

```python
client = chromadb.PersistentClient(path="~/.picobot/data/chroma")
collection = client.get_or_create_collection("knowledge_base")

# Add with metadata
collection.add(
    documents=[body],
    metadatas=[{"topic": "domains", "tags": "python,concurrency", "type": "kb_entry"}],
    ids=[entry_id]
)

# Search with metadata filter
results = collection.query(
    query_texts=[query],
    where={"topic": "domains"},  # optional topic filter
    n_results=10
)
```

To use Nomic embeddings with ChromaDB instead of the default MiniLM:

```python
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2  # default
# OR provide a custom embedding function wrapping nomic
```

### Bloat Caveat

ChromaDB ships grpcio, kubernetes, and uvicorn as hard dependencies even for embedded mode (~20 MB wasted). There is no `chromadb[lite]` option. This is an upstream packaging issue.

---

## 7. Unified Retrieval Pipeline

### Document Type Handling

| Document Type | In Vector Index? | In FTS Index? | Always in Context? | Weight Boost |
|--------------|-----------------|--------------|-------------------|-------------|
| KB entries (self/, user/, projects/, domains/) | Yes + HyPE questions | Yes | No | 1.0x (baseline) |
| Journal entries (journal/) | Yes | Yes | No | 0.8x + recency decay |
| Skills (SKILL.md) | Yes | Yes | Only `always: true` skills | 1.2x |
| Root README.md | No | No | **Yes** (already injected) | N/A |
| Per-topic README.md | No | No | No (template files) | N/A |
| Soul/identity docs | No | No | **Yes** (deterministic injection) | N/A |
| TODO.md, SCRATCH.md | No | Keyword only | Session-dependent | N/A |
| Session logs, traces | No | No | No | N/A |

### Key Insight: Soul Docs Don't Belong in Search

Identity/personality/preference documents should be **deterministically injected** into every system prompt (as picobot already does with README.md). Retrieval is lossy — search might not return them for a given query, but they're relevant to *every* query. Keep them out of the vector index entirely.

### Weighting with RRF

For document types that need boosting, use Weighted Reciprocal Rank Fusion:

```python
def wrrf_fuse(ranked_lists: list[list[str]], weights: list[float], k: int = 60) -> list[str]:
    scores = {}
    for ranked, weight in zip(ranked_lists, weights):
        for rank, doc_id in enumerate(ranked):
            scores[doc_id] = scores.get(doc_id, 0) + weight / (k + rank + 1)
    # Apply type boost
    for doc_id in scores:
        scores[doc_id] *= type_boost.get(doc_type(doc_id), 1.0)
    return sorted(scores, key=scores.get, reverse=True)

type_boost = {
    'kb_entry': 1.0,
    'skill': 1.2,     # skills slightly boosted for capability discovery
    'journal': 0.8,   # journal slightly demoted (raw captures)
}
```

### Recency Decay (Journal Only)

Journal entries are raw captures that lose relevance over time. Apply exponential decay:

```python
import math, time

def recency_weight(updated_timestamp: float, half_life_days: float = 30) -> float:
    age_days = (time.time() - updated_timestamp) / 86400
    return math.exp(-0.693 * age_days / half_life_days)  # 0.693 = ln(2)
```

30-day half-life: a 1-day-old journal entry gets 0.98x, a 30-day-old gets 0.5x, a 90-day-old gets 0.125x. KB entries (stable, processed knowledge) get no decay.

---

## 8. Recommended Implementation Plan

### Phase 8 Addition (~300-400 LOC total)

**Step 1: Embedding infrastructure** (~100 LOC)
- `picobot/agent/knowledge_embeddings.py`
- Nomic embed wrapper with local/remote mode
- Sidecar `.npz` cache with content-hash invalidation
- HyPE question generation at `kb store` time

**Step 2: Search upgrade** (~150 LOC)
- Replace Phase 2 substring search with SQLite FTS5 `:memory:`
- Add Phase 3 numpy vector search over HyPE + full-doc embeddings
- RRF fusion across all three phases
- Type boosting and recency decay

**Step 3: Optional deps** (~50 LOC)
- Guard behind `EMBEDDINGS_AVAILABLE` sentinel
- `pip install picobot[embeddings]` adds `nomic[local]`
- Graceful fallback: if nomic not installed, search works exactly as today (Phase 1 + Phase 2 only)

### Dependency Budget

| Package | Size | Required? |
|---------|------|-----------|
| numpy | Already installed | Yes |
| sqlite3 | Python stdlib | Yes |
| nomic | ~5 MB | Optional (`picobot[embeddings]`) |
| nomic[local] (GPT4All) | ~50 MB | Optional (for offline) |
| Nomic GGUF model | ~140 MB | Downloaded on first use |
| **Total new** | **~5 MB required, ~195 MB with local model** | |

### Scale Milestones

| KB Size | Approach | Change Needed |
|---------|----------|--------------|
| 100-1000 | numpy brute-force + FTS5 in-memory | Baseline (this plan) |
| 1000-5000 | faiss-cpu IndexFlatIP | Swap numpy for faiss (~10 LOC) |
| 5000+ | ChromaDB PersistentClient or faiss IVF | Significant refactor |
| 10000+ | ChromaDB with HNSW + persistent FTS | Full DB mode |

---

## Open Questions

1. **HyPE generation cost**: Generating 5-10 questions per doc requires an LLM call at index time. At $0.003/1K tokens (Haiku) and ~500 tokens per doc, 1000 docs = ~$1.50. Acceptable? Could use a local model for cost-free generation.

2. **Nomic API pricing shift**: Sources mention Nomic may have moved to seat-based pricing in 2025. Verify current pricing before relying on remote inference for batch re-embedding.

3. **Cross-KB search for federated KB**: When Phase 10 federated KB arrives, each remote KB would need its own embeddings cache. The numpy approach scales cleanly (concatenate arrays from multiple remotes), but HyPE questions would need to be generated per-remote.

4. **Query embedding model load time**: If using local Nomic for query-time embedding, the model loads ~1-3 seconds. Should this be loaded once at process start and kept in memory, or loaded on demand? If picobot's daemon is long-running, keep it loaded. If CLI one-shot, load on demand.

---

## Sources

See individual enquiry files for detailed source tables:
- [enquiry-1.md](enquiry-1.md) — Nomic embeddings (7 Tier 1 sources from HuggingFace + Nomic docs)
- [enquiry-2.md](enquiry-2.md) — Frontmatter storage feasibility
- [enquiry-3.md](enquiry-3.md) — What to embed (HyPE, Mem0, Letta, RAPTOR)
- [enquiry-4.md](enquiry-4.md) — FAISS and numpy in-memory search
- [enquiry-5.md](enquiry-5.md) — Hybrid search without a DB (SQLite FTS5, RRF)
- [enquiry-6.md](enquiry-6.md) — ChromaDB as embedded library
- [enquiry-7.md](enquiry-7.md) — Unified retrieval pipeline (Mem0, Letta, weighting)
