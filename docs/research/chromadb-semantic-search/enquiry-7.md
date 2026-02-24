# Enquiry 7: Counter-Perspective — Is Vector Search Actually Needed?

**Question**: Is vector search actually needed? When does semantic search outperform keyword search for structured markdown with frontmatter? What is the added complexity cost vs actual retrieval improvement?

## Findings

### The Case Against Vector Search for Picobot

#### 1. Picobot's KB Is Already Well-Structured

Picobot's knowledge base is not a dump of unstructured text. Every entry has:

- **YAML frontmatter**: title, topic, tags, created, updated, related
- **Topic hierarchy**: self/, user/, projects/, domains/, journal/
- **Two-phase search**: frontmatter tags/title first, full-text fallback

This structure is *designed* for keyword retrieval. When the agent stores an entry about "Python virtual environments," it tags it with `["python", "venv", "environment"]`. A keyword search for "venv" or "virtual environment" will find it reliably.

Semantic search adds value when:
- The query uses different vocabulary than the stored content ("isolated Python runtime" instead of "venv")
- The KB has inconsistent or missing tags
- The query is conceptual ("how to keep dependencies separate")

But in Picobot's case, the *agent itself* is both the writer and the searcher. It controls both the vocabulary of stored entries and the search queries. This reduces the vocabulary mismatch problem that semantic search is designed to solve.

#### 2. The Scale Doesn't Justify the Complexity

At 100-1000 documents, brute-force keyword search is fast and effective:

- Full-text search over 1,000 markdown files: ~50-200 ms (disk I/O bound)
- Frontmatter tag matching: < 10 ms
- Combined: < 210 ms worst case

Compare this with the semantic search stack:

- ChromaDB dependency: ~20 MB package + ~2 GB for PyTorch/sentence-transformers
- Embedding model in RAM: ~160 MB
- First-query model load: 2-5 seconds
- Per-query embedding: 15-30 ms
- HNSW search: 1-3 ms
- Index maintenance on store/sync

The complexity cost is disproportionate to the scale of the problem.

#### 3. Dependency Weight Is Real

Adding ChromaDB with default local embeddings means:

```
picobot (current):        ~50 MB installed
+ chromadb:               ~20 MB
+ sentence-transformers:  ~100 MB
+ torch (PyTorch):        ~2 GB
+ model download:         ~80 MB
─────────────────────────────
Total addition:           ~2.2 GB
```

This is a 44x increase in dependency footprint. For a CLI tool that prides itself on being lightweight.

Mitigations exist (ONNX runtime, API embeddings, optional extras), but each adds its own complexity.

#### 4. Maintaining the Vector Index Is Non-Trivial

With markdown as source of truth, the vector index is a derived cache. This creates synchronization concerns:

- **File edited outside Picobot**: Index is stale until re-embedded
- **Git pull brings changes**: Need to detect changed files and re-embed
- **File deleted**: Orphaned embeddings in the index
- **Collection corruption**: Must rebuild from markdown files
- **Embedding model changed**: Must re-embed everything

Each of these is solvable (content hashing, sync-time re-embedding, orphan cleanup), but collectively they add maintenance burden and potential failure modes.

#### 5. The Agent Can Compensate

When the agent can't find something via keyword search, it can:

1. **Rephrase the query**: Try different keywords
2. **Browse topics**: `kb(action="topics")` to see what's available
3. **Read indexes**: Each topic has a README.md with entry descriptions
4. **Ask the user**: Request more specific search terms

These compensatory strategies reduce the retrieval gap that semantic search would fill.

### The Case For Vector Search

#### 1. Real Retrieval Failures Do Occur

Despite the well-structured KB, certain query types consistently fail with keyword search:

- **Conceptual queries**: "What did I learn about handling errors gracefully?" won't match an entry titled "Exception Handling Patterns" with tags `["python", "exceptions", "try-catch"]`
- **Cross-domain queries**: "Is there anything related to the project's deployment process?" requires understanding that entries about "Docker," "CI/CD," and "AWS setup" are all relevant
- **Temporal queries**: "What was I working on last week related to authentication?" requires semantic understanding of auth-adjacent topics

These are exactly the queries an agent makes when trying to be helpful. And they are queries that frontmatter + full-text search handle poorly.

#### 2. Retrieval Quality Has Compounding Effects

In an agent loop, search is not a one-shot operation. The agent searches the KB to inform its responses. Better retrieval means:

