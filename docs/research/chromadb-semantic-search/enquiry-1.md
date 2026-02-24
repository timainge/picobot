# Enquiry 1: ChromaDB Current State

**Question**: What is ChromaDB's current state — version, API stability, Python client quality, embedding models supported, performance characteristics?

## Findings

### Version and Release Cadence

- **Latest stable version**: 1.5.1 (released 2026-02-19)
- **Release cadence**: New tagged versions on PyPI/npm every Monday, hotfixes at any time
- **Python support**: Python >= 3.9
- **License**: Apache 2.0
- **Package size**: ~20-22 MB wheel, 2.4 MB source distribution

The project has reached maturity with the 1.x series. The 1.0.0 release (2025) marked the Rust-core rewrite and a stability milestone. Subsequent releases (1.1 through 1.5) have been additive without breaking API changes.

### API Stability

The API has been stable since 1.0.0. Key client modes:

- **`chromadb.Client()`** — ephemeral in-memory client (for testing)
- **`chromadb.PersistentClient(path="./chroma_db")`** — local persistent storage, data auto-saved to disk
- **`chromadb.HttpClient(host, port)`** — connects to a running Chroma server

Core collection operations are straightforward:

```python
import chromadb

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection("kb_entries")

# Add with metadata
collection.add(
    documents=["markdown content here"],
    metadatas=[{"topic": "projects", "title": "My Entry", "tags": "python,ai"}],
    ids=["projects/my-entry.md"]
)

# Upsert (update or insert)
collection.upsert(
    documents=["updated content"],
    metadatas=[{"topic": "projects", "title": "My Entry"}],
    ids=["projects/my-entry.md"]
)

# Query
results = collection.query(
    query_texts=["how to configure the agent"],
    n_results=5,
    where={"topic": "projects"}  # optional metadata filter
)
```

The `upsert` operation is particularly relevant for Picobot — it allows re-embedding on content change without needing separate add/update logic.

### Embedding Models Supported

ChromaDB ships with wrappers for 11+ embedding providers. The Python package includes all embedding functions:

**Local (no API key needed):**
- Sentence Transformers (default: `all-MiniLM-L6-v2`, 384 dimensions)
- Hugging Face Transformers (local library)
- Hugging Face Embedding Server

**API-based:**
- OpenAI (`text-embedding-3-small`, `text-embedding-3-large`, `text-embedding-ada-002`)
- Cohere (multilingual support)
- Google Generative AI
- Mistral
- Jina AI
- Together AI
- Cloudflare Workers AI

The default `all-MiniLM-L6-v2` runs locally with no API key, downloading the model on first use (~80 MB). This is important for Picobot's design — it can work fully offline.

### Performance Characteristics

The 1.0+ Rust-core rewrite delivered significant improvements:

- **4x faster** writes and queries compared to pre-1.0 Python-only implementation
- True multithreading (no Python GIL bottleneck)
- HNSW index (via hnswlib C++ bindings) for approximate nearest neighbor search
- Base64 vector encoding optimization (added mid-2025)

**Storage architecture:**
- SQLite for metadata, documents, and system state
- HNSW index files for vector search
- Write-ahead log (WAL) for durability
- All persisted to a single directory

**Key limitation:** HNSW index grows but never shrinks — deleted documents still consume memory in the index. The only reclamation path is recreating the collection.

### Hybrid Search (RRF)

ChromaDB 1.x added built-in Reciprocal Rank Fusion:

```python
from chromadb.types import Rrf, Knn

hybrid_rank = Rrf(
    ranks=[
        Knn(query="text", return_rank=True),
        Knn(query="text", key="sparse_embedding", return_rank=True)
    ],
    weights=[0.7, 0.3],
    k=60
)
```

However, this appears to be part of the Cloud/search API and may not be available in the local open-source PersistentClient. Verification needed before relying on this for Picobot.

## Evaluation

**Strengths for Picobot:**
- Mature, stable API with `upsert` support
- Local-first with `PersistentClient` — no server process needed
- Default local embedding model works offline
- Metadata filtering aligns perfectly with Picobot's frontmatter (topic, tags)
- Apache 2.0 license
- Active development with weekly releases

**Concerns:**
- ~20 MB package adds to install size
- Sentence Transformers dependency pulls in PyTorch (~2 GB) unless using a lighter embedding function
- HNSW index memory never reclaimed on delete
- Need to verify hybrid search API availability in local mode

**Verdict**: ChromaDB is a viable, well-maintained choice. The API fits Picobot's use case well. The main concern is dependency weight (PyTorch via sentence-transformers).

## Sources

- https://pypi.org/project/chromadb/
- https://docs.trychroma.com/docs/run-chroma/persistent-client
- https://docs.trychroma.com/docs/embeddings/embedding-functions
- https://docs.trychroma.com/cloud/search-api/hybrid-search
- https://cookbook.chromadb.dev/core/resources/
- https://www.trychroma.com/project/1.0.0
- https://github.com/chroma-core/chroma/releases
