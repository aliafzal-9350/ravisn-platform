"""Everyday messages to small businesses, invented by Gemini, for what the public datasets lack.

    GEMINI_API_KEY=... python -m training.everyday_data training/public

The public data has almost no questions about opening hours, location or a
single product. Gemini writes messages for many kinds of business from the
definitions of the intents. It never sees everyday_cases.json, and messages
that look like one of those are left out.
"""
import argparse
import asyncio
import json
import random
from pathlib import Path
from typing import Dict, List

import httpx

from src.config import settings
from src.services.intent_prompt import INTENTS
from training.public_data import TRANSLATORS, remove_lookalikes

BUSINESSES = ("clothing shop", "shoe shop", "bakery", "restaurant", "dental clinic", "doctor's clinic", "beauty salon", "barber", "mobile phone shop",
              "electronics shop", "furniture shop", "tailor", "car workshop", "gym", "tuition academy", "pharmacy", "jewellery shop", "travel agency",
              "photo studio", "grocery shop", "home cleaning service", "online gift shop", "bookshop", "event decorator")
LANGUAGES = {"roman_urdu": "Roman Urdu as typed on WhatsApp in Pakistan (inconsistent spelling, some English words, little punctuation)",
             "english": "simple English as typed on WhatsApp in Pakistan (short, sometimes with mistakes)"}
MEANINGS = {
    "faq_inquiry": "a general question about the business: hours, holidays, location, branches, parking, payment methods, delivery area, cost or time in general, "
                   "warranty, return rules, services, or a greeting or thanks",
    "product_sales": "wants to buy or asks about a product or its price: price, size, colour, stock, discount, bargaining, recommendation, placing a new order",
    "order_support": "about an order that was already made: where it is, late, wrong, damaged, missing, exchange, refund, cancel or change it, charged wrongly, a problem with the rider",
    "appointment_booking": "wants, changes, confirms or cancels an appointment, booking, visit or time slot, or asks which times are free",
    "human_escalation": "wants a person instead of the bot, a manager, a call from staff, or to file a formal complaint",
}
PROMPT = """Write messages that customers send to a {business}. Language: {language}.
Write 14 messages for each of these meanings:
{meanings}
Make them as different from each other as you can: 1 to 20 words, direct and indirect, polite, plain and annoyed, some without any typical keyword. No names, no phone numbers.
Answer only with a JSON object that has the five names as keys and an array of 14 strings each."""


async def write(folder: Path, pause: float) -> List[Dict[str, str]]:
    store = folder / "everyday-raw.json"
    done = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    jobs = [(b, name) for b in BUSINESSES for name in LANGUAGES if f"{b}/{name}" not in done]

    async def work(model: str, client: httpx.AsyncClient) -> None:
        failures = 0
        while jobs and failures < 20:
            business, language = job = jobs.pop()
            prompt = PROMPT.format(business=business, language=LANGUAGES[language], meanings="\n".join(f"- {name}: {text}" for name, text in MEANINGS.items()))
            try:
                response = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                             headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                                             json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 1.0, "responseMimeType": "application/json"}})
                response.raise_for_status()
                answer = json.loads(response.json()["candidates"][0]["content"]["parts"][-1]["text"])
                done["/".join(job)] = {intent: [text.strip() for text in answer[intent] if isinstance(text, str) and text.strip()] for intent in INTENTS}
            except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError) as e:
                jobs.append(job)
                failures += 1
                print(f"{model}: {type(e).__name__} {str(e)[:60]}", flush=True)
                await asyncio.sleep(min(5 * failures, 30))
                continue
            failures = 0
            store.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
            print(f"{len(jobs)} left", flush=True)
            await asyncio.sleep(pause)

    async with httpx.AsyncClient(timeout=60) as client:
        await asyncio.gather(*(work(model, client) for model in TRANSLATORS))
    if jobs:
        raise SystemExit("Gemini did not answer. Run this again later; finished parts are kept.")
    return [{"text": text, "intent": intent, "source": "everyday", "language": key.split("/")[1]} for key, answer in done.items() for intent in INTENTS for text in answer[intent]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pause", type=float, default=4.0)
    args = parser.parse_args()
    rows = list({row["text"].lower(): row for row in asyncio.run(write(args.folder, args.pause))}.values())
    random.Random(42).shuffle(rows)
    cases = json.loads(Path(__file__).with_name("everyday_cases.json").read_text(encoding="utf-8"))
    splits = {"train": rows[len(rows) // 10:], "validation": rows[:len(rows) // 10], "test": [{"text": text} for texts in cases.values() for text in texts]}
    remove_lookalikes(splits)
    for split in ("train", "validation"):
        (args.folder / f"everyday-{split}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in splits[split]), encoding="utf-8")
        print(split, len(splits[split]))


if __name__ == "__main__":
    main()
