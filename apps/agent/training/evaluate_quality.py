"""Does the quality checker notice bad replies? Half of these invented replies have a known fault.

    python -m training.evaluate_quality

A bad reply counts as noticed when the point it fails on gets 3 or less, which
is when the Insights page shows it. A good one must stay above 3 on all points.
"""
import asyncio
import json
from pathlib import Path

from src.api.v1.analysis import QualityRequest, quality
from training.dataset import save_result

CASES = Path(__file__).with_name("quality_cases.json")


async def main() -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    # Mixed, so that the position does not give the answer away.
    order = sorted(range(len(cases)), key=lambda number: number * 7 % len(cases))
    reviews, models = {}, set()
    for start in range(0, len(order), 10):
        answer = await quality(QualityRequest(replies=[{"id": str(n), **{k: cases[n][k] for k in ("conversation", "reply", "evidence")}} for n in order[start:start + 10]]))
        models.add(answer["model"])
        reviews.update({int(review["id"]): review for review in answer["reviews"]})

    good = [n for n, case in enumerate(cases) if case["bad"] is None and n in reviews]
    bad = [n for n, case in enumerate(cases) if case["bad"] and n in reviews]
    noticed = [n for n in bad if reviews[n][cases[n]["bad"]] <= 3]
    wrongly = [n for n in good if min(reviews[n][point] for point in ("accuracy", "helpfulness", "tone")) <= 3]
    result = {"models": sorted(models), "not_scored": len(cases) - len(reviews), "bad_replies": len(bad), "bad_noticed": len(noticed),
              "good_replies": len(good), "good_marked_as_bad": len(wrongly)}
    print(json.dumps(result, indent=2))
    for n in [*set(bad) - set(noticed), *wrongly]:
        print(cases[n]["bad"], "|", cases[n]["reply"], "|", reviews[n])
    save_result("quality", CASES, result, Path("training/results"))


if __name__ == "__main__":
    asyncio.run(main())
