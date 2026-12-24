import asyncio
import time
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

import httpx

from src.config import settings
from src.services import usage
from src.services.pii import Redactor

logger = logging.getLogger(__name__)

# Newer models think before they answer, and that counts as output: without
# room for it, a short limit gives an empty answer.
THINKING_TOKENS = 1024
# Google's own value for a tool call that another model made (it refuses calls without a signature).
FOREIGN_CALL = {"google": {"thought_signature": "skip_thought_signature_validator"}}

# A model that is overloaded, too slow or out of quota is asked last for this long,
# so that not every customer waits for it to fail again.
REST_SECONDS = 300.0
_resting: Dict[str, float] = {}
_Choice = TypeVar("_Choice")


def note_failure(model: str, error: Exception) -> None:
    """Let a model rest if it was unavailable. A refused request says nothing about the next one."""
    from openai import APIConnectionError

    status = getattr(getattr(error, "response", None), "status_code", None) or 0
    unreachable = isinstance(error, (APIConnectionError, httpx.TransportError, asyncio.TimeoutError))
    if status == 429 or status >= 500 or unreachable:
        _resting[model] = time.monotonic() + REST_SECONDS


def rested_first(choices: List[_Choice], model_of: Callable[[_Choice], str]) -> List[_Choice]:
    """The same choices in the same order, with resting models at the end."""
    now = time.monotonic()
    return sorted(choices, key=lambda choice: _resting.get(model_of(choice), 0.0) > now)


def gemini_models() -> List[str]:
    """The Gemini models to ask, in order."""
    return list(dict.fromkeys(filter(None, (settings.GEMINI_CHAT_MODEL, settings.GEMINI_FALLBACK_MODEL))))


def _options(provider: str, model: str, temperature: float, max_tokens: int) -> Dict[str, Any]:
    """What each provider calls the limits, and as little thinking as the model allows."""
    limit = "max_tokens" if provider == "gemini" else "max_completion_tokens"
    options: Dict[str, Any] = {"temperature": temperature, limit: max_tokens}
    if model.startswith(("openai/gpt-oss", "gemini-3")):
        options.update({"reasoning_effort": "low", limit: max_tokens + THINKING_TOKENS})
    elif model.startswith(("gpt-6", "grok-4.3")):
        # OpenAI allows tools and a temperature in this API only without thinking.
        options["reasoning_effort"] = "none"
    return options


def _tool_calls_for(provider: str, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gemini needs the signature of each earlier call; the others do not know that field."""
    prepared = []
    for message in messages:
        if message.get("tool_calls"):
            message = {**message, "tool_calls": [
                {**{key: value for key, value in call.items() if key != "extra_content"},
                 **({"extra_content": call.get("extra_content") or FOREIGN_CALL} if provider == "gemini" else {})}
                for call in message["tool_calls"]
            ]}
        prepared.append(message)
    return prepared


class LLMFactory:
    """Hosted chat models, asked in order: Groq, Gemini (two models), xAI, OpenAI."""

    @staticmethod
    def chat_messages(system_prompt: str, user_query: str, history: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
        """OpenAI-style messages: instructions, earlier turns, then the new message."""
        return [
            {"role": "system", "content": system_prompt},
            *[{"role": turn["role"], "content": turn["content"]} for turn in (history or [])],
            {"role": "user", "content": user_query},
        ]

    @staticmethod
    def _providers() -> List[Tuple[str, str, str, Optional[str]]]:
        """Configured providers in order. All speak OpenAI's chat format."""
        google = "https://generativelanguage.googleapis.com/v1beta/openai/"
        providers = [
            ("groq", settings.GROQ_API_KEY, settings.GROQ_CHAT_MODEL, "https://api.groq.com/openai/v1"),
            *[("gemini", settings.GEMINI_API_KEY, model, google) for model in gemini_models()],
            ("xai", settings.XAI_API_KEY, settings.XAI_CHAT_MODEL, "https://api.x.ai/v1"),
            ("openai", settings.OPENAI_API_KEY, settings.OPENAI_CHAT_MODEL, None),
        ]
        return [p for p in providers if p[1]]

    @classmethod
    async def complete(
        cls,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.2,
        max_tokens: int = 800,
        timeout: float = 15.0,
        rounds: int = 1,
    ) -> Optional[Dict[str, Any]]:
        """An answer (or one tool call) from the first provider that gives one, else None.

        Phone numbers, e-mail addresses and CNICs are masked on the way out and
        restored in the answer.
        """
        from openai import AsyncOpenAI

        redactor = Redactor()
        masked = redactor.mask(messages)
        extra = {"tools": tools, "tool_choice": "auto"} if tools else {}
        start = time.perf_counter()

        for name, api_key, model, base_url in rested_first(cls._providers(), lambda provider: provider[2]) * rounds:
            try:
                client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=0)
                resp = await client.chat.completions.create(
                    model=model, messages=_tool_calls_for(name, masked), **_options(name, model, temperature, max_tokens), **extra,
                )
                message = resp.choices[0].message
                content = redactor.unmask((message.content or "").strip())
                calls = getattr(message, "tool_calls", None) or []
                if not content and not calls:
                    raise ValueError("empty answer")
                prompt_tokens = resp.usage.prompt_tokens if resp.usage else 0
                completion_tokens = resp.usage.completion_tokens if resp.usage else 0
                usage.record(model, prompt_tokens, completion_tokens)
                return {
                    "content": content,
                    # One step at a time: a second call would act on details the first may change.
                    "tool_call": {
                        "id": calls[0].id, "name": calls[0].function.name,
                        "arguments": redactor.unmask(calls[0].function.arguments or ""),
                        "extra_content": getattr(calls[0], "extra_content", None),
                    } if calls else None,
                    "model": f"{name}:{model}",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "latency_ms": int((time.perf_counter() - start) * 1000),
                }
            except Exception as e:
                note_failure(model, e)
                logger.warning(f"[LLMFactory] {name}:{model} did not answer: {e}")

        return None

    @classmethod
    async def chat_with_tools(cls, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]], temperature: float = 0.2) -> Optional[Dict[str, Any]]:
        """Models sometimes write a malformed tool call, which the provider rejects, so the cascade runs twice."""
        return await cls.complete(messages, tools, temperature, rounds=2)

    @classmethod
    async def generate_response(
        cls,
        system_prompt: str,
        user_query: str,
        temperature: float = 0.3,
        max_tokens: int = 800,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Reply to `user_query`, given the conversation so far (`history`, oldest first).

        None when no provider answered: the caller hands over to a person.
        """
        return await cls.complete(cls.chat_messages(system_prompt, user_query, history), temperature=temperature, max_tokens=max_tokens)
