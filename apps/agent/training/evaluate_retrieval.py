"""Compares five ways to search the uploaded documents.

    python -m training.evaluate_retrieval training/data/questions.jsonl --tenant 1

The documents of the test must be uploaded in that workspace. Reads only.
"""
import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from src.config import settings
from src.db.session import async_session_factory
from src.services.hybrid_retriever import HybridRetrieverService as Search
from src.services.reranker import rerank_scores
from training.dataset import read_jsonl, save_result
from training.metrics import mean, percentile, ranking

CANDIDATES = 10


def _weighted_sum(by_meaning: List[Dict[str, Any]], by_words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The method this project used before: 0.7 x similarity + 0.3 x word score."""
    best = max((item["bm25_score"] for item in by_words), default=1.0) or 1.0
    merged: Dict[str, Dict[str, Any]] = {}
    for item in [*by_meaning, *by_words]:
        entry = merged.setdefault(item["id"], {**item, "sum": 0.0})
        entry["sum"] += 0.7 * item.get("vector_score", 0.0) + 0.3 * item.get("bm25_score", 0.0) / best
    return sorted(merged.values(), key=lambda item: item["sum"], reverse=True)


async def search_all(session, question: str, tenant: str) -> Dict[str, Dict[str, Any]]:
    """Results and time of every method for one question."""
    async def timed(work):
        start = time.perf_counter()
        return await work, (time.perf_counter() - start) * 1000

    by_meaning, meaning_ms = await timed(Search._dense_vector_search(session, question, tenant, CANDIDATES))
    if not by_meaning:
        raise SystemExit("The search by meaning found nothing. Is GEMINI_API_KEY or OPENAI_API_KEY set, and are the documents uploaded in this workspace?")
    by_words, words_ms = await timed(Search._bm25_search(session, question, tenant, CANDIDATES))
    fused = Search._fuse(by_meaning, by_words)
    scores, rerank_ms = await timed(rerank_scores(question, [item["content"] for item in fused]))
    both_ms = meaning_ms + words_ms
    found = {
        "meaning only": {"items": by_meaning, "ms": meaning_ms},
        "words only (BM25)": {"items": by_words, "ms": words_ms},
        "weighted sum (old)": {"items": _weighted_sum(by_meaning, by_words), "ms": both_ms},
        "rank fusion": {"items": fused, "ms": both_ms},
    }
    if scores:
        order = sorted(range(len(fused)), key=lambda i: scores[i], reverse=True)
        found["rank fusion + re-ranker"] = {"items": [fused[i] for i in order], "ms": both_ms + rerank_ms, "score": max(scores)}
    return found


def judge(items: List[Dict[str, Any]], phrases: List[str]) -> Dict[str, float]:
    """A passage is correct when it holds one of the marked phrases of the question."""
    def clean(text: str) -> str:
        return " ".join(text.lower().split())

    contents = [clean(item["content"]) for item in items]
    wanted = [clean(phrase) for phrase in phrases]
    return ranking([any(phrase in content for phrase in wanted) for content in contents], len(wanted))


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("questions", type=Path)
    parser.add_argument("--tenant", required=True, help="id of the workspace that holds the test documents")
    parser.add_argument("--results", type=Path, default=Path("training/results"))
    args = parser.parse_args()

    questions = read_jsonl(args.questions)
    answerable = [q for q in questions if q.get("relevant")]
    if not answerable:
        raise SystemExit("No question has `relevant` phrases. See training/README.md.")
    scores: Dict[str, List[Dict[str, float]]] = {}
    times: Dict[str, List[float]] = {}
    await rerank_scores("ready?", ["ready"], wait=None)  # so that no question pays for loading the model
    best: Dict[str, List[float]] = {"answerable": [], "unanswerable": []}
    async with async_session_factory() as session:
        for question in questions:
            for method, found in (await search_all(session, question["question"], args.tenant)).items():
                if "score" in found:
                    best["answerable" if question.get("relevant") else "unanswerable"].append(round(found["score"], 3))
                if question.get("relevant"):
                    scores.setdefault(method, []).append(judge(found["items"], question["relevant"]))
                    times.setdefault(method, []).append(found["ms"])

    results = {
        method: {**{f"{name}@3" if name != "mrr" else name: round(mean([row[name] for row in rows]), 3) for name in rows[0]},
                 "ms_median": round(percentile(times[method], 0.5), 1)}
        for method, rows in scores.items()
    }
    # A question with one correct passage can reach 1/3 at most, however good the search is.
    ceiling = round(mean([min(len(q["relevant"]), 3) / 3 for q in answerable]), 3)
    for method, row in results.items():
        print(f"{method}: {json.dumps(row)}")
    print(f"Highest Precision@3 that these questions allow: {ceiling}")
    save_result("retrieval", args.questions, {
        "questions": len(answerable), "reranker": settings.RERANKER_MODEL, "targets": {"precision@3": 0.85},
        "precision@3_ceiling": ceiling, "results": results,
        # For choosing EVIDENCE_STRONG and EVIDENCE_WEAK: the two groups should lie far apart.
        "best_reranker_score": {group: sorted(values) for group, values in best.items()},
    }, args.results)


if __name__ == "__main__":
    asyncio.run(main())
