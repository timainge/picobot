# Research Plan: ChromaDB Semantic Search for AI Agent Knowledge Base

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. What is ChromaDB's current state — version, API stability, Python client quality, embedding models supported, performance characteristics?
2. What alternatives to ChromaDB exist for local/embedded vector search (Qdrant, LanceDB, SQLite-vec, Faiss, Milvus Lite, DuckDB vss) and how do they compare?
3. How should embedding be implemented — which models (OpenAI ada-002, local models like all-MiniLM, Cohere), when to embed (on store vs batch), incremental re-embedding strategies?
4. How should semantic search integrate with existing search phases — as a third fallback, as a parallel path with result merging, or as the primary with keyword as fallback?
5. What are the storage and performance implications — index size for typical KB (100-1000 markdown files), query latency, memory usage, startup time?
6. How do other AI agent frameworks (MemGPT/Letta, LangChain, LlamaIndex) implement vector search over markdown knowledge bases?
7. Counter-perspective: Is vector search actually needed? When does semantic search outperform keyword search for structured markdown with frontmatter? What is the added complexity cost vs actual retrieval improvement?

## Project Context Detected

Picobot KB uses markdown files with YAML frontmatter (title, topic, tags). Two-phase search: frontmatter first, full-text fallback. Git-tracked, synced via git. ~100-1000 files typical.
