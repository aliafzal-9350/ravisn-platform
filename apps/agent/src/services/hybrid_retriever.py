import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.db.models import KnowledgeChunk
from src.services.embedding_service import OFFLINE_MODEL, EmbeddingService, EmbeddingUnavailableError
from src.services.pii import Redactor
from src.services.reranker import rerank_scores

logger = logging.getLogger(__name__)

# Reciprocal rank fusion: how quickly a result's worth falls with its rank.
RRF_K = 60
LEGACY_EMBEDDING_MODEL = "text-embedding-3-small"
# The model EVIDENCE_SIMILARITY was chosen for.
SIMILARITY_MODEL = "gemini-embedding-2"

# Okapi BM25 (k1 = 1.2, b = 0.75) over the stored word index, within one tenant.
_BM25_SQL = text("""
    WITH terms AS (
        SELECT lexeme FROM unnest(to_tsvector('english', :query))
    ), corpus AS (
        SELECT count(*)::float AS size, avg(char_length(content))::float AS average_length
        FROM knowledge_chunks WHERE tenant_id = :tenant_id
    ), hits AS (
        SELECT c.id, word.lexeme, cardinality(word.positions)::float AS tf, char_length(c.content)::float AS length
        FROM knowledge_chunks c CROSS JOIN LATERAL unnest(c.tsv_content) AS word
        WHERE c.tenant_id = :tenant_id
          AND c.tsv_content @@ (SELECT string_agg(quote_literal(lexeme), ' | ')::tsquery FROM terms)
          AND word.lexeme IN (SELECT lexeme FROM terms)
    ), frequency AS (
        SELECT lexeme, count(*)::float AS documents FROM hits GROUP BY lexeme
    ), scores AS (
        SELECT h.id, sum(
            ln(1 + (corpus.size - f.documents + 0.5) / (f.documents + 0.5))
            * h.tf * 2.2 / (h.tf + 1.2 * (0.25 + 0.75 * h.length / corpus.average_length))
        ) AS score
        FROM hits h JOIN frequency f USING (lexeme) CROSS JOIN corpus
        GROUP BY h.id
    )
    SELECT c.id, c.content, c.metadata, s.score
    FROM scores s JOIN knowledge_chunks c USING (id)
    ORDER BY s.score DESC, c.id
    LIMIT :limit
""")

_STOP_WORDS = frozenset(
    "a an and are at be by can do does for from hai hain have how i in is it ka ke ki kia kya ko me mein my of on or please se "
    "the there to what when where which who will with you your".split()
)


def _words(value: str) -> set:
    return set(re.findall(r"\w+", value.lower())) - _STOP_WORDS


