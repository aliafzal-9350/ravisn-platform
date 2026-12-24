"""What the customer wants and how upset they are.

Asked in this order: the fine-tuned Qwen2.5-0.5B if Ollama serves one, our own
small model (intent_model), a hosted model when ours is not sure, and keyword
rules. `source` says which one answered. A clear request for a person always
wins, whatever the models say.
"""
import asyncio
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

import httpx

from src.config import settings
from src.services import intent_model, intent_prompt
from src.services.llm_factory import LLMFactory
from src.services.pii import Redactor

logger = logging.getLogger(__name__)

# Shared with apps/core (see scripts/sync-escalation-keywords.sh).
_KEYWORDS_PATH = Path(__file__).resolve().parents[1] / "data" / "escalation-keywords.json"
# Clear anger in the words themselves counts at least this much.
KEYWORD_FRUSTRATION = 0.95


def _patterns(name: str) -> List[re.Pattern]:
    fragments = json.loads(_KEYWORDS_PATH.read_text(encoding="utf-8"))[name]
    return [re.compile(rf"\b({fragment})\b", re.IGNORECASE) for fragment in fragments]


HUMAN_REQUEST = _patterns("human_request_patterns")
FRUSTRATION = _patterns("frustration_patterns")

# Checked in this order: a problem with an order often also names the product.
_KEYWORDS = (
    ("order_support", re.compile(r"\b(refund|return|exchange|wapis|wapsi|damaged|broken|toota|kharab|ghalat|wrong|track|tracking|parcel|deliver(ed|y) nahi|nahi (aaya|aya|mila|pohncha|pohncha)|(my|mera) order|order (kahan|kab|status|cancel))\b", re.I)),
    ("appointment_booking", re.compile(r"\b(appointment|booking|book|slot|schedule|reschedule|time (chahiye|lena|mil)|milna)\b", re.I)),
    ("product_sales", re.compile(r"\b(price|prices|cost|rate|qeemat|kimat|qimat|kitne|kitna|kitnay|buy|kharid\w*|lena hai|chahiye|chahye|chaiye|stock|available|size|sizes|colou?r|discount|sale|order)\b", re.I)),
)


@dataclass
class Classification:
    intent: str
    frustration: float
    source: str


def _by_keywords(text: str) -> Classification:
    for intent, pattern in _KEYWORDS:
        if pattern.search(text):
            return Classification(intent, 0.0, "rules:keywords")
    return Classification("faq_inquiry", 0.0, "rules:keywords")


async def _local(text: str) -> Classification | None:
    """The fine-tuned model. Any problem means "not available", never an error."""
    if not settings.INTENT_MODEL_URL:
        return None
    try:
        async with httpx.AsyncClient(timeout=settings.INTENT_MODEL_TIMEOUT) as client:
            response = await client.post(f"{settings.INTENT_MODEL_URL.rstrip('/')}/api/chat", json={
                "model": settings.INTENT_MODEL,
                # Masked like the messages it was trained on.
                "messages": intent_prompt.messages(Redactor().mask(text)),
                "format": "json",
                "stream": False,
                "keep_alive": -1,
                "options": {"temperature": 0, "num_predict": 40},
            })
            response.raise_for_status()
            parsed = intent_prompt.parse(response.json()["message"]["content"])
    except (httpx.HTTPError, ValueError, KeyError) as e:
        logger.warning(f"[IntentClassifier] Local model unavailable: {e!r}")
        return None
    return Classification(*parsed, source=f"local:{settings.INTENT_MODEL}") if parsed else None


async def _own(text: str) -> tuple[Classification, bool] | None:
    """Our own model, and whether it is sure enough to be the last word."""
    if not settings.INTENT_OWN_MODEL:
        return None
    # The first call loads the file; other conversations go on meanwhile.
    found = await asyncio.to_thread(intent_model.predict, Redactor().mask(text))
    return found and (Classification(found.intent, found.frustration, "own:intent-model"), found.confidence >= intent_model.MIN_CONFIDENCE)


async def _hosted(text: str) -> Classification | None:
    result = await LLMFactory.complete(intent_prompt.messages(text), temperature=0.0, max_tokens=60, timeout=6.0)
    parsed = intent_prompt.parse(result["content"]) if result else None
    return Classification(*parsed, source=result["model"]) if parsed else None


async def classify(text: str) -> Classification:
    text = text.strip()
    if not text:
        return Classification("faq_inquiry", 0.0, "rules:empty")
    if any(pattern.search(text) for pattern in HUMAN_REQUEST):
        upset = any(pattern.search(text) for pattern in FRUSTRATION)
        return Classification("human_escalation", KEYWORD_FRUSTRATION if upset else 0.0, "rules:asked_for_person")

    result = await _local(text)
    if result is None:
        own, sure = await _own(text) or (None, False)
        result = own if sure else await _hosted(text) or _by_keywords(text)
    if any(pattern.search(text) for pattern in FRUSTRATION):
        result.frustration = max(result.frustration, KEYWORD_FRUSTRATION)
    return result
