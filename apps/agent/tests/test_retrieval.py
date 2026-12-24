"""Finding evidence in the tenant's documents, against a real PostgreSQL."""
import threading
import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio

from src.db.models import KnowledgeBase, KnowledgeChunk
from src.graph.nodes import rag_retriever_node as node
from src.services import hybrid_retriever, reranker
from src.services.embedding_service import OFFLINE_MODEL, EmbeddingService, EmbeddingUnavailableError, _pseudo_embedding
from src.services.hybrid_retriever import HybridRetrieverService
from src.services.llm_factory import LLMFactory

DOCUMENTS = [
    "Refunds are paid within 7 business days after we receive the parcel.",
    "Our shop in Islamabad is open from 10 AM to 8 PM, Monday to Saturday.",
    "Delivery inside Pakistan takes 3 to 5 working days and costs Rs 250.",
    "The delivery rider calls before delivery. Delivery on Sunday is not possible.",
]


@pytest_asyncio.fixture
async def documents(db):
    async with db() as session:
        for tenant, texts in (("1", DOCUMENTS), ("2", ["Refunds are never paid by this other company."])):
            base = KnowledgeBase(id=uuid.uuid4(), tenant_id=tenant, name="KB")
            session.add(base)
            await session.flush()
            session.add_all([KnowledgeChunk(knowledge_base_id=base.id, tenant_id=tenant, content=text, metadata_={"title": text[:12], "embedding_model": OFFLINE_MODEL},
                                            embedding=_pseudo_embedding(text)) for text in texts])
        await session.commit()


@pytest.fixture(autouse=True)
def no_reranker(monkeypatch):
    monkeypatch.setattr(reranker.settings, "RERANKER_MODEL", "")


async def test_bm25_matches_the_textbook_formula(db, documents):
    async with db() as session:
        found = await HybridRetrieverService._bm25_search(session, "delivery costs", "1", 10)

    # "costs" is in one of the documents only, so that one wins although the other says "delivery" three times.
    assert [f["content"][:12] for f in found] == ["Delivery ins", "The delivery"]
    import math
    average = sum(map(len, DOCUMENTS)) / 4

    def part(count, documents_with_it, text):
        return math.log(1 + (4 - documents_with_it + 0.5) / (documents_with_it + 0.5)) * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * len(text) / average))

    assert found[0]["bm25_score"] == pytest.approx(part(1, 2, DOCUMENTS[2]) + part(1, 1, DOCUMENTS[2]))
    assert found[1]["bm25_score"] == pytest.approx(part(3, 2, DOCUMENTS[3]))


async def test_only_the_tenants_own_documents_are_searched(db, documents):
    async with db() as session:
        found = await HybridRetrieverService.hybrid_search(session, "refunds paid", "1", limit=10)

    assert found[0]["content"] == DOCUMENTS[0]
    assert not any("other company" in f["content"] for f in found)


@pytest.mark.parametrize("query", ["'; DROP TABLE x; --", "a:* & !b", "???", "the of and", "\\ ' \""])
async def test_odd_input_is_only_ever_text(db, documents, query):
    async with db() as session:
        await HybridRetrieverService.hybrid_search(session, query, "1")


async def test_the_word_search_still_works_when_embeddings_are_down(db, documents, monkeypatch):
    async def down(_text):
        raise EmbeddingUnavailableError("429")

    monkeypatch.setattr(EmbeddingService, "generate_embedding", down)
    async with db() as session:
        found = await HybridRetrieverService.hybrid_search(session, "refunds", "1")
    assert [f["content"] for f in found] == [DOCUMENTS[0]]


async def test_contact_details_are_not_sent_to_the_embedding_provider(db, documents, monkeypatch):
    seen = []

    async def embed(text):
        seen.append(text)
        return _pseudo_embedding(text)

    monkeypatch.setattr(EmbeddingService, "generate_embedding", embed)
    async with db() as session:
        await HybridRetrieverService.hybrid_search(session, "refund for 0300 1234567", "1")
    assert "1234567" not in seen[0]


def test_a_document_both_searches_like_beats_one_that_a_single_search_ranks_first():
    fused = HybridRetrieverService._fuse([{"id": "a"}, {"id": "b"}], [{"id": "c"}, {"id": "b"}])
    assert [f["id"] for f in fused] == ["b", "a", "c"]
    assert fused[0]["rrf_score"] == pytest.approx(2 / 62)


