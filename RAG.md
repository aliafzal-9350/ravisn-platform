# Document Search (RAG)

How the assistant finds the business's own facts, and what it does when there are none. Code: `apps/agent/src/services/hybrid_retriever.py`, `reranker.py` and `graph/nodes/rag_retriever_node.py`.

```mermaid
graph TD
    Q[Customer's question] --> D[Meaning: pgvector cosine, top 10]
    Q --> B[Words: BM25, top 10]
    D --> F[Reciprocal Rank Fusion, k = 60]
    B --> F
    F --> R[Cross-encoder BAAI/bge-reranker-base, keep 3]
    R --> G{Best score}
    G -->|0.70 or more| A[Answer from these passages]
    G -->|below 0.70| W[Rewrite the question once in English, search again]
    W --> G2{Best score}
    G2 -->|0.45 or more| A
    G2 -->|below 0.45| N[Say it is not known and offer a person]
```

- **Upload:** PDF, DOCX, TXT and CSV. Text is split into 600 characters with 80 overlap; each question and answer row of a CSV is one passage. Uploading a document with the same title replaces its old passages in one step; if embedding fails, the old version stays.
- **BM25** is computed in SQL over the generated `tsv_content` column (GIN index), with k1 = 1.2 and b = 0.75.
- **Business isolation:** every search is limited to one `tenant_id`; without one it returns nothing.
- **Prompt safety:** passages are given to the model inside `<knowledge>` tags as data, and the IDs used are saved with the reply (inbox, "AI Reasoning").
- **No re-ranker available:** the service falls back to a simple score and logs an error. The thresholds were chosen for the re-ranker, so fix this before relying on answers.

`EVIDENCE_STRONG`, `EVIDENCE_WEAK` and `RERANKER_MODEL` are settings. The design document asks for the thresholds to be calibrated on the team's labelled questions; until that is done they are starting values. `bge-reranker-base` was trained on English and Chinese, so Roman Urdu questions depend on the rewriting step. Measure this before the defence.

Results are not published yet; see [apps/agent/training/README.md](apps/agent/training/README.md).
