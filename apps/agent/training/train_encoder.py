"""Trains the intent and tone model that the platform runs itself.

    python -m training.train_encoder training/public --output training/output/encoder

Starts from intfloat/multilingual-e5-small (MIT), which has seen text in many
languages, and teaches it two questions at once: what does the customer want,
and how do they say it. A computer without a GPU is enough (under an hour on
four cores). The result is one small file for ONNX Runtime.
"""
import argparse
import json
import math
import random
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import httpx
import numpy as np
import torch
from tokenizers import Tokenizer
from torch import nn
from transformers import BertConfig, BertModel

from src.services.intent_model import MAX_TOKENS, TONES, normalise
from src.services.intent_prompt import INTENTS
from training.dataset import read_jsonl

BASE = "https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3"
# Which tones a label allows. "negative" does not say whether it was also abusive.
ALLOWED = {"calm": ["calm"], "negative": ["unhappy", "abusive"], "abusive": ["abusive"], "not_abusive": ["calm", "unhappy"]}


def allowed_tones(row: Dict[str, Any]) -> List[str]:
    """Messages with an intent are ordinary requests and complaints: unhappy at most. Without this the
    model takes every complaint for abuse, because only the abusive messages have an exact label."""
    if row.get("intent"):
        return {"calm": ["calm"], "negative": ["unhappy"]}.get(row.get("tone"), ["calm", "unhappy"])
    return ALLOWED.get(row.get("tone"), [])


def small_tokenizer(folder: Path, texts: List[str]) -> tuple[Tokenizer, List[int]]:
    """Keeps the pieces for text in Latin letters: 250,000 pieces would make the file four times as large."""
    data = json.loads((folder / "tokenizer.json").read_text(encoding="utf-8"))
    full = Tokenizer.from_str(json.dumps(data))
    used = Counter(number for encoding in full.encode_batch(texts) for number in encoding.ids)
    kept = [number for number, (piece, _) in enumerate(data["model"]["vocab"])
            if number < 4 or used[number] >= 2 or (len(piece) <= 5 and all(ord(letter) < 128 or letter == "▁" for letter in piece))]
    kept = [number for number in kept if data["model"]["vocab"][number][0] != "<mask>"]
    data["model"]["vocab"] = [data["model"]["vocab"][number] for number in kept]
    data["added_tokens"] = [token for token in data["added_tokens"] if token["content"] != "<mask>"]
    return Tokenizer.from_str(json.dumps(data)), kept


class Model(nn.Module):
    def __init__(self, encoder: BertModel):
        super().__init__()
        self.encoder = encoder
        self.dropout = nn.Dropout(0.1)
        self.intent = nn.Linear(encoder.config.hidden_size, len(INTENTS))
        self.tone = nn.Linear(encoder.config.hidden_size, len(TONES))

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor):
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
        pooled = self.dropout((hidden * mask).sum(1) / mask.sum(1))
        return self.intent(pooled), self.tone(pooled)


def pretrained(cache: Path, texts: List[str]) -> tuple[Model, Tokenizer]:
    from safetensors.torch import load_file
    cache.mkdir(parents=True, exist_ok=True)
    for name in ("config.json", "tokenizer.json", "model.safetensors"):
        if not (cache / name).exists():
            with httpx.stream("GET", f"{BASE}/{name}", follow_redirects=True, timeout=300) as response:
                response.raise_for_status()
                with open(cache / name, "wb") as file:
                    for part in response.iter_bytes():
                        file.write(part)
    tokenizer, kept = small_tokenizer(cache, texts)
    weights = {name.removeprefix("bert."): value for name, value in load_file(cache / "model.safetensors").items()}
    weights["embeddings.word_embeddings.weight"] = weights["embeddings.word_embeddings.weight"][kept].clone()
    config = BertConfig(**{**json.loads((cache / "config.json").read_text()), "vocab_size": len(kept)})
    # Token 1 is the padding here; it is masked everywhere, so the encoder never uses it.
    encoder = BertModel(config, add_pooling_layer=False)
    missing = encoder.load_state_dict(weights, strict=False).missing_keys
    if missing:
        raise SystemExit(f"The pretrained model does not fit: {missing[:5]}")
    print(f"Vocabulary: {len(kept)} pieces")
    return Model(encoder), tokenizer


