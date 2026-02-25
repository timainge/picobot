# Sources: ChromaDB Semantic Search Research

**Compiled**: 2026-02-22

## ChromaDB Documentation and Resources

- [ChromaDB PyPI Package](https://pypi.org/project/chromadb/) — Version history, dependencies, release cadence
- [ChromaDB GitHub Releases](https://github.com/chroma-core/chroma/releases) — Release notes and changelogs
- [ChromaDB Changelog](https://www.trychroma.com/changelog) — Feature timeline
- [Chroma is now 4x faster (1.0.0)](https://www.trychroma.com/project/1.0.0) — Rust core rewrite details
- [Persistent Client](https://docs.trychroma.com/docs/run-chroma/persistent-client) — Local storage configuration
- [Embedding Functions](https://docs.trychroma.com/docs/embeddings/embedding-functions) — Supported embedding providers
- [Hybrid Search with RRF](https://docs.trychroma.com/cloud/search-api/hybrid-search) — Built-in Reciprocal Rank Fusion
- [Performance Guide](https://docs.trychroma.com/guides/deploy/performance) — Deployment performance considerations
- [Single-Node Performance](https://docs.trychroma.com/deployment/performance) — Performance and limitations
- [Resource Requirements](https://cookbook.chromadb.dev/core/resources/) — RAM, disk, CPU requirements calculator
- [Memory Management](https://cookbook.chromadb.dev/strategies/memory-management/) — Memory optimization strategies
- [Storage Layout](https://cookbook.chromadb.dev/core/storage-layout/) — Directory structure and file formats
- [Chroma Clients](https://cookbook.chromadb.dev/core/clients/) — Client modes (ephemeral, persistent, HTTP)
- [Chroma Cookbook](https://cookbook.chromadb.dev/) — Usage examples and patterns
- [Chroma FAQ](https://cookbook.chromadb.dev/faq/) — Common issues and solutions
- [GitHub: chroma-core/chroma](https://github.com/chroma-core/chroma) — Source code and issues

## ChromaDB Issues (Performance/Memory)

- [Issue #1323: Database size vs available RAM](https://github.com/chroma-core/chroma/issues/1323)
- [Issue #1411: Memory growing on data addition](https://github.com/chroma-core/chroma/issues/1411)
- [Issue #4024: Memory size increasing issue](https://github.com/chroma-core/chroma/issues/4024)

## Vector Database Comparisons

- [Vector Database Comparison: Pinecone vs Weaviate vs Qdrant vs FAISS vs Milvus vs Chroma (LiquidMetal AI)](https://liquidmetal.ai/casesAndBlogs/vector-comparison/)
- [Best Vector Databases (Firecrawl)](https://www.firecrawl.dev/blog/best-vector-databases)
- [Best 17 Vector Databases for 2026 (lakeFS)](https://lakefs.io/blog/best-vector-databases/)
- [Top 7 Open-Source Vector Databases (AIMultiple)](https://research.aimultiple.com/open-source-vector-databases/)
- [Top 5 Open Source Vector Search Engines (Zilliz)](https://zilliz.com/blog/top-5-open-source-vector-search-engines)
- [The 7 Best Vector Databases in 2026 (DataCamp)](https://www.datacamp.com/blog/the-top-5-vector-databases)
- [Qdrant Benchmarks](https://qdrant.tech/benchmarks/)
- [Chroma vs LanceDB (Zilliz)](https://zilliz.com/comparison/chroma-vs-lancedb)
- [Vector Databases: Lance vs Chroma (Medium)](https://medium.com/@patricklenert/vector-databases-lance-vs-chroma-cc8d124372e9)

## sqlite-vec

- [GitHub: asg017/sqlite-vec](https://github.com/asg017/sqlite-vec) — Source code and documentation
- [sqlite-vec Documentation](https://alexgarcia.xyz/sqlite-vec/) — API reference
- [sqlite-vec v0.1.0 Announcement](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html) — Stable release details
- [SQLite-Vector (sqlite.ai)](https://www.sqlite.ai/sqlite-vector) — Feature overview
- [sqlite-vec (Mozilla Builders)](https://builders.mozilla.org/project/sqlite-vec/) — Project profile
- [SQLiteVec LangChain Integration](https://docs.langchain.com/oss/python/integrations/vectorstores/sqlitevec) — LangChain connector

## LanceDB

- [LanceDB Official Site](https://lancedb.com/) — Product overview
- [GitHub: lancedb/lancedb](https://github.com/lancedb/lancedb) — Source code
- [LanceDB vs Chroma (PeerSpot)](https://www.peerspot.com/products/comparisons/chroma_vs_lancedb) — User comparison

## Embedding Models

- [all-MiniLM-L6-v2 (Hugging Face)](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) — Model card and benchmarks
- [Best Open-Source Embedding Models (BentoML)](https://www.bentoml.com/blog/a-guide-to-open-source-embedding-models) — 2026 guide
- [Benchmark of 16 Open Source Embedding Models (AIMultiple)](https://research.aimultiple.com/open-source-embedding-models/) — Comparative benchmarks
- [Best Embedding Models 2025: MTEB Scores (Ailog)](https://app.ailog.fr/en/blog/guides/choosing-embedding-models) — MTEB leaderboard analysis
- [Best Open-Source Embedding Models Benchmarked (SuperMemory)](https://supermemory.ai/blog/best-open-source-embedding-models-benchmarked-and-ranked/) — Performance rankings
- [Nomic Embed Text v1 Announcement](https://www.nomic.ai/news/nomic-embed-text-v1) — Model details
- [Don't use all-MiniLM-L6-v2 (HN Discussion)](https://news.ycombinator.com/item?id=46081800) — Community perspective on model selection
- [NV-Embed vs BGE-M3 vs Nomic (AI Marketing Labs)](https://ai-marketinglabs.com/lab-experiments/nv-embed-vs-bge-m3-vs-nomic-picking-the-right-embeddings-for-pinecone-rag) — RAG-specific comparison

## Hybrid Search and Result Merging

- [Hybrid Search Guide (Elastic)](https://www.elastic.co/what-is/hybrid-search) — Comprehensive overview
- [Optimizing RAG with Hybrid Search & Reranking (Superlinked)](https://superlinked.com/vectorhub/articles/optimizing-rag-with-hybrid-search-reranking) — RRF and reranking strategies
- [Hybrid Search RAG (Meilisearch)](https://www.meilisearch.com/blog/hybrid-search-rag) — Implementation guide
- [Hybrid Search 30% RAG Improvement (Medium)](https://hskapasi.medium.com/hybrid-search-strategy-how-hybrid-search-improved-performance-by-30-970104a272ca) — Performance benchmarks
- [Implementing RRF in Python (Safjan)](https://safjan.com/implementing-rank-fusion-in-python/) — Code examples
- [Weighted RRF (Elastic Labs)](https://www.elastic.co/search-labs/blog/weighted-reciprocal-rank-fusion-rrf) — Weight calibration strategies
- [RRF for Hybrid Search (OpenSearch)](https://opensearch.org/blog/introducing-reciprocal-rank-fusion-hybrid-search/) — Algorithm details
- [RRF Explained (ParadeDB)](https://www.paradedb.com/learn/search-concepts/reciprocal-rank-fusion) — Mathematical foundations

## AI Agent Memory Frameworks

- [Mem0 Official Site](https://mem0.ai/) — Product overview
- [Mem0 Research: 26% Accuracy Boost](https://mem0.ai/research) — Benchmark results
- [Mem0 Paper (arXiv)](https://arxiv.org/abs/2504.19413) — Academic paper on architecture
- [Graph Memory for AI Agents (Mem0 Blog)](https://mem0.ai/blog/graph-memory-solutions-ai-agents) — Graph memory extension
- [AI Memory Layer Guide (Mem0)](https://mem0.ai/blog/ai-memory-layer-guide) — Implementation patterns
- [Intro to Letta (Letta Docs)](https://docs.letta.com/concepts/memgpt) — MemGPT architecture
- [GitHub: MemGPT/Letta](https://github.com/cpacker/MemGPT) — Source code
- [GitHub: LlamaIndex](https://github.com/run-llama/llama_index) — Document agent framework
- [Survey of AI Agent Memory Frameworks (Graphlit)](https://www.graphlit.com/blog/survey-of-ai-agent-memory-frameworks) — Framework comparison
- [AI Memory Systems Benchmark 2025](https://guptadeepak.com/the-ai-memory-wars-why-one-system-crushed-the-competition-and-its-not-openai/) — Comparative benchmarks
- [Best Open-Source RAG Frameworks 2026 (Firecrawl)](https://www.firecrawl.dev/blog/best-open-source-rag-frameworks) — Framework survey

## Vector Search vs Keyword Search

- [Vector Search vs Semantic Search (Instaclustr)](https://www.instaclustr.com/education/vector-database/vector-search-vs-semantic-search-4-key-differences-and-how-to-choose/) — Comparison guide
- [Semantic Search vs Keyword Search (Redis)](https://redis.io/blog/semantic-search-vs-keyword-search/) — When to use each
- [Semantic vs Vector Search (Meilisearch)](https://www.meilisearch.com/blog/semantic-vs-vector-search) — Key differences
- [Vector Search Explained (Weaviate)](https://weaviate.io/blog/vector-search-explained) — Technical deep dive
- [What is Vector Search (Elastic)](https://www.elastic.co/what-is/vector-search) — Overview
- [What is Vector Search (IBM)](https://www.ibm.com/think/topics/vector-search) — Enterprise perspective

## Tutorials and Guides

- [Embeddings and Vector Databases with ChromaDB (Real Python)](https://realpython.com/chromadb-vector-database/) — Comprehensive tutorial
- [ChromaDB Tutorial (DataCamp)](https://www.datacamp.com/tutorial/chromadb-tutorial-step-by-step-guide) — Step-by-step guide
- [Using Chroma for Embeddings Search (OpenAI Cookbook)](https://cookbook.openai.com/examples/vector_databases/chroma/using_chroma_for_embeddings_search) — OpenAI integration
- [Introduction to Vector Databases using ChromaDB (Dataquest)](https://www.dataquest.io/blog/introduction-to-vector-databases-using-chromadb/) — Beginner guide
- [ChromaDB Semantic Search with Metadata Filters (Medium)](https://medium.com/@sangal.sachin/chromadb-semantic-search-with-metadata-filters-using-python-456887e5e0cd) — Metadata filtering patterns
