# Research Report: ChromaDB Semantic Search for Picobot Knowledge Base

**Date**: 2026-02-22
**Enquiries completed**: 7/7
**Verdict**: Implement as optional Phase 3 fallback. Consider sqlite-vec over ChromaDB for initial implementation.

---

## Executive Summary

Adding semantic vector search to Picobot's knowledge base is a moderate net positive. It addresses real retrieval failures (conceptual queries, synonym mismatches, cross-domain lookups) that keyword search handles poorly. All major AI agent frameworks (Mem0, Letta, LangChain, LlamaIndex) use vector search for memory retrieval, validating the approach.

However, the benefits must be weighed against dependency weight (ChromaDB + PyTorch = ~2.2 GB), index maintenance complexity, and the fact that Picobot's well-structured, agent-authored KB reduces the vocabulary mismatch problem that semantic search primarily solves.

The recommended approach: optional fallback, lightweight dependencies, markdown remains source of truth.

---

## 1. Recommended Architecture

### Search Flow (Phase 3 Addition)

```
search(query, topic?) -> results
  Phase 1: _search_frontmatter(query, topic)     # title + tags word overlap
    - if >= 3 results -> return
  Phase 2: _search_fulltext(query, topic)         # case-insensitive substring
    - merge with Phase 1, deduplicate
    - if >= 3 results -> return
  Phase 3: _search_semantic(query, topic)          # vector similarity (NEW)
    - merge with Phase 1+2, deduplicate
    - return top 10
```

Key design decisions:
- **Fallback only**: Semantic search runs only when Phases 1+2 return fewer than 3 results. No latency penalty on keyword-sufficient queries.
- **Graceful degradation**: `_semantic_available()` check. If chromadb/embeddings not installed, search works exactly as today.
- **Future upgrade path**: Can evolve to full hybrid search (parallel execution + RRF merge) by changing one condition and adding RRF scoring.

### Embedding Pipeline

```
store() -> write markdown -> compute embedding -> upsert to vector DB     (sync)
sync()  -> pull remote -> detect changed files (content hash) -> re-embed  (batch)
init()  -> if vector DB empty and files exist, batch embed all             (batch)
delete  -> on sync, scan for orphaned embeddings and remove                (cleanup)
```

### What to Embed

Construct embedding input from structured metadata + content:

```python
def _embedding_text(self, frontmatter: dict, body: str) -> str:
    title = frontmatter.get("title", "")
    tags = ", ".join(frontmatter.get("tags", []))
    topic = frontmatter.get("topic", "")
    return f"{title}. Topic: {topic}. Tags: {tags}. {body}"
```

### Content Hash for Incremental Re-Embedding

```python
def _content_hash(self, text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()
```

Store hash in vector DB metadata. On sync, compare hash to detect changed files. Only re-embed files where hash has changed.

---

## 2. Backend Recommendation: Two-Track Approach

### Track A: sqlite-vec (Recommended for Initial Implementation)

**Why**: Minimal dependencies (< 1 MB pure C extension), brute-force search is fast at Picobot's scale (100-1000 docs), standard SQL interface, runs anywhere SQLite runs.

**Trade-off**: No built-in embeddings — must bring your own embedding model. Brute-force scales linearly (slower at 10K+ docs). Fewer features than ChromaDB.

**Best for**: Keeping Picobot lightweight. The ~5-15 ms brute-force search at 1,000 docs is imperceptible.

### Track B: ChromaDB (Upgrade Path)

**Why**: Built-in embedding functions (11+ providers), PersistentClient for embedded use, mature API with upsert/metadata filtering, HNSW index for larger collections.

**Trade-off**: ~20 MB package + PyTorch dependency chain (~2 GB if using default local embeddings). HNSW index memory never shrinks.

**Best for**: When KB grows beyond 5,000 documents, or when built-in embedding management is worth the dependency cost.

### Recommended Dependency Structure

```toml
[project.optional-dependencies]
semantic = ["sentence-transformers>=2.0"]       # local embeddings
semantic-light = ["onnxruntime", "tokenizers"]  # lighter local embeddings
semantic-api = ["openai>=1.0"]                  # API-based embeddings (no local model)

# Backend options (choose one):
semantic-sqlite = ["sqlite-vec>=0.1"]           # lightweight backend
semantic-chroma = ["chromadb>=1.0"]             # full-featured backend
```

Install: `uv pip install -e ".[semantic,semantic-sqlite]"` for the lightweight stack, or `uv pip install -e ".[semantic-chroma]"` for ChromaDB with built-in embeddings.

---

## 3. Embedding Model Recommendation

### Default: all-MiniLM-L6-v2

- 384 dimensions, 14.7 ms/1K tokens, ~80 MB model
- ChromaDB's default, good enough for a fallback search phase
- Dated (2019 architecture, 56% MTEB top-5) but fast and proven

### Upgrade Options (Configurable)

| Model | When to Use | Dimensions | Quality |
|-------|-------------|-----------|---------|
| all-MiniLM-L6-v2 | Default / offline | 384 | Adequate |
| nomic-embed-text-v1 | Better quality, still local | 768 | Good |
| text-embedding-3-small | API available, best quality/cost | 1536 | High |
| BGE-small-en-v1.5 | Better than MiniLM, still light | 384 | Good |

