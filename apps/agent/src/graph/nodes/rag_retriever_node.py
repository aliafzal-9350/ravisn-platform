import logging
import re
from typing import Any, Dict, List, Optional

from src.config import settings
from src.db.session import async_session_factory
from src.graph.state import AgentState
from src.services.conversation_history import load_history
from src.services.hybrid_retriever import HybridRetrieverService
from src.services.llm_factory import LLMFactory

logger = logging.getLogger(__name__)

_REWRITE_PROMPT = (
    "Rewrite the customer's last message as one short English search query for a company's help documents. "
    "Use the conversation to fill in what 'it', 'that' or a follow-up question refers to, and translate Roman Urdu. "
    "Do not answer it and do not add anything the customer did not ask. Output only the query."
)
# Messages without letters (thumbs up, "??") or with one short word have nothing to search for.
_SEARCHABLE = re.compile(r"\w{3,}")


async def _rewrite(state: AgentState, query: str) -> Optional[str]:
    history = await load_history(state.get("thread_id"), state.get("message_id"), limit=6)
    lines = "\n".join(f"{turn['role']}: {turn['content']}" for turn in history)
    result = await LLMFactory.complete(
        [{"role": "system", "content": _REWRITE_PROMPT},
         {"role": "user", "content": f"Conversation:\n{lines or '(none)'}\n\nLast message: {query}"}],
        temperature=0.0, max_tokens=60, timeout=6.0,
    )
    rewritten = result["content"].strip().strip('"') if result else ""
    return rewritten if rewritten and rewritten.lower() != query.lower() else None


async def _search(state: AgentState, query: str) -> List[Dict[str, Any]]:
    async with async_session_factory() as session:
        return await HybridRetrieverService.hybrid_search(session=session, query=query, tenant_id=state.get("tenant_id"), limit=3)


async def rag_retriever_node(state: AgentState) -> AgentState:
    """Looks up evidence for the answer and grades it.

    Strong evidence is used as it is. Otherwise the question is rephrased (which
    also resolves follow-ups and Roman Urdu) and searched once more. What is
    still weak is left out, and the answer has to say that we do not know.
    """
    query = (state.get("raw_content") or "").strip()
    telemetry = state["telemetry"]
    state["rag_context"] = ""
    if not _SEARCHABLE.search(query):
        telemetry["crag_quality"] = "NONE"
        return state

    try:
        chunks = await _search(state, query)
        grade, score = HybridRetrieverService.grade_context_quality(chunks)
        if grade != "HIGH" and state.get("tenant_id"):
            rewritten = await _rewrite(state, query)
            if rewritten:
                telemetry["rag_rewritten_query"] = rewritten
                again = await _search(state, rewritten)
                new_grade, new_score = HybridRetrieverService.grade_context_quality(again)
                if new_score > score:
                    chunks, grade, score = again, new_grade, new_score
    except Exception as e:
        logger.error(f"[RagRetrieverNode] Error retrieving hybrid RAG context: {e}")
        telemetry["crag_quality"] = "ERROR"
        return state

    telemetry["crag_quality"] = grade
    telemetry["crag_score"] = score
    telemetry["rag_chunks_found"] = len(chunks)
    logger.info(f"[RagRetrieverNode] Evidence {grade} ({score:.2f}), {len(chunks)} passages")
    if grade == "LOW":
        return state

    # A weak passage next to a good one only invites a wrong answer.
    used = [chunk for chunk in chunks if chunk["rerank_score"] >= settings.EVIDENCE_WEAK]
    state["rag_context"] = "\n".join(f"- {chunk['content']}" for chunk in used)
    telemetry["reranker"] = used[0].get("reranker")
    telemetry["documents"] = [_citation(chunk) for chunk in used]
    telemetry["cited_chunk"] = telemetry["documents"][0]
    return state


def _citation(chunk: Dict[str, Any]) -> Dict[str, Any]:
    """What the inbox shows under "AI Reasoning"."""
    metadata = chunk.get("metadata") or {}
    return {
        "id": chunk.get("id"),
        "title": metadata.get("title") or metadata.get("question") or metadata.get("source"),
        "snippet": (chunk.get("content") or "")[:240],
        "score": chunk["rerank_score"],
        "source": metadata.get("source"),
    }
