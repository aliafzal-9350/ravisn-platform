"""The scores of the evaluation plan, in plain Python so they can be checked by hand."""
import math
from typing import Dict, List, Sequence


def macro_f1(truth: Sequence[str], predicted: Sequence[str], classes: Sequence[str]) -> Dict[str, float]:
    """F1 of every class and their plain average ("macro")."""
    scores = {}
    for name in classes:
        hits = sum(t == p == name for t, p in zip(truth, predicted))
        total = sum(t == name for t in truth) + sum(p == name for p in predicted)
        scores[name] = 2 * hits / total if total else 0.0
    return {**scores, "macro": sum(scores.values()) / len(classes)}


def recall(truth: Sequence[bool], predicted: Sequence[bool]) -> float:
    wanted = [p for t, p in zip(truth, predicted) if t]
    return sum(wanted) / len(wanted) if wanted else math.nan


def cohens_kappa(first: Sequence, second: Sequence) -> float:
    """Agreement of two annotators beyond what chance alone would give."""
    size = len(first)
    if not size:
        return math.nan
    observed = sum(a == b for a, b in zip(first, second)) / size
    expected = sum((list(first).count(v) / size) * (list(second).count(v) / size) for v in set(first) | set(second))
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def ranking(relevant: List[bool], total_relevant: int, k: int = 3) -> Dict[str, float]:
    """Scores of one ranked result list. `relevant[i]`: is result i correct?"""
    top = relevant[:k]
    gain = sum(1 / math.log2(i + 2) for i, hit in enumerate(top) if hit)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, total_relevant)))
    first = next((i for i, hit in enumerate(relevant) if hit), None)
    return {
        "precision": sum(top) / k,
        "recall": min(sum(top) / total_relevant, 1.0),
        "mrr": 0.0 if first is None else 1 / (first + 1),
        "ndcg": min(gain / ideal, 1.0),
    }


def mean(values: Sequence[float]) -> float:
    """Average, leaving out scores that could not be computed (NaN)."""
    usable = [v for v in values if not math.isnan(v)]
    return sum(usable) / len(usable) if usable else math.nan


def percentile(values: Sequence[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(math.ceil(share * len(ordered)), len(ordered)) - 1] if ordered else math.nan
