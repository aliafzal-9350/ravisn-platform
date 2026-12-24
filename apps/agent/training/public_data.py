"""Builds a training set from public datasets, for as long as the team's own messages are missing.

    pip install -r training/requirements.txt
    python -m training.public_data training/public

Writes train.jsonl, validation.jsonl and test.jsonl. Each line has an `intent`,
a `tone` or both. MODEL_CARD.md explains the sources and what a result on them
can and cannot show. With GEMINI_API_KEY, `--translate` also has a share of the
English messages rewritten in Roman Urdu, each inside its own split.
"""
import argparse
import asyncio
import io
import json
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterator, List

import httpx

SEED = 42
SPLITS = ("train", "validation", "test")
# Pinned to a commit, so that everyone builds the same data.
FILES = {
    "bitext": "bitext/Bitext-customer-support-llm-chatbot-training-dataset/resolve/430d1a89bd93bd1fa23c16f29dd53e73f0087443/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv",
    "hinglish_retail": "Hari5115/hinglish-retail-intent-dataset/resolve/3b4ab333bfeab463c9407911e958a5e6af6199ac/data/{split}-00000-of-00001.parquet",
    "hinglish_support": "Sachin-099/hinglish-support-intents-india/resolve/8eff53ea0bcffa3d578aa7d1eb664019efe987d8/data/{split}-00000-of-00001.parquet",
    "clinc": "clinc/clinc_oos/resolve/155b9c710419136e17307b80d0a13e68cd46b4ec/plus/{split}-00000-of-00001.parquet",
    "sentiment": "junaid008/pak_roman_urdu_sentiment/resolve/167eb7dd291c524f314ada61dd42580e2e97745a/data/train.parquet",
    "offensive": "community-datasets/roman_urdu_hate_speech/resolve/d1e9fb2fc4d973306dc2c647b086a9f90244c9a3/Coarse_Grained/{split}-00000-of-00001.parquet",
    "toxic": "hafiz-hassaan-saeed/Roman-Urdu-Toxic-Corpus/resolve/87561e5d70cce3f4018111ac6fcf5655cf8c68fb/RUT.parquet",
}

# The original labels, in the words of src/services/intent_prompt.py. Labels that fit none are left out.
INTENTS = {
    "bitext": {
        "faq_inquiry": "check_payment_methods delivery_options delivery_period check_refund_policy check_cancellation_fee create_account "
                       "edit_account delete_account recover_password newsletter_subscription",
        "product_sales": "place_order",
        "order_support": "cancel_order change_order change_shipping_address track_order get_refund track_refund payment_issue check_invoice",
        "human_escalation": "contact_human_agent contact_customer_service complaint",
    },
    "hinglish_retail": {
        "faq_inquiry": "other",
        "product_sales": "product_availability product_information discount_query",
        "order_support": "track_order cancel_order exchange_product refund_status delivery_complaint damaged_item wrong_item return_request payment_issue",
    },
    "hinglish_support": {"order_support": "refund_status order_delay wrong_or_damaged_item cancel_order"},
    "clinc": {
        "faq_inquiry": "greeting thank_you goodbye",
        "product_sales": "order",
        "order_support": "order_status",
        "appointment_booking": "restaurant_reservation cancel_reservation confirm_reservation accept_reservations schedule_maintenance schedule_meeting",
    },
}
# At most this many of each original label, so that the largest dataset does not drown the others.
LIMITS = {"train": 400, "validation": 30, "test": 30}
TOXIC_LIMIT = {"train": 8000, "validation": 500, "test": 0}
TRANSLATIONS = {"train": 400, "validation": 40, "test": 60}  # per intent

INTENT_NAMES = ("faq_inquiry", "product_sales", "order_support", "appointment_booking", "human_escalation")
# Both work at the same time; one of them is often overloaded.
TRANSLATORS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")

Row = Dict[str, Any]


def _clean(text: str) -> str:
    text = re.sub(r"\{\{[^}]*\}\}", "12588", str(text))  # Bitext writes {{Order Number}}
    return re.sub(r"\s+", " ", re.sub(r"https?://\S+|@\w+", " ", text)).strip()


def _own_split(position: int) -> str:
    return ("test", "validation")[position % 10] if position % 10 < 2 else "train"


