# Research Plan: KB Embedding Strategy for Picobot

**Date**: 2026-02-25
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. Nomic embeddings (nomic-embed-text-v1.5) — quality benchmarks vs all-MiniLM-L6-v2 and OpenAI ada-002, GGUF local inference via llama.cpp/llamafile, Nomic API for remote, Matryoshka dimensionality (768/512/256/128), licensing, package size, and whether a single model can serve both local and API modes transparently.
2. Storing embeddings in YAML frontmatter — feasibility of base64/list encoding a 768-dim float32 vector in frontmatter, size overhead per file, git diff implications, YAML parse performance, and how much re-indexing time/compute this actually saves at 100-1000 docs vs just re-embedding on init.
3. What to embed for agent retrieval — full document vs chunks vs summary vs use-case embeddings ("As an agent I need to: [deep research, validate understanding]"). How does each strategy perform for agent-style queries vs keyword queries? Is there prior art for intent-based embeddings in agent memory systems?
4. No-DB in-memory approach — load pre-computed embeddings from markdown on init, build FAISS IndexFlatIP/IndexFlatL2 in memory, query latency at 100/500/1000 docs, memory footprint, startup time. At what scale does this break down and require a persistent DB? Can faiss-cpu be installed without heavy deps?
5. Hybrid search without a persistent DB — can in-memory vectors handle semantic search while frontmatter tags/categories handle structured filtering? What about FTS — can whoosh/tantivy/sqlite FTS5 provide full-text without a dedicated server? What combination gives the best retrieval at picobot's scale?
6. ChromaDB as embedded library — is it truly embedded (in-process) or does it need a server? Collections per KB topic vs single collection with metadata filtering. Cross-collection search capabilities. Dependency weight breakdown (what pulls in PyTorch?). Can you use ChromaDB with lightweight embedding functions (Nomic, ONNX) to avoid the PyTorch dependency?
7. Unified retrieval pipeline — how to combine and weight KB entries, soul/identity docs, skills, workspace files, and README.md in a single retrieval pipeline. Boosting strategies (document type weights, recency, access frequency). How do Mem0, Letta, and LangChain handle multi-source retrieval with different document types?

## Project Context Detected

Picobot KB: markdown files with YAML frontmatter (title, topic, tags, created, updated). Topics: self/, user/, projects/, domains/, journal/. Two-phase search: frontmatter tags/title first, full-text fallback. Git-tracked with auto-commit, synced via `picobot kb sync`. ~100-1000 files typical. Root README.md injected into every system prompt. Per-topic README.md files. Prior research recommended sqlite-vec over ChromaDB for minimal deps. The user is now exploring whether Nomic + frontmatter-stored embeddings + FAISS could eliminate the DB entirely, and asking specific questions about ChromaDB's packaging model.
