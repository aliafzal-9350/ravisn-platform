# Document Search (RAG)

How the assistant finds the business's own facts, and what it does when there are none. Code: `apps/agent/src/services/hybrid_retriever.py`, `reranker.py` and `graph/nodes/rag_retriever_node.py`.

```mermaid
graph TD
    Q[Customer's question] --> D[Meaning: pgvector cosine, top 10]
    Q --> B[Words: BM25, top 10]
    D --> F[Reciprocal Rank Fusion, k = 60]
    B --> F
    F --> R[Cross-encoder BAAI/bge-reranker-base, keep 3]
    R --> S[With Gemini embeddings: similarity of 0.65 or more counts as at least 0.45]
    S --> G{Best score}
    G -->|0.70 or more| A[Answer from these passages]
    G -->|below 0.70| W[Rewrite the question once in English, search again]
    W --> G2{Best score}
    G2 -->|0.45 or more| A
    G2 -->|below 0.45| N[Say it is not known and offer a person]
```

- **Upload:** PDF, DOCX, TXT and CSV. Each paragraph is one passage and keeps its heading; one longer than 600 characters is cut after a sentence, with up to 80 characters overlap. Each question and answer row of a CSV is one passage. Uploading a document with the same title replaces its old passages in one step; if embedding fails, the old version stays.
- **Embedding model:** OpenAI `text-embedding-3-small` or Google `gemini-embedding-2`, both with 1,536 numbers. Vectors of two models cannot be compared, so each passage remembers its model and a search only uses passages of the current one. After changing it, run `php artisan knowledge:reembed`; it also runs every night.
- **BM25** is computed in SQL over the generated `tsv_content` column (GIN index), with k1 = 1.2 and b = 0.75.
- **Business isolation:** every search is limited to one `tenant_id`; without one it returns nothing.
- **Prompt safety:** passages are given to the model inside `<knowledge>` tags as data, and the IDs used are saved with the reply (inbox, "AI Reasoning").
- **No re-ranker available:** the model loads in the background when the service starts. Until it is ready, or if it cannot be loaded, the service uses a simple score and says so in the log. The thresholds were chosen for the re-ranker, so fix this before relying on answers.

`EVIDENCE_STRONG`, `EVIDENCE_WEAK` and `RERANKER_MODEL` are settings. The design document asks for the thresholds to be calibrated on the team's labelled questions; until that is done they are starting values. `bge-reranker-base` was trained on English and Chinese, so Roman Urdu questions depend on the rewriting step.

A first look at the real model (16 invented questions on 4 passages; this is not an evaluation):

- Plain Roman Urdu questions scored about 0, even with the right passage first. "What are your opening hours?" scored 0.003.
- Written as short English queries (by hand, 10 of them), 9 had the right passage first and scored above every unanswerable question (highest: 0.09). One of those 9, about the shop's address, got only 0.18, so the assistant would say that it does not know.
- So questions must be rewritten below 0.45 too, and `EVIDENCE_WEAK` may be too strict. Calibrate it on labelled questions.
- `BAAI/bge-reranker-v2-m3-int8` is multilingual, needs about half the memory and put the right passage first more often on the original questions (10 of 11, against 8). Compare both with `evaluate_retrieval`.
- With real Gemini embeddings (24 December 2026, 25 invented questions on a 5-paragraph document, again not an evaluation), `bge-reranker-base` scored the Urdu and Roman Urdu questions 0.002 or less, and the multilingual one scored Roman Urdu 0.01 or less and Urdu 0.03 to 0.32. Gemini's similarity was 0.67 or more for 14 of 16 answerable questions, and 0.64 or less for 8 of 9 unanswerable ones. `EVIDENCE_SIMILARITY` = 0.65 comes from this and must be calibrated too. The model is still told to say so when the passages do not contain the answer.
- Scoring 20 full passages took about 1.8 seconds on two CPU threads, far more than the 76 ms that the report plans for the whole search.

Documents uploaded before 24 December 2026 keep their old passages until they are uploaded again.

Results are not published yet; see [apps/agent/training/README.md](apps/agent/training/README.md).
