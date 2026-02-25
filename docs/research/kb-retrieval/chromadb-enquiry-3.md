# Enquiry 3: Embedding Implementation Strategy

**Question**: How should embedding be implemented — which models (OpenAI ada-002, local models like all-MiniLM, Cohere), when to embed (on store vs batch), incremental re-embedding strategies?

## Findings

### Embedding Model Options

#### Tier 1: Local/Offline Models (No API key)

| Model | Dimensions | MTEB Score | Speed (ms/1K tokens) | Size | Notes |
|-------|-----------|------------|---------------------|------|-------|
| all-MiniLM-L6-v2 | 384 | ~56% top-5 | 14.7 | ~80 MB | ChromaDB default. Fast but dated (2019 architecture) |
| BGE-small-en-v1.5 | 384 | ~62% | ~25 | ~130 MB | Good balance for English-only |
| BGE-M3 | 1024 | 63.0 | ~50 | ~2 GB | Best open-source, 100+ languages. Heavy. |
| nomic-embed-text-v1 | 768 | 86.2% top-5 | ~30 | ~550 MB | Best open-source for English. Long context (8192 tokens) |
| all-MiniLM-L12-v2 | 384 | ~58% | ~25 | ~130 MB | Slightly better than L6, same speed class |

#### Tier 2: API-Based Models (Requires API key + network)

| Model | Dimensions | MTEB Score | Cost per 1M tokens | Notes |
|-------|-----------|------------|-------------------|-------|
| text-embedding-3-small | 1536 | ~62% | $0.02 | Good quality/cost ratio |
| text-embedding-3-large | 3072 | 64.6 | $0.13 | Best OpenAI option |
| Cohere embed-v4 | variable | 65.2 | $0.10 | Top MTEB score. Multilingual. |

#### Recommendation for Picobot

**Primary**: `all-MiniLM-L6-v2` (ChromaDB default)
- Runs locally, no API key needed
- 14.7 ms per 1K tokens — fast enough to embed on every store operation
- 384 dimensions keeps index small (~1.5 KB per document)
- Adequate quality for a 100-1000 document KB where the search is a *third* phase fallback

**Upgrade path**: Make the embedding function configurable. Users with OpenAI keys can switch to `text-embedding-3-small` for better quality. The config schema would look like:

```json
{
  "knowledge": {
    "semantic_search": {
      "enabled": true,
      "embedding_model": "all-MiniLM-L6-v2",
      "embedding_provider": "sentence-transformers"
    }
  }
}
```

**Dependency concern**: The default `all-MiniLM-L6-v2` via sentence-transformers pulls in PyTorch (~2 GB). Mitigation options:
1. Make semantic search an optional dependency: `pip install picobot[semantic]`
2. Use the `onnxruntime` backend for sentence-transformers (much lighter, ~100 MB)
3. Use OpenAI embeddings (tiny dependency, but requires API key and network)

### When to Embed

#### Option A: Embed on Store (Synchronous)

```
store() -> write markdown -> compute embedding -> upsert to vector DB
```

**Pros**: Index always in sync. Simple mental model. No background processes.
**Cons**: Adds latency to store operations. First store triggers model download (~80 MB).
**Latency impact**: ~15-30ms per document with MiniLM. Negligible for single-document stores.

#### Option B: Batch Embed (Deferred)

```
store() -> write markdown -> mark as "needs embedding"
embed_all() -> scan for unembedded files -> batch process
```

**Pros**: Store operations remain fast. Can batch-embed efficiently.
**Cons**: Search misses recently stored but unembedded documents. Requires tracking embed state.

#### Option C: Hybrid (Recommended)

```
store() -> write markdown -> compute embedding -> upsert to vector DB  (sync)
sync()  -> scan all files -> re-embed any with changed content          (batch)
init()  -> if vector DB empty, batch embed all existing files           (batch)
```

This is the best fit for Picobot:
- Store is synchronous — new entries are immediately searchable
- `picobot init` or first search triggers a full embed if the vector DB is empty
- `picobot kb sync` includes a re-embedding pass after pulling remote changes

### Incremental Re-Embedding Strategy

The key challenge: when markdown files change (edited manually, pulled from remote, or modified by the agent), the embeddings become stale.

#### Content Hash Approach (Recommended)

Store a hash of the document content alongside the embedding. On search or sync, compare hashes:

```python
import hashlib

def content_hash(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()

# On store/upsert:
doc_hash = content_hash(markdown_content)
collection.upsert(
    documents=[markdown_content],
    metadatas=[{"content_hash": doc_hash, "topic": topic, ...}],
    ids=[rel_path]
)

# On sync/re-embed:
for entry_path in all_entries:
    content = entry_path.read_text()
    new_hash = content_hash(content)
    existing = collection.get(ids=[rel_path])
    if not existing or existing["metadatas"][0].get("content_hash") != new_hash:
        collection.upsert(documents=[content], metadatas=[...], ids=[rel_path])
```

#### What to Embed

Options for what text to feed the embedding model:

1. **Full document** (frontmatter + body): Most context, but frontmatter YAML is noise
2. **Body only** (strip frontmatter): Cleaner signal, but loses title/tags context
3. **Title + tags + body** (concatenated as natural text): Best of both worlds

**Recommended**: Option 3 — construct an embedding input that combines structured metadata with content:

```python
def embedding_text(frontmatter: dict, body: str) -> str:
    title = frontmatter.get("title", "")
    tags = ", ".join(frontmatter.get("tags", []))
    topic = frontmatter.get("topic", "")
    return f"{title}. Topic: {topic}. Tags: {tags}. {body}"
```

This gives the embedding model the full semantic context while keeping the text natural.

### Handling Deleted Files

When a markdown file is deleted, the corresponding embedding must be removed from the vector DB. Options:

1. **On delete**: Remove from collection immediately (if Picobot has a delete operation)
2. **On sync**: Scan vector DB IDs, compare against filesystem, remove orphans
3. **Lazy**: Orphaned embeddings are harmless — they return in search but the file read fails, so the agent can ignore them

For Picobot, option 2 (sync-time cleanup) is simplest and aligns with the existing sync workflow.

## Evaluation

**Recommended approach for Picobot:**

1. Default to `all-MiniLM-L6-v2` (ChromaDB default), configurable via config
2. Embed synchronously on `store()` — latency is negligible at this scale
3. Use content hashing for incremental re-embedding
4. Embed `title + tags + topic + body` as the input text
5. Full re-embed on `init` if vector DB is empty
6. Incremental re-embed on `sync` after pulling remote changes
7. Orphan cleanup on `sync`
8. Make semantic search an optional dependency (`picobot[semantic]`)

## Sources

- https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
- https://supermemory.ai/blog/best-open-source-embedding-models-benchmarked-and-ranked/
- https://app.ailog.fr/en/blog/guides/choosing-embedding-models
- https://www.bentoml.com/blog/a-guide-to-open-source-embedding-models
- https://www.nomic.ai/news/nomic-embed-text-v1
- https://news.ycombinator.com/item?id=46081800
- https://airbyte.com/data-engineering-resources/chroma-db-vector-embeddings