def read(folder: Path) -> Iterator[Row]:
    import pandas

    def table(name: str, split: str = ""):
        address = FILES[name].format(split=split)
        path = folder / "downloads" / f"{name}-{split or 'all'}{Path(address).suffix}"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            response = httpx.get(f"https://huggingface.co/datasets/{address}", follow_redirects=True, timeout=120)
            response.raise_for_status()
            path.write_bytes(response.content)
        frame = pandas.read_csv(path) if path.suffix == ".csv" else pandas.read_parquet(path)
        return frame.sample(frac=1, random_state=SEED)

    def names(name: str, column: str) -> List[str]:
        """The label names, which the parquet file keeps next to the numbers."""
        import pyarrow.parquet
        schema = pyarrow.parquet.read_schema(folder / "downloads" / f"{name}-train.parquet")
        return json.loads(schema.metadata[b"huggingface"])["info"]["features"][column]["names"]

    intent_of = {name: {old: new for new, olds in groups.items() for old in olds.split()} for name, groups in INTENTS.items()}

    for position, (text, label) in enumerate(table("bitext")[["instruction", "intent"]].itertuples(index=False)):
        if label in intent_of["bitext"]:
            yield {"text": text, "intent": intent_of["bitext"][label], "label": label, "source": "bitext", "language": "english", "split": _own_split(position)}

    for split in SPLITS:
        for text, label in table("hinglish_retail", split)[["text", "label"]].itertuples(index=False):
            yield {"text": text, "intent": intent_of["hinglish_retail"][label], "label": label, "source": "hinglish_retail", "language": "roman_hindi", "split": split}

        frame = table("hinglish_support", split)
        intents, sentiments = names("hinglish_support", "intent"), names("hinglish_support", "sentiment")
        for text, label, sentiment in frame[["text", "intent", "sentiment"]].itertuples(index=False):
            if not re.search(r"[\u0900-\u097f]", text):
                yield {"text": text, "intent": intent_of["hinglish_support"].get(intents[label]), "label": intents[label],
                       "tone": "negative" if sentiments[sentiment] == "negative" else "calm",
                       "source": "hinglish_support", "language": "roman_hindi", "split": split}

        frame = table("clinc", split)
        labels = names("clinc", "intent")
        for text, label in frame[["text", "intent"]].itertuples(index=False):
            if labels[label] in intent_of["clinc"]:
                yield {"text": text, "intent": intent_of["clinc"][labels[label]], "label": labels[label], "source": "clinc", "language": "english", "split": split}

    # Its test file has no labels (-1), so its validation file is the test here.
    for name in ("train", "validation"):
        for position, (text, label) in enumerate(table("offensive", name)[["tweet", "label"]].itertuples(index=False)):
            split = "test" if name == "validation" else "validation" if position % 10 == 0 else "train"
            # Normal only means not offensive here; the writer may still be unhappy.
            yield {"text": text, "tone": ("abusive", "not_abusive")[label], "source": "offensive", "language": "roman_urdu", "split": split}

    for position, (text, sentiment) in enumerate(table("sentiment")[["text", "sentiment"]].itertuples(index=False)):
        yield {"text": text, "tone": "negative" if sentiment == "negative" else "calm", "source": "sentiment", "language": "roman_urdu", "split": _own_split(position)}

    for position, (text, toxic) in enumerate(table("toxic")[["Roman_Urdu", "Toxic"]].itertuples(index=False)):
        yield {"text": text, "tone": "abusive" if toxic else "not_abusive", "source": "toxic", "language": "roman_urdu", "split": _own_split(position)}


def limit(rows: Iterator[Row]) -> Dict[str, List[Row]]:
    splits, seen, used = {split: [] for split in SPLITS}, set(), defaultdict(int)
    for row in rows:
        row["text"] = _clean(row["text"])
        key = " ".join(re.findall(r"\w+", row["text"].lower()))
        if not key or key in seen or len(row["text"]) > 1000:
            continue
        split = row.pop("split")
        group = (split, row["source"], row.get("label") or row.get("tone"))
        if row["source"] == "bitext" and used[group] >= LIMITS[split] or row["source"] == "toxic" and used[group] >= TOXIC_LIMIT[split]:
            continue
        seen.add(key)
        used[group] += 1
        splits[split].append(row)
    return splits


