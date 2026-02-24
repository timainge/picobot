# Enquiry 6: How Other Agent Frameworks Implement Vector Search

**Question**: How do other AI agent frameworks (MemGPT/Letta, LangChain, LlamaIndex) implement vector search over markdown knowledge bases?

## Findings

### Mem0: Universal Memory Layer

**Architecture**: Mem0 is a dedicated memory layer that sits between the application and the LLM. It is the closest analogue to Picobot's KB system.

**How it works (two-phase pipeline)**:

1. **Extraction Phase**: Ingests the latest exchange, a rolling summary, and the most recent messages. Uses an LLM to extract candidate memories (facts, preferences, relationships).

2. **Update Phase**: Each new fact is compared against the top-k similar entries in the vector database using embedding similarity. If a match is found, the existing memory is updated; otherwise, a new memory is created.

**Vector search role**: Core to retrieval. Every memory is converted to a semantic embedding. Retrieval uses vector similarity — the agent's query finds related memories through vector proximity, not keyword matching.

**Graph memory extension (Mem0g)**: Extracts entities and relationships from every memory write. Stores embeddings in the vector database and mirrors relationships in a graph backend (e.g., Neptune Analytics). Retrieval first identifies key entities in the query, locates corresponding graph nodes, then explores relationships to build a relevant subgraph.

**Performance claims**: 26% improvement over OpenAI's memory in LLM-as-a-Judge metrics. 91% lower p95 latency. 90%+ token cost savings (by retrieving only relevant memories instead of full context).

**Relevance to Picobot**: Mem0's architecture validates the value of vector search for agent memory. Key insight: Mem0 uses the LLM itself to extract structured memories from conversations, then stores those as embeddings. Picobot's approach (agent directly writes KB entries) is simpler but achieves a similar goal. Adding vector search to Picobot's KB would bring it closer to Mem0's retrieval quality without Mem0's complexity.

### Letta (formerly MemGPT): Stateful Agent Memory

**Architecture**: Two-tier memory system:

