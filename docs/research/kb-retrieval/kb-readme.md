# KB Retrieval Pipeline

Three-retriever hybrid search for the picobot knowledge base. Replaces the original keyword-only scan with ranked, fused results from frontmatter matching, full-text search, and semantic embeddings.

## Architecture

```
                    search(query)
                         │
            ┌────────────┼────────────┐
            ▼            ▼            ▼
     Frontmatter      FTS5        Embedding
     tags/title      BM25         cosine sim
            │            │            │
            └────────────┼────────────┘
                         ▼
                  RRF Fusion (k=60)
                  + type boosts
                  + recency decay
                         │
                         ▼
                   top 10 results
```

### Retrievers

| Retriever | What it matches | Strength |
|-----------|----------------|----------|
| **Frontmatter** | YAML title + tags word overlap | Exact metadata matches |
| **FTS5** | SQLite full-text with Porter stemming, BM25 ranking | Keyword/term queries, handles inflections |
| **Embedding** | Nomic `nomic-embed-text-v1.5` cosine similarity (768d) | Semantic similarity, intent matching |

### Fusion

Reciprocal Rank Fusion combines all three ranked lists without needing score normalization:

```
score(doc) = sum( 1 / (k + rank + 1) ) for each retriever
```

After fusion, two adjustments are applied:
- **Type boosts**: `SKILL.md` entries get 1.2x, `journal/` entries get 0.8x
- **Recency decay**: Journal entries decay with a 30-day half-life exponential

### HyPE (Hypothetical Question Embedding)

At index time, an LLM generates 5-10 hypothetical questions each document could answer. These questions are embedded alongside the document vector. At search time, the query is compared against both document and question vectors — the max score per doc wins.

This bridges the gap between agent intent queries ("how do I handle errors?") and document content. Research shows up to +42pp improvement in context precision.

HyPE question generation uses `litellm.completion()` (sync) with whatever model is configured in `config.json`.

## Files

| File | Purpose |
|------|---------|
| `picobot/agent/knowledge.py` | `KnowledgeBase` — orchestrates search, store, reindex, sync |
| `picobot/agent/knowledge_embeddings.py` | `EmbeddingIndex` — vector index, HyPE generation, .npz cache |
| `picobot/config/schema.py` | `EmbeddingsConfig` — inference_mode, hype flag |
| `picobot/cli/commands.py` | `picobot kb reindex` and `picobot kb sync` CLI commands |
| `tests/test_knowledge.py` | 37 tests — KB core, FTS5, RRF fusion, hybrid search |
| `tests/test_knowledge_embeddings.py` | 28 tests — embedding index, HyPE, cache, reindex |
| `tests/conftest.py` | Autouse `mock_nomic_embed` fixture (word-hash sparse vectors) |

## Configuration

In `~/.picobot/config.json`:

```json
{
  "knowledge": {
    "remote": null,
    "embeddings": {
      "inference_mode": "local",
      "hype": true
    }
  }
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `inference_mode` | `"local"` | `"local"` for offline GGUF inference, `"remote"` for Nomic API (faster batch, needs `NOMIC_API_KEY`) |
| `hype` | `true` | Generate HyPE questions on store/reindex. Set `false` to skip LLM calls (e.g. in CI) |

The HyPE model defaults to `config.agents.defaults.model`. Any model above ~3B parameters works.

## CLI

```bash
# Rebuild all indexes from scratch
picobot kb reindex

# Force full rebuild — clears embedding cache, regenerates all HyPE questions
picobot kb reindex --force

# Sync KB with git remote (also invalidates indexes)
picobot kb sync
```

## How search works at runtime

1. On first search, `_ensure_indexes()` lazily builds:
   - In-memory SQLite FTS5 index (all entries, Porter stemming)
   - Embedding index — loads from `~/.picobot/data/embeddings.npz` cache, or builds from scratch if missing
2. All three retrievers run in parallel on every query
3. Embedding results are filtered with a 0.1 cosine threshold (removes noise)
4. Results are fused with RRF, boosted, and the top 10 are returned
5. On `store()`, the FTS index is invalidated (rebuilt lazily) and the embedding index is updated incrementally

## How HyPE works at store/reindex time

1. `generate_hype_questions(title, body)` sends a prompt to the LLM asking for 5-10 hypothetical questions
2. Questions are embedded as separate vectors, each mapping back to the source `doc_id`
3. At search time, the query vector is scored against both doc vectors and HyPE question vectors
4. For each doc, the max score across all its vectors (1 doc + N questions) is used
5. HyPE questions and content hashes are cached in the `.npz` file — only regenerated when content changes
6. If HyPE generation fails for an individual doc (LLM error), it's logged and skipped — other docs proceed normally

## Testing

```bash
# All KB-related tests (65 tests)
pytest tests/test_knowledge.py tests/test_knowledge_embeddings.py -v

