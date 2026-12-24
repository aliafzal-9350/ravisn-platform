"""Are the assistant's answers supported by the documents, and does it admit what it does not know?

    python -m training.evaluate_answers training/data/questions.jsonl --tenant 1

Uses the same search and answer steps as production; nothing is sent or saved
in the database. The judge (--judge) and its embeddings use the Gemini key, or the
OpenAI key when there is no Gemini key.
"""
import argparse
import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List

from src.config import settings
from src.graph.nodes.rag_retriever_node import rag_retriever_node
from src.graph.nodes.response_generator_node import response_generator_node
from src.services.reranker import rerank_scores
from training.dataset import read_jsonl, save_result
from training.metrics import mean

TARGETS = {"context_precision": 0.85, "context_recall": 0.80, "faithfulness": 0.90, "answer_relevancy": 0.85}


async def answer(question: str, tenant: str) -> Dict[str, Any]:
    state = {
        "tenant_id": tenant, "thread_id": None, "message_id": None, "channel": "whatsapp", "raw_content": question,
        "rag_context": "", "final_response": "", "ai_config": {}, "telemetry": {},
    }
    state = await response_generator_node(await rag_retriever_node(state))
    telemetry = state["telemetry"]
    return {
        "question": question,
        "answer": state["final_response"],
        "contexts": ("\n" + state["rag_context"]).split("\n- ")[1:],
        "evidence": telemetry.get("crag_quality"),
        "model": telemetry.get("model"),
        "abstained": bool(telemetry.get("abstained")),
    }


def summarise_unknown(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Questions the documents cannot answer.

    `no_evidence_used` is counted by the system. Whether a reply that did use
    evidence invented something is for a person: fill in `invented` in the
    saved answers.
    """
    return {"questions": len(rows), "no_evidence_used": round(mean([float(not row["contexts"]) for row in rows]), 3) if rows else None}


async def ragas_scores(rows: List[Dict[str, Any]], judge: str) -> List[Dict[str, float]]:
    from openai import AsyncOpenAI
    from ragas.embeddings import OpenAIEmbeddings
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness

    gemini = bool(settings.GEMINI_API_KEY)
    client = AsyncOpenAI(api_key=settings.GEMINI_API_KEY, base_url="https://generativelanguage.googleapis.com/v1beta/openai/") if gemini else AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    embedding_model = settings.GEMINI_EMBEDDING_MODEL if gemini else settings.OPENAI_EMBEDDING_MODEL
    llm = llm_factory(judge, client=client)
    faithfulness, recall, precision = Faithfulness(llm=llm), ContextRecall(llm=llm), ContextPrecision(llm=llm)
    relevancy = AnswerRelevancy(llm=llm, embeddings=OpenAIEmbeddings(client=client, model=embedding_model))
    scores = []
    for row in rows:
        asked = {"user_input": row["question"]}
        result = {"answer_relevancy": await relevancy.ascore(**asked, response=row["answer"])}
        if row["contexts"]:
            contexts = {"retrieved_contexts": row["contexts"]}
            result["faithfulness"] = await faithfulness.ascore(**asked, response=row["answer"], **contexts)
            result["context_recall"] = await recall.ascore(**asked, reference=row["reference"], **contexts)
            result["context_precision"] = await precision.ascore(**asked, reference=row["reference"], **contexts)
            scores.append({name: float(score.value) for name, score in result.items()})
        else:
            # The search found nothing although the documents hold the answer.
            scores.append({"answer_relevancy": float(result["answer_relevancy"].value), "context_recall": 0.0, "context_precision": 0.0})
    return scores


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("questions", type=Path)
    parser.add_argument("--tenant", required=True, help="id of the workspace that holds the test documents")
    parser.add_argument("--judge", default=None, help="model that judges the answers (default: the configured chat model)")
    parser.add_argument("--results", type=Path, default=Path("training/results"))
    args = parser.parse_args()
    if not (settings.GEMINI_API_KEY or settings.OPENAI_API_KEY):
        raise SystemExit("Set GEMINI_API_KEY or OPENAI_API_KEY: one of them is needed for the search and for the judge.")
    args.judge = args.judge or (settings.GEMINI_CHAT_MODEL if settings.GEMINI_API_KEY else settings.OPENAI_CHAT_MODEL)

    questions = read_jsonl(args.questions)
    without_reference = [q["question"] for q in questions if q.get("relevant") and not q.get("answer")]
    if without_reference:
        raise SystemExit(f"{len(without_reference)} answerable questions have no `answer`, for example: {without_reference[0]}")
    await rerank_scores("ready?", ["ready"], wait=None)
    rows = []
    for question in questions:
        rows.append({**await answer(question["question"], args.tenant), "answerable": bool(question.get("relevant")),
                     "reference": question.get("answer"), "invented": None})
    failed = [row for row in rows if not row["answer"]]
    if failed:
        raise SystemExit(f"No AI provider answered {len(failed)} of {len(rows)} questions, so nothing was scored. Check the keys and limits.")

    known = [row for row in rows if row["answerable"]]
    for row, scores in zip(known, await ragas_scores(known, args.judge)):
        row["scores"] = scores
    summary = {name: round(mean([row["scores"][name] for row in known if name in row["scores"]]), 3) for name in TARGETS}
    result = {
        "judge": args.judge, "targets": TARGETS, "questions": len(known), "results": summary,
        # Faithfulness can only be judged on answers that used passages.
        "answered_from_documents": sum(bool(row["contexts"]) for row in known),
        "unanswerable": summarise_unknown([row for row in rows if not row["answerable"]]), "answers": rows,
    }
    print(json.dumps({key: value for key, value in result.items() if key != "answers"}, indent=2))
    save_result("answers", args.questions, result, args.results)


if __name__ == "__main__":
    asyncio.run(main())
