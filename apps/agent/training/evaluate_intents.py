"""Compares the intent classifiers on the frozen test set.

    python -m training.evaluate_intents training/data

Always measures the keyword rules and our own small model. Adds every hosted
model with an API key (they are asked without training) and the Qwen model if
INTENT_MODEL_URL is set.
"""
import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional
from unittest.mock import patch

from src.config import settings
from src.services import intent_classifier
from src.services.intent_classifier import Classification
from src.services.intent_prompt import INTENTS
from src.services.llm_factory import LLMFactory
from training.dataset import load, save_result
from training.metrics import macro_f1, percentile, recall

Classifier = Callable[[str], Awaitable[Optional[Classification]]]
FAILED = "no_answer"


async def _keywords(text: str) -> Classification:
    """The rules alone, as production uses them when no model answers."""
    with patch.object(settings, "INTENT_MODEL_URL", ""), patch.object(settings, "INTENT_OWN_MODEL", False), patch.object(LLMFactory, "_providers", return_value=[]):
        return await intent_classifier.classify(text)


def _hosted(provider) -> Classifier:
    async def ask(text: str) -> Optional[Classification]:
        with patch.object(LLMFactory, "_providers", return_value=[provider]):
            return await intent_classifier._hosted(text)
    return ask


async def _own(text: str) -> Optional[Classification]:
    """Our small model alone, also when it is not sure."""
    with patch.object(settings, "INTENT_OWN_MODEL", True):
        found = await intent_classifier._own(text)
    return found and found[0]


def candidates() -> Dict[str, Classifier]:
    found: Dict[str, Classifier] = {"keyword rules": _keywords, "own small model": _own}
    found.update({f"{p[0]}:{p[2]} (no training)": _hosted(p) for p in LLMFactory._providers()})
    if settings.INTENT_MODEL_URL:
        found[f"{settings.INTENT_MODEL} (fine-tuned, local)"] = intent_classifier._local
    return found


async def measure(classifier: Classifier, rows: List[Dict[str, Any]], pause: float = 0.0) -> Dict[str, Any]:
    """One message after the other, so the times are those of a single customer."""
    intents, persons, times = [], [], []
    for row in rows:
        start = time.perf_counter()
        result = await classifier(row["text"])
        times.append((time.perf_counter() - start) * 1000)
        # No usable answer counts as wrong; leaving it out would flatter the model.
        intents.append(result.intent if result else FAILED)
        persons.append(bool(result) and (result.intent == "human_escalation" or result.frustration >= settings.FRUSTRATION_THRESHOLD))
        await asyncio.sleep(pause)

    def f1(chosen: List[int]) -> Dict[str, float]:
        scores = macro_f1([rows[i]["intent"] for i in chosen], [intents[i] for i in chosen], INTENTS)
        return {name: round(score, 3) for name, score in scores.items()}

    needed = [row["needs_person"] for row in rows]
    sent = sum(persons)
    return {
        "messages": len(rows),
        "no_answer": intents.count(FAILED),
        "f1": f1(list(range(len(rows)))),
        "macro_f1_by_language": {
            language: f1([i for i, row in enumerate(rows) if row["language"] == language])["macro"]
            for language in sorted({row["language"] for row in rows})
        },
        "escalation_recall": round(recall(needed, persons), 3),
        "escalation_precision": round(sum(n and p for n, p in zip(needed, persons)) / sent, 3) if sent else None,
        "ms_median": round(percentile(times, 0.5), 1),
        "ms_p95": round(percentile(times, 0.95), 1),
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--results", type=Path, default=Path("training/results"))
    parser.add_argument("--pause", type=float, default=0.0, help="seconds between messages, for providers with a rate limit")
    args = parser.parse_args()

    rows = load(args.folder)["test"]
    results = {}
    for name, classifier in candidates().items():
        results[name] = await measure(classifier, rows, args.pause)
        print(f"{name}: {json.dumps(results[name])}")
    save_result("intents", args.folder / "test.jsonl", {
        "targets": {"macro_f1": 0.85, "escalation_recall": 0.90, "ms_median": 50}, "results": results,
    }, args.results)


if __name__ == "__main__":
    asyncio.run(main())