def batches(rows: List[Dict[str, Any]], size: int, shuffle: random.Random | None):
    """Messages of similar length together, so that little time goes into padding."""
    order = list(range(len(rows)))
    if shuffle:
        shuffle.shuffle(order)
    groups = []
    for start in range(0, len(order), size * 50):
        part = sorted(order[start:start + size * 50], key=lambda number: len(rows[number]["ids"]))
        groups += [part[position:position + size] for position in range(0, len(part), size)]
    if shuffle:
        shuffle.shuffle(groups)
    for group in groups:
        chosen = [rows[number] for number in group]
        longest = max(len(row["ids"]) for row in chosen)
        ids = torch.tensor([row["ids"] + [1] * (longest - len(row["ids"])) for row in chosen])
        yield group, ids, (ids != 1).long(), torch.tensor([row["intent_id"] for row in chosen]), torch.tensor([row["allowed"] for row in chosen], dtype=torch.bool)


def loss_of(intent_scores, tone_scores, intents, allowed, weights):
    has_intent, has_tone = intents >= 0, allowed.any(1)
    loss = intent_scores.sum() * 0
    if has_intent.any():
        # Divided by the size of the whole batch, so that a rare label does not count more in a small group.
        loss = loss + nn.functional.cross_entropy(intent_scores[has_intent], intents[has_intent], weight=weights, reduction="sum", label_smoothing=0.05) / len(intents)
    if has_tone.any():
        chances = tone_scores[has_tone].log_softmax(-1).masked_fill(~allowed[has_tone], -math.inf)
        loss = loss - chances.logsumexp(-1).sum() / len(intents)
    return loss


