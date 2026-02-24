# Enquiry 4: Search Phase Integration Architecture

**Question**: How should semantic search integrate with existing search phases — as a third fallback, as a parallel path with result merging, or as the primary with keyword as fallback?

## Findings

### Current Picobot Search Architecture

```
search(query, topic?) -> results
  Phase 1: _search_frontmatter(query, topic)  # title + tags word overlap
    - if >= 3 results -> return
  Phase 2: _search_fulltext(query, topic)      # case-insensitive substring match
    - merge with Phase 1, deduplicate
    - return top 10
```

The current design is a **fallback chain** — Phase 2 only runs if Phase 1 returns fewer than 3 results. This is efficient: most queries on a well-tagged KB will be satisfied by frontmatter alone.

### Integration Options

#### Option A: Third Fallback Phase (Minimal Change)

```
search(query, topic?) -> results
  Phase 1: frontmatter tags/title matching
    - if >= 3 results -> return
  Phase 2: full-text substring search
    - merge with Phase 1, deduplicate
    - if >= 3 results -> return
  Phase 3: semantic/vector search (NEW)
    - merge with Phase 1+2, deduplicate
    - return top 10
```

**Pros**: Minimal code change. Preserves existing behavior exactly. Semantic search only runs when keyword methods fail. Most efficient — avoids embedding query for every search.

**Cons**: Semantic search never improves results when keyword search already found matches. Misses cases where semantic results would be *better* than keyword results (e.g., "how to configure the agent" wouldn't match a document titled "Setup and Configuration Guide" via substring).

**Best for**: Minimizing disruption. When the KB is well-tagged and keyword search works most of the time.

#### Option B: Parallel Execution with Result Merging (Hybrid Search)

```
search(query, topic?) -> results
  Run in parallel:
    - frontmatter_results = _search_frontmatter(query, topic)
    - fulltext_results = _search_fulltext(query, topic)
    - semantic_results = _search_semantic(query, topic)  (NEW)
  Merge using Reciprocal Rank Fusion (RRF):
    - combined = rrf_merge(frontmatter_results, fulltext_results, semantic_results)
    - return top 10
```

**Pros**: Best result quality — every search benefits from semantic understanding. Finds documents that keyword methods miss. Well-studied technique (RRF) for combining rankings.

**Cons**: Every search incurs embedding computation (~15-30ms). More complex code. Harder to debug ("why did this result rank higher?"). Requires all three phases to return ranked results with compatible scoring.

**Best for**: Maximum retrieval quality. When the KB has inconsistent tagging or when queries are conceptually distant from stored terminology.

#### Option C: Semantic Primary with Keyword Boost

```
search(query, topic?) -> results
  Phase 1: semantic/vector search (PRIMARY)
    - returns top 20 candidates with similarity scores
  Phase 2: boost scoring with keyword signals
    - frontmatter title/tag matches get score boost
    - full-text exact matches get score boost
    - re-rank based on combined score
    - return top 10
```

**Pros**: Semantic understanding drives discovery. Keyword matching acts as a precision signal.

**Cons**: Inverts the current architecture entirely. Every search requires embedding computation. Semantic search at this scale (100-1000 docs) may not outperform keyword search enough to justify being primary.

**Best for**: Large KBs (10K+ documents) where keyword search becomes unreliable.

### RRF Implementation for Option B

Reciprocal Rank Fusion is the standard technique for merging results from different search methods:

```python
def rrf_merge(
    *result_lists: list[dict],
    weights: list[float] | None = None,
    k: int = 60,
    limit: int = 10,
) -> list[dict]:
    """Merge ranked result lists using weighted Reciprocal Rank Fusion."""
    if weights is None:
        weights = [1.0] * len(result_lists)

    scores: dict[str, float] = {}
    docs: dict[str, dict] = {}

    for weight, results in zip(weights, result_lists):
        for rank, result in enumerate(results):
            path = result["path"]
            scores[path] = scores.get(path, 0) + weight / (k + rank + 1)
            if path not in docs:
                docs[path] = result

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [docs[path] for path, _ in ranked[:limit]]
```

Suggested weights for Picobot:
- Frontmatter: **1.0** (highest precision — tags and titles are curated)
- Full-text: **0.7** (good precision but noisy)
- Semantic: **0.8** (good recall, lower precision)

These weights give priority to structured metadata matches while still boosting results that have strong semantic relevance.

### Recommendation: Option A+ (Enhanced Fallback)

For Picobot, a modified fallback approach balances simplicity with quality:

```python
def search(self, query: str, topic: str | None = None) -> str:
    results = self._search_frontmatter(query, topic)

    if len(results) < 3:
        fulltext = self._search_fulltext(query, topic)
        seen = {r["path"] for r in results}
        for r in fulltext:
            if r["path"] not in seen:
                results.append(r)
                seen.add(r["path"])

    if len(results) < 3 and self._semantic_available():
        semantic = self._search_semantic(query, topic)
        seen = {r["path"] for r in results}
        for r in semantic:
            if r["path"] not in seen:
                results.append(r)
                seen.add(r["path"])

    results = results[:10]
    # ... format output
```

**Why this works for Picobot:**

1. **No latency penalty on common queries**: Most queries on a well-tagged KB are satisfied by Phase 1. No embedding computation needed.
2. **Semantic search catches what keywords miss**: When frontmatter and full-text both fail, semantic search can find conceptually related documents.
3. **Graceful degradation**: If ChromaDB/embeddings aren't installed, search works exactly as before. The `_semantic_available()` check handles this.
4. **Simple upgrade path**: Can evolve to full hybrid (Option B) later if needed, by changing the if-condition to always-run and adding RRF merging.

### Future Evolution Path

Start with Option A+ (fallback). Collect data on:
- How often Phase 3 is reached
- Quality of Phase 3 results vs Phases 1-2
- Search latency impact

If Phase 3 is reached frequently and provides good results, upgrade to Option B (full hybrid with RRF). The code changes are incremental.

## Evaluation

| Criterion | Option A (Fallback) | Option B (Hybrid RRF) | Option C (Semantic Primary) |
|-----------|--------------------|-----------------------|----------------------------|
| Code complexity | Low | Medium | High |
| Latency impact | None (most queries) | +15-30ms every query | +15-30ms every query |
| Result quality | Good (keyword-first) | Best (combined) | Good (semantic-first) |
| Graceful degradation | Easy | Medium | Hard |
| Picobot fit | Best initial | Best eventual | Poor (overkill) |

**Start with Option A+ (fallback). Plan for Option B (hybrid) as an upgrade.**

## Sources

- https://superlinked.com/vectorhub/articles/optimizing-rag-with-hybrid-search-reranking
- https://www.meilisearch.com/blog/hybrid-search-rag
- https://www.assembled.com/blog/better-rag-results-with-reciprocal-rank-fusion-and-hybrid-search
- https://safjan.com/implementing-rank-fusion-in-python/
- https://www.elastic.co/what-is/hybrid-search
- https://www.elastic.co/search-labs/blog/weighted-reciprocal-rank-fusion-rrf
- https://docs.trychroma.com/cloud/search-api/hybrid-search
- https://machinelearningplus.com/gen-ai/hybrid-search-vector-keyword-techniques-for-better-rag/