class HybridRetrieverService:
    """Finds the passages of a tenant's documents that answer a question.

    Two searches (by meaning with pgvector, by words with BM25) are merged by
    rank, and a cross-encoder re-ranks the merged list. Its score also decides
    whether the evidence is good enough to answer from.
    """

    @classmethod
    async def hybrid_search(
        cls,
        session: AsyncSession,
        query: str,
        tenant_id: Optional[str],
        limit: int = 3,
        candidates: int = 10,
    ) -> List[Dict[str, Any]]:
        """The best `limit` passages, each with a `rerank_score` from 0 to 1.

        Retrieval is always confined to ``tenant_id``. Without a tenant there is
        no knowledge to search: returning nothing is safer than answering a
        customer from another business's documents.
        """
        # Contact details never help a search, and the query goes to OpenAI.
        query = Redactor().mask(query.strip())
        if not query:
            return []
        if not tenant_id:
            logger.warning("[HybridRetriever] No tenant_id supplied; skipping retrieval.")
            return []

        by_meaning = await cls._dense_vector_search(session, query, str(tenant_id), candidates)
        by_words = await cls._bm25_search(session, query, str(tenant_id), candidates)
        return (await cls._rerank(query, cls._fuse(by_meaning, by_words)))[:limit]

    @classmethod
    async def _dense_vector_search(cls, session: AsyncSession, query: str, tenant_id: str, limit: int) -> List[Dict[str, Any]]:
        try:
            embedding = await EmbeddingService.generate_embedding(query)
        except EmbeddingUnavailableError:
            # The word search still works; the error is already logged.
            return []

        distance = KnowledgeChunk.embedding.cosine_distance(embedding)
        rows = (await session.execute(
            select(KnowledgeChunk.id, KnowledgeChunk.content, KnowledgeChunk.metadata_, (1 - distance).label("similarity"))
            .where(
                KnowledgeChunk.tenant_id == tenant_id, KnowledgeChunk.embedding.isnot(None),
                # Passages from before the model was stored came from OpenAI.
                func.coalesce(KnowledgeChunk.metadata_["embedding_model"].astext, LEGACY_EMBEDDING_MODEL) == EmbeddingService.model(),
            )
            .order_by(distance)
            .limit(limit)
        )).all()
        return [
            {"id": str(row.id), "content": row.content, "metadata": row.metadata_, "vector_score": float(row.similarity)}
            for row in rows
        ]

    @classmethod
    async def _bm25_search(cls, session: AsyncSession, query: str, tenant_id: str, limit: int) -> List[Dict[str, Any]]:
        rows = (await session.execute(_BM25_SQL, {"query": query, "tenant_id": tenant_id, "limit": limit})).all()
        return [
            {"id": str(row.id), "content": row.content, "metadata": row.metadata, "bm25_score": float(row.score)}
            for row in rows
        ]

    @staticmethod
    def _fuse(*rankings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Reciprocal rank fusion: only the ranks count, as the two scores are not comparable."""
        merged: Dict[str, Dict[str, Any]] = {}
        for ranking in rankings:
            for rank, item in enumerate(ranking, start=1):
                entry = merged.setdefault(item["id"], {"rrf_score": 0.0})
                entry.update(item)
                entry["rrf_score"] += 1 / (RRF_K + rank)
        return sorted(merged.values(), key=lambda item: item["rrf_score"], reverse=True)

    @classmethod
    async def _rerank(cls, query: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        scores = await rerank_scores(query, [item["content"] for item in items])
        for index, item in enumerate(items):
            item["reranker"] = "cross_encoder" if scores else "simple"
            score = scores[index] if scores else cls._simple_score(query, item)
            if EmbeddingService.model() == SIMILARITY_MODEL and item.get("vector_score", 0.0) >= settings.EVIDENCE_SIMILARITY:
                score = max(score, settings.EVIDENCE_WEAK)
            item["rerank_score"] = round(score, 4)
        return sorted(items, key=lambda item: (item["rerank_score"], item.get("vector_score", 0.0)), reverse=True)

    @staticmethod
    def _simple_score(query: str, item: Dict[str, Any]) -> float:
        """Stand-in when the cross-encoder is not available.

        Similarities of text-embedding-3-small are low (unrelated texts score
        around 0.15, clear matches from 0.5), so they are stretched to 0..1
        before the shared words are mixed in. Other models have other scales that
        nobody measured, so there only the shared words count.
        """
        meaning = min(max((item.get("vector_score", 0.0) - 0.15) / 0.35, 0.0), 1.0)
        asked = _words(query)
        overlap = len(asked & _words(item["content"])) / len(asked) if asked else 0.0
        if EmbeddingService.model() not in (LEGACY_EMBEDDING_MODEL, OFFLINE_MODEL):
            return overlap
        return 0.7 * meaning + 0.3 * overlap

    @classmethod
    def grade_context_quality(cls, chunks: List[Dict[str, Any]]) -> Tuple[str, float]:
        """HIGH: answer from it. MEDIUM: search again first. LOW: not evidence."""
        score = max((chunk["rerank_score"] for chunk in chunks), default=0.0)
        if score >= settings.EVIDENCE_STRONG:
            return "HIGH", score
        return ("MEDIUM" if score >= settings.EVIDENCE_WEAK else "LOW"), score