Make embedding model configurable in `config.json`:

```json
{
  "knowledge": {
    "semantic_search": {
      "enabled": true,
      "backend": "sqlite-vec",
      "embedding": {
        "provider": "sentence-transformers",
        "model": "all-MiniLM-L6-v2"
      }
    }
  }
}
```

---

## 4. Performance Profile

### At 1,000 Documents (Picobot Target Scale)

| Metric | Value | Notes |
|--------|-------|-------|
| Index disk size | 12-25 MB (Chroma) / 1-3 MB (sqlite-vec) | Negligible |
| Index RAM | 4.5 MB (Chroma) / < 1 MB (sqlite-vec) | Negligible |
| Embedding model RAM | ~160 MB (PyTorch) / ~80 MB (ONNX) | Lazy-loaded |
| Query latency (embed) | 15-30 ms | Local MiniLM |
| Query latency (search) | 1-3 ms (HNSW) / 5-15 ms (brute-force) | Both fast |
| Total query latency | 20-45 ms | Only when Phase 3 is reached |
| Startup (ChromaDB client) | 50-200 ms | Index load |
| Startup (model load) | 2-5 seconds | First query only, lazy |
| Storage per document | ~1.5 KB (vectors) + ~1 KB (metadata) | Minimal |

### Latency Impact on Search

- **When Phase 1 or 2 succeeds** (estimated 40-70% of queries): **0 ms added**. Semantic search doesn't run.
- **When Phase 3 is needed**: **+20-45 ms** (embed query + search). Compare to current Phase 2 full-text search which reads all files from disk (~50-200 ms). Phase 3 may actually be *faster* than Phase 2 for large KBs.

---

## 5. Risk Assessment

| Risk | Severity | Mitigation |
|------|----------|------------|
| PyTorch dependency bloat | High | Optional extra. ONNX backend. API embeddings. |
| Index-markdown sync drift | Medium | Content hashing. Sync-time re-embed. Index is rebuildable. |
| HNSW index memory leak (ChromaDB) | Medium | Use sqlite-vec instead. Or periodic collection rebuild. |
| Embedding model first-load delay | Low | Lazy loading. Background preload on `picobot init`. |
| Embedding quality insufficient | Low | Configurable model. API option for better quality. |
| Feature unused (complexity waste) | Medium | Optional dependency. Telemetry on Phase 3 hit rate. |

---

## 6. Implementation Plan

### Phase 1: Foundation (Minimal Viable Semantic Search)

1. Add `_search_semantic()` method to `KnowledgeBase` class
2. Add `_semantic_available()` guard (returns False if dependencies missing)
3. Integrate as Phase 3 fallback in `search()` method
4. Embed on `store()` (synchronous, content hash tracked)
5. Config schema extension for `semantic_search` settings
6. Optional dependency group in `pyproject.toml`

### Phase 2: Sync Integration

1. Re-embed changed files on `kb sync` (content hash comparison)
2. Orphan cleanup (remove embeddings for deleted files)
3. Full re-embed on `picobot init` (if vector DB empty but files exist)
4. Handle embedding model changes (re-embed all on model config change)

### Phase 3: Quality and Evolution

1. Logging/telemetry: track Phase 3 hit rate and result quality
2. Evaluate upgrade to hybrid search (RRF merge) based on data
3. Evaluate chunking for long entries (> 512 tokens)
4. Benchmark against keyword-only search to quantify improvement

---

## 7. Key Findings by Enquiry

| # | Enquiry | Key Finding |
|---|---------|-------------|
| 1 | ChromaDB state | Mature (v1.5.1), stable API, Rust core, good Python client. Built-in embeddings are the main advantage. |
| 2 | Alternatives | sqlite-vec is the best lightweight alternative. LanceDB is strong but less mature. FAISS/Qdrant are poor fits for embedded use. |
| 3 | Embedding strategy | MiniLM default, configurable model. Embed on store (sync). Content hash for incremental re-embed. Embed title+tags+body. |
| 4 | Integration architecture | Phase 3 fallback is best initial approach. Hybrid RRF is the upgrade path. Option A+ (enhanced fallback) recommended. |
| 5 | Performance | Negligible storage/latency at 1,000 docs. Embedding model RAM (~160 MB) is the main cost. Lazy loading essential. |
| 6 | Other frameworks | All major frameworks use vector search for memory. Picobot's markdown-as-source-of-truth design is unique and superior. |
| 7 | Counter-perspective | Net positive (3.13/5). Justified as optional fallback. Not justified as mandatory or primary search method. |

---

## 8. Final Recommendation

**Implement semantic search as an optional Phase 3 fallback using sqlite-vec as the initial backend.**

Rationale:
- sqlite-vec has minimal dependencies (< 1 MB), aligning with Picobot's lightweight design
- Brute-force search is adequate (and even faster than HNSW) at 100-1000 documents
- Embedding model is the real dependency, and that's shared regardless of backend
- ChromaDB can be added as an alternative backend later if needed
- The fallback architecture means zero performance impact on queries satisfied by keyword search
- Markdown remains source of truth, vector index is a rebuildable cache

The architecture should be designed to support swapping backends (sqlite-vec vs ChromaDB) via config, so the choice is not permanently locked in.