# Just embedding + HyPE tests (28 tests)
pytest tests/test_knowledge_embeddings.py -v

# Just FTS5 tests
pytest tests/test_knowledge.py -k fts -v

# Just RRF/hybrid search tests
pytest tests/test_knowledge.py -k "rrf or hybrid" -v

# Full suite (606 tests)
pytest tests/ -q
```

### Test mocking strategy

**Nomic embeddings** are mocked at two levels:
- `tests/conftest.py` has an autouse `mock_nomic_embed` fixture that patches `nomic.embed.text` with word-hash sparse vectors. Texts sharing words have high cosine similarity; unrelated texts have ~0. This makes KB integration tests work without the real model.
- `tests/test_knowledge_embeddings.py` has a `mock_nomic` fixture that patches `knowledge_embeddings.nomic_embed` directly with deterministic random vectors per text hash. Used for unit-level embedding index tests.

**litellm** is mocked with `patch("litellm.completion")` returning canned question lists. No real LLM calls in tests.

### Key test cases

| Test | What it verifies |
|------|-----------------|
| `test_fts_stemming` | Porter stemmer: "run" matches "running", "jump" matches "jumped" |
| `test_fts_bm25_ordering` | Doc with more "python" mentions ranks higher |
| `test_search_hybrid` | All three retrievers contribute to fused results |
| `test_generate_hype_questions` | LLM returns parseable question list |
| `test_build_with_hype` | HyPE vectors created alongside doc vectors |
| `test_hype_disabled_no_llm_calls` | `hype_enabled=False` means zero LLM calls |
| `test_hype_vectors_in_search` | Search finds docs via question vector matches |
| `test_hype_cache_persistence` | HyPE data survives save/load .npz roundtrip |
| `test_hype_generation_failure_skips` | One LLM failure doesn't break the whole build |
| `test_kb_reindex` | Rebuilds FTS + embeddings from scratch |
| `test_kb_reindex_force` | Force mode clears cache and regenerates HyPE |

## Dependencies

| Package | Purpose | Size |
|---------|---------|------|
| `nomic[local]` | Embedding model (SDK + GPT4All for local inference) | ~55 MB + ~140 MB model on first use |
| `numpy` | Vector math, .npz cache | Already a dependency |
| `litellm` | HyPE question generation (sync `completion()`) | Already a dependency |
| `sqlite3` | FTS5 full-text search | Python stdlib |

## Data files

| Path | Contents | Regeneration |
|------|----------|-------------|
| `~/.picobot/data/embeddings.npz` | Doc vectors, doc IDs, content hashes, HyPE vectors, HyPE questions, HyPE content hashes | `picobot kb reindex --force` |
| In-memory SQLite | FTS5 index | Rebuilt lazily on first search after invalidation |

The `.npz` file is excluded from git via `*.npz` in `.gitignore`.

## Implementation history

Built from [implementation-plan.md](implementation-plan.md), informed by [report.md](report.md).

| Task | Description | Approach |
|------|-------------|----------|
| T0: Dependencies | Added `nomic[local]`, `numpy`, `EmbeddingsConfig` | Main session |
| TA: FTS5 | SQLite FTS5 index with Porter stemming, BM25 | Fan-out worker (worktree) |
| TB: Embedding index | `EmbeddingIndex` class with .npz cache | Fan-out worker (worktree) |
| TC: RRF fusion | Three-retriever wiring, `_rrf_fuse()` | Main session |
| TD: HyPE | `generate_hype_questions()`, HyPE in build/update/search/cache | Main session |
| TE: Type weighting | SKILL.md boost, journal decay, recency weight | Main session |
| Reindex | `KnowledgeBase.reindex()`, `picobot kb reindex` CLI | Main session |

Tasks A and B ran in parallel via fan-out (separate git worktrees, merged to main). Tasks C-E were sequential in the main session.
