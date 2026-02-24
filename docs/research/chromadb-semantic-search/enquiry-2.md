# Enquiry 2: Alternatives to ChromaDB for Local/Embedded Vector Search

**Question**: What alternatives to ChromaDB exist for local/embedded vector search (Qdrant, LanceDB, SQLite-vec, Faiss, Milvus Lite, DuckDB vss) and how do they compare?

## Findings

### Comparison Matrix

| Feature | ChromaDB | LanceDB | sqlite-vec | FAISS | Qdrant | Milvus Lite |
|---------|----------|---------|------------|-------|--------|-------------|
| **Embedded mode** | Yes (PersistentClient) | Yes (native) | Yes (SQLite ext) | Yes (library) | No (server) | Yes (lite mode) |
| **Language** | Rust core + Python | Rust core + Python | Pure C | C++ + Python | Rust | C++/Go + Python |
| **Dependencies** | Heavy (PyTorch if default embeddings) | Light | Minimal (C ext) | Medium (numpy) | Heavy (server) | Heavy |
| **Storage format** | SQLite + HNSW files | Lance (Arrow-based) | SQLite tables | Custom index files | Custom (RocksDB) | Custom |
| **Index type** | HNSW (approximate) | IVF-PQ, HNSW | Brute-force | HNSW, IVF, PQ, etc. | HNSW | HNSW, IVF |
| **Metadata filtering** | Yes (where clause) | Yes (SQL-like) | Via SQL | No (manual) | Yes (payload filters) | Yes |
| **CRUD support** | Full (add/upsert/update/delete) | Full | Full (SQL) | No (add-only, rebuild) | Full | Full |
| **Embedding built-in** | Yes (11+ providers) | No (bring your own) | No | No | No | No |
| **Disk-based query** | No (HNSW in RAM) | Yes (memory-mapped) | Yes (SQLite) | No (in RAM) | No (in RAM) | No |
| **Package size** | ~20 MB + embeddings | ~15 MB | < 1 MB | ~15 MB | N/A (server) | ~50 MB |

### Detailed Analysis

#### LanceDB

**Architecture**: Truly embedded, serverless — similar to SQLite but for vectors. No separate server process. Uses the Lance columnar format (evolution of Apache Arrow/Parquet) with memory-mapped file access.

**Performance advantage**: Can query vectors directly from disk at near-in-memory speeds via SIMD optimizations and memory-mapped I/O. This means it does not require the entire index to fit in RAM, unlike ChromaDB's HNSW.

**Storage**: Zero-copy versioning — new versions of datasets are created without duplicating unchanged data. This aligns well with git-tracked knowledge bases.

**Weaknesses**: No built-in embedding functions (must bring your own). Less mature ecosystem than ChromaDB. API is less polished for simple use cases.

**Relevance to Picobot**: Strong candidate. Disk-based queries keep memory low. Versioning aligns with git workflow. But requires more integration work since no built-in embeddings.

#### sqlite-vec

**Architecture**: Pure C SQLite extension, no dependencies. Runs anywhere SQLite runs (including WASM, Raspberry Pi). Adds virtual tables for vector storage and KNN queries.

**Search approach**: Brute-force (exact) KNN search, not approximate. Extremely fast for small datasets (under ~50K vectors) but scales linearly.

**API**: Standard SQL interface — `SELECT * FROM vec_items WHERE embedding MATCH ? ORDER BY distance LIMIT 10`. Integrates naturally with existing SQLite workflows.

**Strengths**: Minimal dependency footprint. Picobot already uses file-based storage; adding a single SQLite database is architecturally simple. Pure C means no Python dependency chain issues. MIT/Apache-2.0 dual license.

**Weaknesses**: Brute-force only — no approximate index. No built-in embeddings. Less feature-rich than ChromaDB.

**Relevance to Picobot**: Very strong candidate for the 100-1000 document scale. Brute-force is actually *faster* than HNSW for small collections (no index overhead). Minimal dependencies align with Picobot's design philosophy.

#### FAISS (Facebook AI Similarity Search)

**Architecture**: C++ library with Python bindings. Pure computation library — no CRUD, no metadata, no persistence management. You manage the index lifecycle yourself.

**Performance**: Unmatched algorithm flexibility and raw speed, especially with GPU acceleration. Supports HNSW, IVF, PQ, and combinations.

**Weaknesses**: Not a database — no metadata filtering, no upsert, no persistence. You must build all of that yourself. Essentially requires writing a custom vector database wrapper.

**Relevance to Picobot**: Poor fit. Too low-level. The overhead of building CRUD, metadata filtering, and persistence management negates any performance benefits at Picobot's scale.

#### Qdrant

**Architecture**: Rust-based vector database, designed as a server (client-server model). Excellent for production deployments with filtering, geospatial search, and payload management.

**Strengths**: Best-in-class filtering. Supports hybrid search natively. Excellent developer ergonomics.

**Weaknesses**: Requires running a server process. Not truly embedded. Adds operational complexity inappropriate for a local agent tool.

**Relevance to Picobot**: Poor fit for embedded use case. Picobot needs zero-ops, process-embedded vector search.

#### Milvus Lite

**Architecture**: Lightweight version of Milvus that can run embedded in Python. Designed for small-scale prototyping.

**Weaknesses**: Heavy dependencies. Lite mode is a subset of full Milvus — unclear long-term stability. Community focus is on the full distributed version.

**Relevance to Picobot**: Marginal. Milvus Lite exists but is not the project's focus. ChromaDB or LanceDB are better-supported for embedded use.

#### DuckDB vss

**Architecture**: Vector similarity search extension for DuckDB. Leverages DuckDB's analytical query engine.

**Strengths**: If you already use DuckDB, adding vector search is natural. SQL interface.

**Weaknesses**: DuckDB is a ~50 MB dependency. The vss extension is experimental. Not designed primarily for vector search.

**Relevance to Picobot**: Marginal. DuckDB is overkill for Picobot's simple storage needs.

## Evaluation

### Top 3 Candidates for Picobot (ranked)

**1. ChromaDB** — Best overall developer experience. Built-in embeddings mean less integration work. PersistentClient is truly embedded. Main cost is dependency weight (PyTorch if using default embeddings, though OpenAI embedding function avoids this).

**2. sqlite-vec** — Lightest weight option. Perfect for Picobot's 100-1000 document scale where brute-force outperforms approximate search anyway. Minimal dependencies. But requires bringing your own embedding model and more integration code.

**3. LanceDB** — Best storage architecture (disk-based, versioned). But requires more integration work and the ecosystem is less mature.

### Recommendation

For Picobot's scale (100-1000 markdown files), the choice is primarily between ChromaDB (ease of integration, built-in embeddings) and sqlite-vec (minimal dependencies, brute-force is fine at this scale). Both are valid. ChromaDB wins on developer experience; sqlite-vec wins on simplicity and dependency footprint.

## Sources

- https://github.com/asg017/sqlite-vec
- https://alexgarcia.xyz/sqlite-vec/
- https://lancedb.com/
- https://github.com/lancedb/lancedb
- https://qdrant.tech/benchmarks/
- https://zilliz.com/comparison/chroma-vs-lancedb
- https://medium.com/@patricklenert/vector-databases-lance-vs-chroma-cc8d124372e9
- https://www.firecrawl.dev/blog/best-vector-databases
- https://lakefs.io/blog/best-vector-databases/
- https://research.aimultiple.com/open-source-vector-databases/
