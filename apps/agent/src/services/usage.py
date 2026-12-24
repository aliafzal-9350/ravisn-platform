"""Tokens and estimated cost of all model calls made for one customer message."""
from contextvars import ContextVar
from typing import Any, Dict, List, Optional

# US dollars per million tokens (input, output): the providers' list prices in
# December 2026, for Gemini those from January 2027. A free tier costs nothing,
# so this is an estimate, not a bill.
PRICES = {
    "openai/gpt-oss-120b": (0.33, 0.71),
    "openai/gpt-oss-20b": (0.17, 0.36),
    "gemini-3.8-flash": (1.50, 7.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "grok-4.3": (1.25, 2.50),
    "gpt-6-luna": (0.10, 0.50),
}

_calls: ContextVar[Optional[List[Dict[str, Any]]]] = ContextVar("model_calls", default=None)


def start() -> None:
    _calls.set([])


def record(model: str, prompt_tokens: int, completion_tokens: int) -> None:
    calls = _calls.get()
    if calls is not None:
        calls.append({"model": model, "prompt": prompt_tokens, "completion": completion_tokens})


def summary() -> Dict[str, Any]:
    """The cost is None when a used model has no known price: better unknown than too low."""
    calls = _calls.get() or []
    cost = None
    if all(call["model"] in PRICES for call in calls):
        cost = round(sum((call["prompt"] * PRICES[call["model"]][0] + call["completion"] * PRICES[call["model"]][1]) / 1e6 for call in calls), 6)
    return {
        "model_calls": len(calls),
        "total_tokens": sum(call["prompt"] + call["completion"] for call in calls),
        "estimated_cost_usd": cost,
    }