1. **Core memory**: In-context, editable blocks (similar to Picobot's system prompt injection from `README.md`)
2. **Archival memory**: Persistent storage beyond the context window, accessed via embedding-based lookups

**Vector search role**: Archival memory uses embeddings for retrieval. The agent has explicit tools to:
- `archival_memory_insert(content)`: Store to archival with automatic embedding
- `archival_memory_search(query, page)`: Semantic search over archival, with pagination

**Key design decision**: The agent decides *when* to search archival memory — it's a tool call, not automatic injection. This is similar to Picobot's `kb(action="search")` tool.

**Relevance to Picobot**: Letta's archival memory is the closest architectural match to Picobot's KB. The key difference is that Letta auto-embeds on insert and searches via embeddings by default. Adding semantic search to Picobot's KB tool would achieve parity.

### LangChain: RAG-Oriented Vector Search

**Architecture**: LangChain treats vector search as a first-class primitive. The `VectorStore` abstraction supports 50+ backends (Chroma, FAISS, Pinecone, Weaviate, etc.).

**Document loading pipeline**:
```
Document Loader -> Text Splitter -> Embedding Model -> Vector Store
```

**Key components**:
- **Document Loaders**: Read from files (markdown, PDF, etc.), APIs, databases
- **Text Splitters**: Chunk documents into embedding-sized pieces (important for long documents)
- **Embedding Models**: Abstraction over OpenAI, HuggingFace, Cohere, etc.
- **Vector Stores**: Abstraction over storage backends
- **Retrievers**: Wrap vector stores with additional logic (MMR, self-query, etc.)

**Hybrid search support**: LangChain's `EnsembleRetriever` combines multiple retrievers (e.g., BM25 + vector) with configurable weights. This is essentially RRF-style merging.

**Relevance to Picobot**: LangChain is far more complex than what Picobot needs. But two concepts are worth borrowing:
1. **Text splitting**: For long markdown documents (> 512 tokens), splitting into chunks before embedding improves retrieval quality
2. **Retriever abstraction**: A clean interface for swapping search backends

### LlamaIndex: Document Agent

**Architecture**: LlamaIndex is specifically designed for indexing and querying documents. It's the most document-centric framework.

**Index types**:
- **VectorStoreIndex**: Embeds documents, stores in vector DB, queries by similarity
- **SummaryIndex**: Stores summaries, queries against summaries first
- **KeywordTableIndex**: Keyword extraction + lookup (similar to Picobot's frontmatter search)
- **ComposableGraph**: Combines multiple indexes hierarchically

**Key concept — Nodes**: Documents are broken into nodes (chunks). Each node has:
- Content text
- Embedding vector
- Metadata (source file, position, relationships)
- Parent/child relationships

**Query pipeline**:
```
Query -> Retriever (find relevant nodes) -> Response Synthesizer (generate answer from nodes)
```

**Relevance to Picobot**: LlamaIndex's `KeywordTableIndex` + `VectorStoreIndex` combination is essentially what Picobot would achieve by adding semantic search. The hybrid approach (keyword for precision, vector for recall) is well-validated in LlamaIndex's architecture.

### Common Patterns Across Frameworks

| Pattern | Mem0 | Letta | LangChain | LlamaIndex | Picobot (current) | Picobot (proposed) |
|---------|------|-------|-----------|------------|-------------------|-------------------|
| Vector search | Core | Archival | Primary | Primary | None | Phase 3 fallback |
| Keyword search | No | No | Optional (BM25) | Yes (KW index) | Phase 1+2 | Phase 1+2 |
| Hybrid merge | No | No | EnsembleRetriever | ComposableGraph | N/A | RRF (future) |
| Chunking | No (short mems) | No (short mems) | Yes | Yes | No | Maybe |
| Auto-embed on store | Yes | Yes | Yes | Yes | No | Yes (proposed) |
| Metadata filtering | Yes | No | Yes | Yes | Yes (frontmatter) | Yes |
| Source of truth | Vector DB | Vector DB | Vector DB | Vector DB | Markdown files | Markdown files |

### Key Insight: Source of Truth

Every framework except Picobot treats the **vector database as the source of truth**. Documents are loaded *into* the vector DB, and the original files become secondary.

Picobot's design (markdown files as source of truth, vector DB as a derived index) is actually architecturally superior for several reasons:

1. **Human-readable**: Knowledge is always accessible as plain files
2. **Git-trackable**: Version control, diff, merge work naturally
3. **Tool-agnostic**: Can switch vector backends without data loss
4. **Debuggable**: Can inspect exactly what's in the KB without querying a DB

The proposed design (embed on store, re-embed on sync, markdown remains canonical) preserves these advantages while adding semantic search capability.

## Evaluation

### Lessons for Picobot

1. **Vector search for agent memory is validated**: All major frameworks use it. Mem0's 26% improvement suggests meaningful retrieval quality gains.

2. **Auto-embed on store is universal**: Every framework embeds at write time. This confirms the synchronous embedding approach.

3. **Chunking may not be needed**: Mem0 and Letta work with short memory entries (similar to Picobot KB entries). Chunking is only important for long documents. Picobot's KB entries are typically short (100-500 words). Skip chunking initially; add it later if entries get longer.

4. **Hybrid > pure vector**: LangChain and LlamaIndex both support combining keyword and vector search. Picobot's existing keyword phases should be preserved, not replaced.

5. **Markdown as source of truth is a strength**: No other framework does this. Picobot should lean into this advantage — the vector index is a cache, not the canonical store.

6. **Agent-driven search is correct**: Letta's approach (agent explicitly calls search) matches Picobot's tool-based design. Automatic injection of all relevant memories (as Mem0 does) is more complex and less controllable.

## Sources

- https://mem0.ai/
- https://mem0.ai/research
- https://arxiv.org/abs/2504.19413
- https://docs.letta.com/concepts/memgpt
- https://github.com/cpacker/MemGPT
- https://github.com/run-llama/llama_index
- https://www.graphlit.com/blog/survey-of-ai-agent-memory-frameworks
- https://guptadeepak.com/the-ai-memory-wars-why-one-system-crushed-the-competition-and-its-not-openai/
- https://www.firecrawl.dev/blog/best-open-source-rag-frameworks
- https://mem0.ai/blog/ai-memory-layer-guide
