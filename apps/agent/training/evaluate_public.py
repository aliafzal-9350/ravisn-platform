"""Measures our own model on the public test set, which it never saw in training.

    python -m training.evaluate_public training/public --hosted 60

These are public messages, not the team's own: the result says how well the
model learned this data. evaluate_intents measures it on real customers.
--hosted also asks the hosted model on a random part of the messages, and
compares both on exactly that part.
"""
import argparse
import asyncio
import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.config import settings
from src.services import intent_classifier, intent_model
from src.services.intent_prompt import INTENTS
from src.services.llm_factory import LLMFactory
from training.dataset import read_jsonl, save_result
from training.evaluate_intents import FAILED, _hosted, _keywords
from training.metrics import macro_f1, percentile

EVERYDAY = Path(__file__).with_name("everyday_cases.json")

Row = Dict[str, Any]


def f1(rows: List[Row], answers: List[str]) -> Dict[str, Any]:
    """Macro F1 over the intents that occur in these messages."""
    truth = [row["intent"] for row in rows]
    scores = macro_f1(truth, answers, [intent for intent in INTENTS if intent in truth])
    return {"messages": len(rows), **{name: round(score, 3) for name, score in scores.items()}}


def yes_no(truth: List[bool], predicted: List[bool]) -> Dict[str, Any]:
    hits, found, wanted = sum(t and p for t, p in zip(truth, predicted)), sum(predicted), sum(truth)
    return {"messages": len(truth), "yes": wanted, "accuracy": round(sum(t == p for t, p in zip(truth, predicted)) / len(truth), 3),
            "precision": round(hits / found, 3) if found else None, "recall": round(hits / wanted, 3) if wanted else None}


async def hosted_answers(provider, texts: List[str], store: Path, pause: float) -> Tuple[Dict[str, str], List[float]]:
    """Kept in a file, so that a new version of our model can be compared without asking again."""
    kept = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    ask = _hosted(provider)
    for text in texts:
        if text not in kept:
            start = time.perf_counter()
            if answer := await ask(text):
                kept[text] = [answer.intent, (time.perf_counter() - start) * 1000]
                store.write_text(json.dumps(kept, ensure_ascii=False, indent=0), encoding="utf-8")
            await asyncio.sleep(pause)
    return {text: kept[text][0] for text in texts if text in kept}, [kept[text][1] for text in texts if text in kept]


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--hosted", type=int, default=0, help="messages for the hosted model")
    parser.add_argument("--pause", type=float, default=6.0, help="seconds between messages to the hosted model")
    parser.add_argument("--results", type=Path, default=Path("training/results"))
    args = parser.parse_args()

    rows = read_jsonl(args.folder / "test.jsonl")
    times, found = [], []
    for row in rows:
        start = time.perf_counter()
        prediction = intent_model.predict(row["text"])
        times.append((time.perf_counter() - start) * 1000)
        if prediction is None and intent_model.understands(row["text"]):
            raise SystemExit("The model is not in src/data/intent-model.")
        found.append(prediction or intent_model.Prediction(FAILED, 0.0, 0.0))

    known = [n for n, row in enumerate(rows) if row.get("intent")]
    asked = [rows[n] for n in known]
    own = [found[n].intent for n in known]
    rules = [(await _keywords(row["text"])).intent for row in asked]
    sure = [n for n, k in enumerate(known) if found[k].confidence >= intent_model.MIN_CONFIDENCE]

    def by(field: str) -> Dict[str, Any]:
        return {value: {name: f1([asked[n] for n in chosen], [answers[n] for n in chosen])["macro"] for name, answers in (("own", own), ("rules", rules))}
                | {"messages": len(chosen)}
                for value in sorted({row[field] for row in asked}) if (chosen := [n for n, row in enumerate(asked) if row[field] == value])}

    result: Dict[str, Any] = {
        "intent": {"own small model": f1(asked, own), "keyword rules": f1(asked, rules), "by_language": by("language"), "by_source": by("source"),
                   "when_sure": {"share": round(len(sure) / len(asked), 3), **(f1([asked[n] for n in sure], [own[n] for n in sure]) if sure else {})}},
        "ms_median": round(percentile(times, 0.5), 1), "ms_p95": round(percentile(times, 0.95), 1),
    }

    # Labelled by people, all Roman Urdu. A score of 0.25 is half way between calm and unhappy.
    for name, source, bad, limit in (("unhappy", "sentiment", "negative", 0.25), ("abusive", "offensive", "abusive", settings.FRUSTRATION_THRESHOLD)):
        chosen = [n for n, row in enumerate(rows) if row["source"] == source]
        truth = [rows[n]["tone"] == bad for n in chosen]
        result[name] = {"own small model": yes_no(truth, [found[n].frustration >= limit for n in chosen]),
                        "keyword rules": yes_no(truth, [any(p.search(rows[n]["text"]) for p in intent_classifier.FRUSTRATION) for n in chosen])}
    calm = [n for n, row in enumerate(rows) if row.get("intent") and row.get("tone") != "negative"]
    result["ordinary_customer_messages_sent_to_a_person_for_abuse"] = {
        "messages": len(calm), "sent": sum(found[n].frustration >= settings.FRUSTRATION_THRESHOLD for n in calm)}

    # Written by us without looking at the training data: what customers of ordinary shops ask.
    cases = json.loads(EVERYDAY.read_text(encoding="utf-8"))
    everyday = [{"text": text, "intent": intent} for intent, texts in cases.items() for text in texts]
    everyday_own = [intent_model.predict(row["text"]) for row in everyday]
    sure = [n for n, answer in enumerate(everyday_own) if answer.confidence >= intent_model.MIN_CONFIDENCE]
    result["everyday"] = {
        "own small model": f1(everyday, [answer.intent for answer in everyday_own]),
        "keyword rules": f1(everyday, [(await _keywords(row["text"])).intent for row in everyday]),
        "when_sure": {"share": round(len(sure) / len(everyday), 3), "right": round(sum(everyday_own[n].intent == everyday[n]["intent"] for n in sure) / len(sure), 3)},
    }

    if args.hosted:
        part = random.Random(1).sample(range(len(asked)), args.hosted)
        for provider in LLMFactory._providers():
            name = f"{provider[0]}:{provider[2]}"
            store = args.folder / f"answers-{provider[2]}.json"
            answers, needed = await hosted_answers(provider, [asked[n]["text"] for n in part] + [row["text"] for row in everyday], store, args.pause)
            # A request that failed says nothing about the model, so both are compared on the answered ones.
            answered = [n for n in part if asked[n]["text"] in answers]
            if answered:
                result.setdefault("same_messages", {})[name] = {
                    "ms_median": round(percentile(needed, 0.5)),
                    "hosted": f1([asked[n] for n in answered], [answers[asked[n]["text"]] for n in answered]),
                    "own small model": f1([asked[n] for n in answered], [own[n] for n in answered])}
                result["everyday"][name] = f1(done := [row for row in everyday if row["text"] in answers], [answers[row["text"]] for row in done])
    print(json.dumps(result, indent=2))
    save_result("public", args.folder / "test.jsonl", result, args.results)


if __name__ == "__main__":
    asyncio.run(main())
