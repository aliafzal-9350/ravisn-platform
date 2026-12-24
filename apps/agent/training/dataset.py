"""Reads the team's labelled messages and refuses a dataset that would give a false result.

    python -m training.dataset training/data

The folder holds train.jsonl, validation.jsonl and test.jsonl (README.md has the format).
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from src.services.intent_prompt import INTENTS
from src.services.pii import Redactor
from training.metrics import cohens_kappa

SPLITS = ("train", "validation", "test")
LANGUAGES = ("roman_urdu", "mixed", "english")
MIN_TEST_MESSAGES = 300
MIN_KAPPA = 0.75


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError as e:
                raise SystemExit(f"{path}:{number}: not valid JSON ({e})")
    return rows


def _row_problems(row: Dict[str, Any], split: str) -> List[str]:
    problems = []
    text = row.get("text")
    if not isinstance(text, str) or not text.strip():
        return ["text is missing"]
    if Redactor().mask(text) != text:
        problems.append("contains a phone number, e-mail address or CNIC")
    if not row.get("conversation_id"):
        problems.append("conversation_id is missing")
    if row.get("intent") not in INTENTS:
        problems.append(f"unknown intent {row.get('intent')!r}")
    frustration = row.get("frustration")
    if isinstance(frustration, bool) or not isinstance(frustration, (int, float)) or not 0 <= frustration <= 1:
        problems.append("frustration must be a number from 0 to 1")
    if not isinstance(row.get("needs_person"), bool):
        problems.append("needs_person must be true or false")
    if row.get("language") not in LANGUAGES:
        problems.append(f"unknown language {row.get('language')!r}")
    if split != "train" and row.get("synthetic"):
        problems.append("synthetic messages are only allowed in train")
    if split == "test":
        labels = row.get("labels")
        if not (isinstance(labels, list) and len(labels) == 2
                and all(isinstance(l, dict) and l.get("intent") in INTENTS and isinstance(l.get("needs_person"), bool) for l in labels)):
            problems.append("needs the labels of two annotators")
    return problems


def _key(text: str) -> str:
    """Two messages with the same key count as the same message."""
    return " ".join(re.findall(r"\w+", text.lower())) or text.strip()


def check(splits: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """`errors` make every result worthless; `warnings` are targets that are not reached yet."""
    errors, warnings = [], []
    for split, rows in splits.items():
        for number, row in enumerate(rows, start=1):
            errors += [f"{split} message {number}: {problem}" for problem in _row_problems(row, split)]

    where: Dict[tuple, set] = {}
    for split, rows in splits.items():
        for row in rows:
            if row.get("conversation_id"):
                where.setdefault(("conversation", str(row["conversation_id"])), set()).add(split)
            if isinstance(row.get("text"), str):
                where.setdefault(("message", _key(row["text"])), set()).add(split)
    for (kind, value), found in where.items():
        if len(found) > 1:
            errors.append(f"the same {kind} is in {' and '.join(sorted(found))}: {value[:60]!r}")

    kappa = {}
    test = splits.get("test", [])
    if not errors and test:
        for label in ("intent", "needs_person"):
            kappa[label] = round(cohens_kappa(*([row["labels"][i][label] for row in test] for i in (0, 1))), 3)
            if kappa[label] < MIN_KAPPA:
                warnings.append(f"Cohen's kappa for {label} is {kappa[label]} (target {MIN_KAPPA})")
    if len(test) < MIN_TEST_MESSAGES:
        warnings.append(f"the test set has {len(test)} messages (target {MIN_TEST_MESSAGES})")
    for split, rows in splits.items():
        missing = set(INTENTS) - {row.get("intent") for row in rows}
        if missing:
            warnings.append(f"{split} has no example of {', '.join(sorted(missing))}")

    return {
        "errors": errors, "warnings": warnings, "kappa": kappa,
        "counts": {split: {"messages": len(rows), **{f: dict(Counter(str(r.get(f)) for r in rows)) for f in ("intent", "language")}}
                   for split, rows in splits.items()},
    }


def load(folder: Path) -> Dict[str, List[Dict[str, Any]]]:
    """All splits, or stop with the reasons why they cannot be used."""
    missing = [split for split in SPLITS if not (folder / f"{split}.jsonl").is_file()]
    if missing:
        raise SystemExit(f"Not found in {folder}: {', '.join(f'{s}.jsonl' for s in missing)}. See training/README.md.")
    splits = {split: read_jsonl(folder / f"{split}.jsonl") for split in SPLITS}
    report = check(splits)
    for warning in report["warnings"]:
        print(f"Warning: {warning}", file=sys.stderr)
    if report["errors"]:
        raise SystemExit("The dataset cannot be used:\n- " + "\n- ".join(report["errors"][:50]))
    return splits


def save_result(name: str, data_file: Path, result: Dict[str, Any], folder: Path) -> Path:
    """Stores a result with the exact data it was measured on, so it can be repeated."""
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    path = folder / f"{name}-{now:%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({
        "measured_at": now.isoformat(timespec="seconds"),
        "data_sha256": hashlib.sha256(data_file.read_bytes()).hexdigest(),
        **result,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {path}")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check the labelled messages")
    parser.add_argument("folder", type=Path)
    dataset = load(parser.parse_args().folder)
    print(json.dumps(check(dataset), indent=2, ensure_ascii=False))
