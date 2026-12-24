import time
import logging
from typing import Any, Dict, List, Optional, Tuple

from src.config import settings
from src.services.pii import Redactor

logger = logging.getLogger(__name__)


class LLMFactory:
    """Hosted chat models, asked in order: Groq, Gemini, xAI, OpenAI."""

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
        providers = [
            ("groq", settings.GROQ_API_KEY, settings.GROQ_CHAT_MODEL, "https://api.groq.com/openai/v1"),
            ("gemini", settings.GEMINI_API_KEY, settings.GEMINI_CHAT_MODEL, "https://generativelanguage.googleapis.com/v1beta/openai/"),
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

        for name, api_key, model, base_url in cls._providers() * rounds:
            try:
                client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=0)
                resp = await client.chat.completions.create(
                    model=model, messages=masked, temperature=temperature, max_tokens=max_tokens, **extra,
                )
                message = resp.choices[0].message
                content = redactor.unmask((message.content or "").strip())
                calls = getattr(message, "tool_calls", None) or []
                if not content and not calls:
                    raise ValueError("empty answer")
                return {
                    "content": content,
                    # One step at a time: a second call would act on details the first may change.
                    "tool_call": {
                        "id": calls[0].id, "name": calls[0].function.name,
                        "arguments": redactor.unmask(calls[0].function.arguments or ""),
                    } if calls else None,
                    "model": f"{name}:{model}",
                    "prompt_tokens": resp.usage.prompt_tokens if resp.usage else 0,
                    "completion_tokens": resp.usage.completion_tokens if resp.usage else 0,
                    "latency_ms": int((time.perf_counter() - start) * 1000),
                }
            except Exception as e:
                logger.warning(f"[LLMFactory] {name} did not answer: {e}")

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
