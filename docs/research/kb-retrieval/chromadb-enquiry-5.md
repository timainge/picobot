# Enquiry 5: Storage and Performance Implications

**Question**: What are the storage and performance implications — index size for typical KB (100-1000 markdown files), query latency, memory usage, startup time?

## Findings

### Storage Size Estimates

#### Vector Index (HNSW)

ChromaDB uses HNSW (Hierarchical Navigable Small World) graphs for approximate nearest neighbor search. The formula for raw vector storage:

```
payload_bytes = num_vectors * dimensions * 4 bytes (float32)
```

For Picobot's scale with `all-MiniLM-L6-v2` (384 dimensions):

| KB Size | Raw Vector Payload | HNSW Overhead (~2x) | Total Index RAM | Total Disk (2-4x RAM) |
|---------|-------------------|---------------------|-----------------|----------------------|
| 100 docs | 150 KB | 300 KB | ~0.5 MB | ~1-2 MB |
| 500 docs | 750 KB | 1.5 MB | ~2.3 MB | ~5-9 MB |
| 1,000 docs | 1.5 MB | 3 MB | ~4.5 MB | ~9-18 MB |
| 5,000 docs | 7.5 MB | 15 MB | ~22.5 MB | ~45-90 MB |

With `text-embedding-3-small` (1536 dimensions):

| KB Size | Raw Vector Payload | HNSW Overhead | Total Index RAM | Total Disk |
|---------|-------------------|---------------|-----------------|------------|
| 100 docs | 600 KB | 1.2 MB | ~1.8 MB | ~4-7 MB |
| 1,000 docs | 6 MB | 12 MB | ~18 MB | ~36-72 MB |

**Conclusion**: At Picobot's scale (100-1000 docs, 384d), the vector index adds approximately 1-18 MB to disk and 0.5-4.5 MB to RAM. This is negligible.

#### Metadata and Document Storage (SQLite)

ChromaDB stores documents and metadata in SQLite. For markdown files:

- Average markdown KB entry: ~500-2000 bytes of content
- Average metadata (topic, title, tags, hash): ~200 bytes
- 1,000 documents: ~2 MB of SQLite storage

#### Total Storage Footprint

For a 1,000-document KB with MiniLM embeddings:

| Component | Disk | RAM |
|-----------|------|-----|
| HNSW index | ~9-18 MB | ~4.5 MB |
| SQLite (docs + metadata) | ~2-5 MB | ~1 MB |
| ChromaDB system files (WAL, etc.) | ~1-2 MB | ~1 MB |
| **Total** | **~12-25 MB** | **~6.5 MB** |

For comparison: the `all-MiniLM-L6-v2` model itself is ~80 MB on disk and ~160 MB in RAM when loaded. The model dominates the resource budget, not the index.

### Query Latency

#### Embedding Computation

The query text must be embedded before searching. Latency by model:

| Model | Embed Latency (single query) | Hardware |
|-------|------------------------------|----------|
| all-MiniLM-L6-v2 | 10-30 ms | CPU (M1/M2 Mac) |
| all-MiniLM-L6-v2 | 5-15 ms | CPU (modern x86) |
| text-embedding-3-small (API) | 50-200 ms | Network dependent |
| nomic-embed-text-v1 | 20-50 ms | CPU |

#### HNSW Search

HNSW search latency for small collections:

| Collection Size | Search Latency (top-10) | Notes |
|----------------|-------------------------|-------|
| 100 docs | < 1 ms | Essentially instant |
| 1,000 docs | 1-3 ms | Still negligible |
| 10,000 docs | 3-10 ms | Still fast |
| 100,000 docs | 10-50 ms | Measurable but acceptable |

#### Total Query Latency (Embed + Search)

| Configuration | Total Latency | Notes |
|---------------|---------------|-------|
| MiniLM + 1K docs | 15-35 ms | Acceptable for interactive use |
| MiniLM + 100 docs | 12-32 ms | Barely noticeable |
| OpenAI API + 1K docs | 55-210 ms | Network-bound |

