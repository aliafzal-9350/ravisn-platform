"""The team's own model for intent and tone, run inside this service.

One small file, no other server and no API key: about ten milliseconds on a
CPU. training/MODEL_CARD.md says what it was trained on and how well it does.
"""
import logging
import re
import threading
from pathlib import Path
from typing import NamedTuple, Optional

from src.services.intent_prompt import INTENTS

logger = logging.getLogger(__name__)

MODEL_FOLDER = Path(__file__).resolve().parents[1] / "data" / "intent-model"
TONES = ("calm", "unhappy", "abusive")
# An unhappy customer can still be helped by the AI; abuse means a person should look.
FRUSTRATION = (0.0, 0.5, 1.0)
MAX_TOKENS = 96
# Below this the model is guessing, and a larger model or the keyword rules decide.
MIN_CONFIDENCE = 0.6

_model = None
_failed = False
_lock = threading.Lock()


class Prediction(NamedTuple):
    intent: str
    confidence: float
    frustration: float


def normalise(text: str) -> str:
    """What the model gets to see, the same in training and in use."""
    text = re.sub(r"\[(PHONE|EMAIL|CNIC)_\d+\]", "12588", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def understands(text: str) -> bool:
    """It has only seen Latin letters. Urdu script goes to the hosted model."""
    letters = [letter for letter in text if letter.isalpha()]
    return bool(letters) and sum(ord(letter) < 0x250 for letter in letters) / len(letters) > 0.9


def _load():
    global _model, _failed
    with _lock:
        if _model is None and not _failed:
            try:
                import onnxruntime
                from tokenizers import Tokenizer
                options = onnxruntime.SessionOptions()
                options.intra_op_num_threads = 2
                tokenizer = Tokenizer.from_file(str(MODEL_FOLDER / "tokenizer.json"))
                tokenizer.enable_truncation(MAX_TOKENS)
                _model = onnxruntime.InferenceSession(str(MODEL_FOLDER / "model.onnx"), options, providers=["CPUExecutionProvider"]), tokenizer
            except Exception as e:
                _failed = True
                logger.warning(f"[IntentModel] Not available, other classifiers are used: {e!r}")
    return _model


def predict(text: str) -> Optional[Prediction]:
    """None when the file is missing or the text is not in Latin letters."""
    import numpy as np
    if not understands(text) or (loaded := _load()) is None:
        return None
    session, tokenizer = loaded
    ids = np.array([tokenizer.encode(normalise(text)).ids], dtype=np.int64)
    scores = session.run(["intent", "tone"], {"input_ids": ids, "attention_mask": np.ones_like(ids)})
    intent, tone = (np.exp(s[0] - s[0].max()) / np.exp(s[0] - s[0].max()).sum() for s in scores)
    best = int(intent.argmax())
    return Prediction(INTENTS[best], round(float(intent[best]), 3), round(float(tone @ np.array(FRUSTRATION)), 3))