async def test_the_reranker_decides_the_order(db, documents, monkeypatch):
    async def scores(_query, texts):
        return [0.9 if "Sunday" in text else 0.1 for text in texts]

    monkeypatch.setattr(hybrid_retriever, "rerank_scores", scores)
    async with db() as session:
        found = await HybridRetrieverService.hybrid_search(session, "delivery", "1")
    assert found[0]["content"] == DOCUMENTS[3] and found[0]["reranker"] == "cross_encoder"


@pytest.mark.parametrize("model, evidence", [("gemini-embedding-2", "MEDIUM"), ("text-embedding-3-small", "LOW")])
async def test_a_similar_passage_counts_when_the_reranker_cannot_read_the_question(monkeypatch, model, evidence):
    async def unreadable(_query, texts):
        return [0.001 for _ in texts]

    monkeypatch.setattr(hybrid_retriever, "rerank_scores", unreadable)
    monkeypatch.setattr(EmbeddingService, "model", classmethod(lambda _cls: model))
    found = await HybridRetrieverService._rerank("wapsi ke kitne din?", [
        {"id": "a", "content": "Payment", "vector_score": 0.6}, {"id": "b", "content": "Returns", "vector_score": 0.7}, {"id": "c", "content": "Words only"}])
    assert found[0]["id"] == "b"
    assert HybridRetrieverService.grade_context_quality(found)[0] == evidence
    assert found[1]["rerank_score"] < 0.45


def chunk(score, text="Refunds take 7 days."):
    return {"id": "c1", "content": text, "metadata": {"title": "Policy", "source": "policy.txt"}, "rerank_score": score}


@pytest.fixture
def search(monkeypatch):
    """Scripted search results per query, and a scripted rewrite."""
    results, queries = {}, []

    async def fake_search(_state, query):
        queries.append(query)
        return results.get(query, [])

    async def rewrite(_messages, **_kwargs):
        return {"content": results.get("rewrite", "")} if "rewrite" in results else None

    async def no_history(*_args, **_kwargs):
        return []

    monkeypatch.setattr(node, "_search", fake_search)
    monkeypatch.setattr(node, "load_history", no_history)
    monkeypatch.setattr(LLMFactory, "complete", rewrite)
    return results, queries


async def ask(text):
    return await node.rag_retriever_node({"raw_content": text, "tenant_id": "1", "telemetry": {}, "rag_context": ""})


async def test_strong_evidence_is_used_and_cited(search):
    results, queries = search
    results["refund policy?"] = [chunk(0.88), chunk(0.2, "Unrelated.")]

    state = await ask("refund policy?")

    assert state["rag_context"] == "- Refunds take 7 days."
    assert state["telemetry"]["crag_quality"] == "HIGH" and state["telemetry"]["rag_chunks_found"] == 2
    assert state["telemetry"]["cited_chunk"] == {"id": "c1", "title": "Policy", "snippet": "Refunds take 7 days.", "score": 0.88, "source": "policy.txt"}
    assert queries == ["refund policy?"]


async def test_a_weak_match_is_searched_again_in_other_words(search):
    results, queries = search
    results.update({"paisay wapis kab?": [chunk(0.3)], "rewrite": "refund time", "refund time": [chunk(0.9)]})

    state = await ask("paisay wapis kab?")

    assert queries == ["paisay wapis kab?", "refund time"]
    assert state["telemetry"]["crag_quality"] == "HIGH" and state["rag_context"]


async def test_evidence_that_stays_weak_is_left_out(search):
    results, _ = search
    results.update({"do you sell cars?": [chunk(0.2)], "rewrite": "cars for sale", "cars for sale": [chunk(0.1)]})

    state = await ask("do you sell cars?")

    assert state["telemetry"]["crag_quality"] == "LOW"
    assert state["rag_context"] == "" and "cited_chunk" not in state["telemetry"]


async def test_a_slow_model_download_does_not_hold_up_the_reply(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(reranker.settings, "RERANKER_MODEL", "some/model")
    monkeypatch.setattr(reranker, "_loader", None)
    monkeypatch.setattr(reranker, "_model", None)

    def download():
        release.wait(5)
        reranker._model = SimpleNamespace(rerank=lambda question, documents: [0.0 for _ in documents])

    monkeypatch.setattr(reranker, "_load", download)

    assert await reranker.rerank_scores("q", ["d"], wait=0.05) is None

    release.set()
    assert await reranker.rerank_scores("q", ["d"], wait=None) == [0.5]