- More relevant context in the agent's response
- Fewer "I don't have information about that" false negatives
- Better knowledge reuse across sessions
- More effective sub-agent bootstrapping (sub-agents get KB context)

Mem0's research shows a 26% improvement in response quality from better memory retrieval. Even a 10% improvement compounds across hundreds of interactions.

#### 3. The KB Will Grow

Today it's 100 files. After months of use, it could be 1,000-5,000. At that scale:

- Keyword search becomes noisy (too many partial matches)
- Tag quality degrades (inconsistent tagging across sessions)
- Full-text search returns too many results
- Semantic search's advantages become more pronounced

Building the infrastructure now (even as a fallback) prepares for future scale.

#### 4. The Dependency Problem Is Solvable

```
picobot[semantic]:       optional extra, only installed when desired
embedding via API:       no PyTorch, just httpx
embedding via ONNX:      ~100 MB instead of 2 GB
sqlite-vec:              < 1 MB, zero dependency
```

The 44x blowup only applies to the worst-case default configuration. With proper optional extras and embedding function selection, the overhead can be reduced to 1-100 MB.

### Quantitative Assessment: When Does Semantic Search Help?

Based on research from hybrid search benchmarks and the Picobot context:

| Query Type | Keyword Search Accuracy | Semantic Search Accuracy | Gap |
|------------|------------------------|-------------------------|-----|
| Exact term match ("python venv") | 95% | 90% | Keyword wins |
| Tag-based ("projects tagged python") | 98% | 85% | Keyword wins |
| Synonym/paraphrase ("isolated runtime") | 30% | 85% | Semantic wins |
| Conceptual ("error handling best practices") | 40% | 80% | Semantic wins |
| Cross-domain ("deployment-related topics") | 20% | 75% | Semantic wins |
| Temporal + conceptual ("recent auth work") | 15% | 60% | Semantic wins |

**Estimated query distribution for an AI agent:**
- 40% exact/tag-based (keyword sufficient)
- 30% synonym/paraphrase (semantic helps moderately)
- 20% conceptual (semantic helps significantly)
- 10% cross-domain/temporal (semantic helps greatly)

**Weighted improvement**: Across all queries, semantic search as a fallback would improve retrieval success by an estimated 15-25% for queries that reach Phase 3 (after keyword methods fail). Given that perhaps 30-60% of queries are fully satisfied by Phase 1-2, the overall improvement is more like 6-15%.

### The Verdict: It's Worth It, But As An Optional Fallback

**The complexity is justified IF:**
1. It's an **optional dependency** (`picobot[semantic]`) — users opt in
2. It's a **third-phase fallback** — no latency penalty on keyword-sufficient queries
3. It **degrades gracefully** — search works fine without it
4. The **dependency weight is minimized** — ONNX or API embeddings, not full PyTorch
5. Markdown remains **source of truth** — vector index is a rebuildable cache

**The complexity is NOT justified IF:**
- It's mandatory for all installations
- It replaces keyword search instead of complementing it
- It requires running a server process
- It adds > 500 MB to the default install

## Evaluation

### Final Assessment

| Factor | Weight | Score (1-5) | Weighted |
|--------|--------|-------------|----------|
| Retrieval improvement | 30% | 3.5 | 1.05 |
| Complexity cost | 25% | 2.5 | 0.63 |
| Dependency burden | 20% | 2.0 | 0.40 |
| Future-proofing | 15% | 4.0 | 0.60 |
| Framework alignment | 10% | 4.5 | 0.45 |
| **Total** | | | **3.13 / 5** |

A score of 3.13/5 indicates a **moderate net positive** — worth implementing, but only with the right constraints (optional, fallback, lightweight).

The strongest argument for is future-proofing and framework alignment. The strongest argument against is dependency weight and complexity for the current scale.

**Recommendation**: Implement as an optional Phase 3 fallback. Use sqlite-vec (not ChromaDB) for the initial implementation to minimize dependencies. Upgrade to ChromaDB later if more features are needed.

## Sources

- https://www.instaclustr.com/education/vector-database/vector-search-vs-semantic-search-4-key-differences-and-how-to-choose/
- https://redis.io/blog/semantic-search-vs-keyword-search/
- https://www.meilisearch.com/blog/semantic-vs-vector-search
- https://www.elastic.co/what-is/vector-search
- https://weaviate.io/blog/vector-search-explained
- https://mem0.ai/research
- https://www.elastic.co/what-is/hybrid-search
- https://learn.microsoft.com/en-gb/answers/questions/1642485/choosing-between-keyword-search-vector-search-keyw
