# Early Research: ChromaDB Semantic Search for Picobot Knowledge Base

> **Superseded**: This was the initial research (2026-02-22). The follow-up research in [report.md](report.md) corrected several findings here (ChromaDB dependency weight, embedding model choice) and arrived at a different architecture (numpy + Nomic + FTS5 instead of sqlite-vec + MiniLM). See [implementation-plan.md](implementation-plan.md) for the current plan.
>
> This document is retained for the ChromaDB-specific enquiry findings and performance data, which remain useful as an upgrade-path reference.

**Date**: 2026-02-22
**Enquiries completed**: 7/7

---

## Executive Summary

Adding semantic vector search to Picobot's knowledge base addresses real retrieval failures (conceptual queries, synonym mismatches, cross-domain lookups) that keyword search handles poorly. All major AI agent frameworks (Mem0, Letta, LangChain, LlamaIndex) use vector search for memory retrieval, validating the approach. Markdown remains source of truth; the vector index is a rebuildable cache.

---

## 1. Embedding Pipeline Patterns

> The search architecture from this early research (cascade with early return) was replaced by the three-retriever RRF fusion design in [report.md](report.md). The embedding lifecycle patterns below remain valid.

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

## 2. Performance Profile (ChromaDB-specific)

### At 1,000 Documents (Picobot Target Scale)

| Metric | Value | Notes |
|--------|-------|-------|
| Index disk size | 12-25 MB (Chroma) / 1-3 MB (sqlite-vec) | Negligible |
| Index RAM | 4.5 MB (Chroma) / < 1 MB (sqlite-vec) | Negligible |
| Embedding model RAM | ~160 MB (PyTorch) / ~80 MB (ONNX) | Lazy-loaded |
| Query latency (embed) | 15-30 ms | Local MiniLM |
| Query latency (search) | 1-3 ms (HNSW) / 5-15 ms (brute-force) | Both fast |
| Total query latency | 20-45 ms | Embed query + search |
| Startup (ChromaDB client) | 50-200 ms | Index load |
| Startup (model load) | 2-5 seconds | First query only, lazy |
| Storage per document | ~1.5 KB (vectors) + ~1 KB (metadata) | Minimal |

### Latency Impact

At 1,000 docs, vector search adds ~20-45ms (embed query + search). Both ChromaDB HNSW and brute-force are fast at this scale — the embedding step dominates.

---

## 3. Key Findings by Enquiry

| # | Enquiry | Key Finding |
|---|---------|-------------|
| 1 | ChromaDB state | Mature (v1.5.1), stable API, Rust core, good Python client. Built-in embeddings are the main advantage. |
| 2 | Alternatives | sqlite-vec is the best lightweight alternative. LanceDB is strong but less mature. FAISS/Qdrant are poor fits for embedded use. |
| 3 | Embedding strategy | MiniLM default, configurable model. Embed on store (sync). Content hash for incremental re-embed. Embed title+tags+body. |
| 4 | Integration architecture | Fallback was the initial recommendation. Hybrid RRF with three retrievers was adopted instead — see [report.md](report.md). |
| 5 | Performance | Negligible storage/latency at 1,000 docs. Embedding model RAM (~160 MB) is the main cost. Lazy loading essential. |
| 6 | Other frameworks | All major frameworks use vector search for memory. Picobot's markdown-as-source-of-truth design is unique and superior. |
| 7 | Counter-perspective | Net positive (3.13/5). Justified as optional fallback. Not justified as mandatory or primary search method. |

