"""The classification task, word for word the same in training and in use.

The fine-tuned model has only ever seen this prompt: changing it here means
training again (see apps/agent/training/README.md).
"""
import json
from typing import Dict, List, Optional, Tuple

INTENTS = ("faq_inquiry", "product_sales", "order_support", "appointment_booking", "human_escalation")

SYSTEM_PROMPT = """You classify messages that customers send to a business in Pakistan. They write English, Roman Urdu or a mix, with loose spelling.

Intents:
- faq_inquiry: general questions (hours, location, delivery, policies), greetings and small talk
- product_sales: interest in buying: products, prices, stock, sizes, discounts, placing an order
- order_support: an order already placed: where it is, wrong or damaged item, exchange, refund, cancelling
- appointment_booking: booking, moving or asking about an appointment
- human_escalation: asks for a person, or is so upset that a person must take over

frustration: how upset the customer is, from 0.0 (calm) to 1.0 (furious).

Answer only with JSON: {"intent": "...", "frustration": 0.0}"""


def messages(text: str) -> List[Dict[str, str]]:
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}]


def answer(intent: str, frustration: float) -> str:
    return json.dumps({"intent": intent, "frustration": round(frustration, 2)})


def parse(raw: str) -> Optional[Tuple[str, float]]:
    """The intent and frustration in a model's answer, or None if it is not usable."""
    try:
        data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        intent, frustration = data["intent"], float(data["frustration"])
    except (ValueError, KeyError, TypeError):
        return None
    return (intent, frustration) if intent in INTENTS and 0.0 <= frustration <= 1.0 else None