def remove_lookalikes(splits: Dict[str, List[Row]], most: float = 0.8) -> None:
    """Public datasets repeat one sentence with small changes. A test sentence that was almost seen in training proves nothing."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=2)
    vectorizer.fit([row["text"].lower() for rows in splits.values() for row in rows])

    def vectors(rows: List[Row]):
        return vectorizer.transform([row["text"].lower() for row in rows])

    def closest(rows: List[Row], others: List[Row]):
        left, right = vectors(rows), vectors(others).T.tocsc()
        return [part for start in range(0, len(rows), 2000) for part in (left[start:start + 2000] @ right).max(axis=1).toarray().ravel()]

    for name, others in (("validation", ("test",)), ("train", ("test", "validation"))):
        rows = splits[name]
        score = closest(rows, [row for other in others for row in splits[other]])
        splits[name] = [row for row, value in zip(rows, score) if value < most]
        print(f"{name}: left out {len(rows) - len(splits[name])} messages that look like one in {' or '.join(others)}")
    # The same within the test set: fifty versions of one sentence would count fifty times.
    similarity = (vectors(splits["test"]) @ vectors(splits["test"]).T).tocsr()
    kept: List[int] = []
    for number in range(len(splits["test"])):
        line = similarity[number]
        if not set(line.indices[line.data >= most]) & set(kept):
            kept.append(number)
    print(f"test: left out {len(splits['test']) - len(kept)} messages that repeat another one")
    splits["test"] = [splits["test"][number] for number in kept]


PROMPT = """Rewrite each customer message the way a customer in Pakistan would type it on WhatsApp in Roman Urdu (Urdu in Latin letters).
Keep the meaning. Vary the style between messages: loose and inconsistent spelling (nahi/nhi, chahiye/chaiye, kya/kia), some short, some with English words mixed in, mostly without punctuation. Use Pakistani Urdu, not Hindi. Restaurants, meetings and car services may become a salon, clinic, tailor or shop.
Answer with a JSON array of strings only, one for each message, in the same order.

"""


async def translate(splits: Dict[str, List[Row]], folder: Path, pause: float) -> None:
    """Finished parts are kept in translations.json, so a run that was stopped goes on where it was."""
    from src.config import settings
    store = folder / "translations.json"
    done: Dict[str, str] = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    chooser = random.Random(SEED)
    chosen = {split: [row for intent in INTENT_NAMES
                      for row in _some(chooser, [r for r in splits[split] if r.get("intent") == intent and r["language"] == "english"], TRANSLATIONS[split])]
              for split in SPLITS}
    open_texts = [row["text"] for split in reversed(SPLITS) for row in chosen[split] if row["text"] not in done]
    chooser.shuffle(open_texts)
    if open_texts and not settings.GEMINI_API_KEY:
        raise SystemExit("--translate needs GEMINI_API_KEY")

    async def work(model: str, client: httpx.AsyncClient) -> None:
        failures = 0
        while open_texts and failures < 20:
            part = [open_texts.pop() for _ in range(min(40, len(open_texts)))]
            try:
                response = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                    json={"contents": [{"parts": [{"text": PROMPT + json.dumps(part, ensure_ascii=False)}]}],
                          "generationConfig": {"temperature": 1.0, "responseMimeType": "application/json"}})
                response.raise_for_status()
                texts = json.loads(response.json()["candidates"][0]["content"]["parts"][-1]["text"])
                if len(texts) != len(part) or not all(isinstance(text, str) and text.strip() for text in texts):
                    raise ValueError(f"{len(texts)} answers for {len(part)} messages")
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
                open_texts.extend(part)
                failures += 1
                print(f"{model}: {type(e).__name__} {str(e)[:60]}", flush=True)
                await asyncio.sleep(min(5 * failures, 30))
                continue
            failures = 0
            done.update(zip(part, (_clean(text) for text in texts)))
            store.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
            print(f"{len(open_texts)} messages left to translate ({model})", flush=True)
            await asyncio.sleep(pause)

    async with httpx.AsyncClient(timeout=45) as client:
        await asyncio.gather(*(work(model, client) for model in TRANSLATORS))
    if any(row["text"] not in done for rows in chosen.values() for row in rows):
        raise SystemExit("Gemini did not answer. Run this again later; finished parts are kept.")
    for split, rows in chosen.items():
        splits[split] += [{**row, "text": done[row["text"]], "source": f"{row['source']}_translated", "language": "roman_urdu"} for row in rows]


def _some(chooser: random.Random, rows: List[Row], number: int) -> List[Row]:
    return chooser.sample(rows, min(number, len(rows)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--translate", action="store_true")
    parser.add_argument("--pause", type=float, default=5.0, help="seconds between questions to Gemini")
    args = parser.parse_args()

    splits = limit(read(args.folder))
    remove_lookalikes(splits)
    if args.translate:
        asyncio.run(translate(splits, args.folder, args.pause))
        # Two messages can become the same one in translation.
        remove_lookalikes(splits)
    for split, rows in splits.items():
        random.Random(SEED).shuffle(rows)
        with io.open(args.folder / f"{split}.jsonl", "w", encoding="utf-8") as file:
            file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        counts = defaultdict(int)
        for row in rows:
            counts[row.get("intent") or "-"] += 1
            counts[f"tone {row.get('tone') or '-'}"] += 1
        print(split, len(rows), dict(sorted(counts.items())))


if __name__ == "__main__":
    main()