**For context**: Picobot's existing full-text search reads all markdown files from disk on every query. For 1,000 files, that I/O alone is ~50-200 ms. Semantic search with MiniLM would actually be *faster* than the current full-text fallback for larger KBs.

### Startup Time

ChromaDB startup involves:

1. **SQLite connection**: < 10 ms
2. **HNSW index load** (memory-map from disk): Proportional to index size
   - 100 docs: < 50 ms
   - 1,000 docs: 50-200 ms
   - 10,000 docs: 200-500 ms
3. **Embedding model load** (first query only): 2-5 seconds for MiniLM

The embedding model load is the dominant cost. Mitigation:
- **Lazy loading**: Don't load the model until the first semantic search query
- **Model caching**: sentence-transformers caches the model after first load
- **ONNX runtime**: Faster model loading (~1-2 seconds vs 2-5 for PyTorch)

For Picobot, lazy loading is essential. The agent shouldn't pay a 2-5 second startup penalty for a feature that may not be used in every session.

### Memory Usage

#### Steady-State Memory

| Component | RAM Usage | Notes |
|-----------|-----------|-------|
| ChromaDB client + SQLite | ~5-10 MB | Base overhead |
| HNSW index (1K docs, 384d) | ~4.5 MB | Proportional to collection |
| Embedding model (MiniLM) | ~160 MB | Only when loaded |
| **Total (model loaded)** | **~170-175 MB** | Dominated by model |
| **Total (model not loaded)** | **~10-15 MB** | Negligible |

The embedding model is the elephant in the room. 160 MB of RAM for a feature that may be used infrequently is significant for a CLI tool. Mitigation:

1. **Lazy load + unload**: Load model on first query, unload after search completes
2. **API embeddings**: Use OpenAI API to avoid loading any model locally (but requires network)
3. **ONNX**: ~80 MB vs ~160 MB for PyTorch backend
4. **Accept it**: 160 MB is reasonable for a tool that's typically the only thing running interactively

### Comparison: sqlite-vec at Same Scale

For perspective, sqlite-vec at 1,000 documents:

| Metric | ChromaDB | sqlite-vec |
|--------|----------|------------|
| Disk (index) | 12-25 MB | 1-3 MB (no HNSW overhead) |
| RAM (index) | 4.5 MB | < 1 MB (brute-force, disk-based) |
| Query (search only) | 1-3 ms (HNSW) | 5-15 ms (brute-force) |
| Startup | 50-200 ms | < 10 ms |
| Embedding model | Same | Same |

sqlite-vec uses less storage and memory but has slightly slower brute-force search. At 1,000 documents, the difference is imperceptible. sqlite-vec becomes slower at 10K+ documents where HNSW's O(log n) advantage kicks in.

## Evaluation

### Key Takeaways for Picobot

1. **Storage is not a concern**: 12-25 MB for 1,000 documents is negligible. The KB markdown files themselves are likely larger.

2. **Query latency is acceptable**: 15-35 ms total (embed + search) with MiniLM. Faster than current full-text fallback at scale.

3. **Startup is manageable**: Lazy-load the embedding model. ChromaDB client startup is fast (< 200 ms for 1K docs).

4. **Memory is the main cost**: 160 MB for the MiniLM model when loaded. Make this opt-in and lazy-loaded.

5. **Dependency size is the real concern**: PyTorch (~2 GB download) dwarfs all runtime costs. Use ONNX backend or API embeddings to mitigate.

6. **At Picobot's scale, sqlite-vec is equally viable**: The performance differences between ChromaDB and sqlite-vec are negligible under 1,000 documents. The choice should be driven by API quality and dependency preferences, not performance.

## Sources

- https://cookbook.chromadb.dev/core/resources/
- https://docs.trychroma.com/guides/deploy/performance
- https://docs.trychroma.com/deployment/performance
- https://cookbook.chromadb.dev/strategies/memory-management/
- https://github.com/chroma-core/chroma/issues/1323
- https://github.com/chroma-core/chroma/issues/1411