@torch.no_grad()
def predict(model: Model, rows: List[Dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    model.eval()
    intents, tones = np.zeros((len(rows), len(INTENTS))), np.zeros((len(rows), len(TONES)))
    for group, ids, mask, *_ in batches(rows, 64, None):
        intent, tone = model(ids, mask)
        intents[group], tones[group] = intent.softmax(-1).numpy(), tone.softmax(-1).numpy()
    return intents, tones


def score(model: Model, rows: List[Dict[str, Any]]) -> Dict[str, float]:
    from training.metrics import macro_f1
    intents, tones = predict(model, rows)
    known = [n for n, row in enumerate(rows) if row["intent_id"] >= 0]
    result = {"intent_macro_f1": macro_f1([INTENTS[rows[n]["intent_id"]] for n in known], [INTENTS[intents[n].argmax()] for n in known], INTENTS)["macro"]}
    toned = [n for n, row in enumerate(rows) if any(row["allowed"])]
    # Right when the model's most likely tone is one that the label allows.
    result["tone_accuracy"] = float(np.mean([rows[n]["allowed"][tones[n].argmax()] for n in toned]))
    return result


def export(model: Model, tokenizer: Tokenizer, output: Path) -> None:
    from onnxruntime.quantization import QuantType, quantize_dynamic
    model.eval()
    ids = torch.tensor([[0, 5, 6, 2], [0, 7, 2, 1]])
    torch.onnx.export(model, (ids, (ids != 1).long()), str(output / "full.onnx"), input_names=["input_ids", "attention_mask"],
                      output_names=["intent", "tone"], dynamic_axes={"input_ids": {0: "batch", 1: "length"}, "attention_mask": {0: "batch", 1: "length"}},
                      opset_version=17, dynamo=False)
    quantize_dynamic(output / "full.onnx", output / "model.onnx", weight_type=QuantType.QInt8, per_channel=True)
    (output / "full.onnx").unlink()
    tokenizer.save(str(output / "tokenizer.json"), pretty=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, default=Path("training/output/encoder"))
    parser.add_argument("--base", type=Path, default=Path("training/output/e5-small"))
    parser.add_argument("--start", type=Path, help="best.pt of an earlier training on the same messages, to go on from")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--learning-rate", type=float, default=5e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--tone-share", type=float, default=1.0, help="share of the messages without an intent to use")
    parser.add_argument("--steps", type=int, default=0, help="stop early, to try the program out")
    args = parser.parse_args()
    random.seed(args.seed), np.random.seed(args.seed), torch.manual_seed(args.seed)
    args.output.mkdir(parents=True, exist_ok=True)

    # The test set is not read here.
    splits = {split: read_jsonl(args.folder / f"{split}.jsonl") for split in ("train", "validation")}
    vocabulary = [normalise(row["text"]) for row in splits["train"]]
    for split, rows in splits.items():
        if (extra := args.folder / f"everyday-{split}.jsonl").exists():
            rows += read_jsonl(extra)
    # Messages that only have a tone are by far the most; a part of them is enough to keep what was learned.
    splits["train"] = [row for row in splits["train"] if row.get("intent") or random.random() < args.tone_share]
    model, tokenizer = pretrained(args.base, vocabulary)
    if args.start:
        model.load_state_dict(torch.load(args.start))
    tokenizer.enable_truncation(MAX_TOKENS)
    for rows in splits.values():
        for row, encoding in zip(rows, tokenizer.encode_batch([normalise(row["text"]) for row in rows])):
            row["ids"] = encoding.ids
            row["intent_id"] = INTENTS.index(row["intent"]) if row.get("intent") else -1
            row["allowed"] = [tone in allowed_tones(row) for tone in TONES]
    print({split: len(rows) for split, rows in splits.items()})

    counts = Counter(row["intent"] for row in splits["train"] if row.get("intent"))
    weights = torch.tensor([(sum(counts.values()) / len(INTENTS) / counts[intent]) ** 0.5 for intent in INTENTS])
    optimiser = torch.optim.AdamW([
        {"params": model.encoder.parameters(), "lr": args.learning_rate},
        {"params": [*model.intent.parameters(), *model.tone.parameters()], "lr": args.learning_rate * 10}], weight_decay=0.01)
    total = args.epochs * math.ceil(len(splits["train"]) / args.batch_size)
    plan = torch.optim.lr_scheduler.LambdaLR(optimiser, lambda step: min((step + 1) / (0.1 * total), (total - step) / (0.9 * total)))

    best, step, start, history = -1.0, 0, time.time(), []
    for epoch in range(1, args.epochs + 1):
        model.train()
        for _, ids, mask, intents, allowed in batches(splits["train"], args.batch_size, random.Random(args.seed + epoch)):
            loss = loss_of(*model(ids, mask), intents, allowed, weights)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step(), plan.step(), optimiser.zero_grad()
            step += 1
            if step % 100 == 0:
                print(f"step {step} of {total}, loss {loss.item():.3f}, {time.time() - start:.0f} s", flush=True)
            if step == args.steps:
                break
        result = {"epoch": epoch, **score(model, splits["validation"])}
        history.append(result)
        print(json.dumps(result), flush=True)
        # Validation chooses the epoch; both questions count the same.
        if (value := result["intent_macro_f1"] + result["tone_accuracy"]) > best:
            best = value
            torch.save(model.state_dict(), args.output / "best.pt")
        if args.steps:
            break

    model.load_state_dict(torch.load(args.output / "best.pt"))
    export(model, tokenizer, args.output)
    (args.output / "training.json").write_text(json.dumps({
        "base": BASE, "start": args.start and str(args.start), "seed": args.seed, "epochs": args.epochs, "batch_size": args.batch_size, "learning_rate": args.learning_rate, "tone_share": args.tone_share,
        "messages": {split: len(rows) for split, rows in splits.items()}, "validation": history, "minutes": round((time.time() - start) / 60, 1)}, indent=2) + "\n")
    print(f"Saved in {args.output}: {(args.output / 'model.onnx').stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
