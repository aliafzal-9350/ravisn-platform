import time
import logging
import httpx
from typing import Dict, Any, List, Optional
from src.config import settings

logger = logging.getLogger(__name__)


class LLMFactory:
    """Enterprise Multi-AI Provider Priority Cascade:
    1. Primary Engine: Groq (llama-3.3-70b-versatile)
    2. Secondary Engine: Google Gemini (gemini-2.5-flash)
    3. Tertiary Engine: xAI Grok (grok-3-mini)
    4. Quaternary Engine: OpenAI (gpt-4o-mini / gpt-4o)
    """

    @staticmethod
    def chat_messages(system_prompt: str, user_query: str, history: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
        """OpenAI-style messages: instructions, earlier turns, then the new message."""
        return [
            {"role": "system", "content": system_prompt},
            *[{"role": turn["role"], "content": turn["content"]} for turn in (history or [])],
            {"role": "user", "content": user_query},
        ]

    @staticmethod
    def gemini_contents(system_prompt: str, user_query: str, history: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, Any]]:
        """Gemini contents: earlier turns ("model" for replies), then the new message."""
        contents = [
            {"role": "model" if turn["role"] == "assistant" else "user", "parts": [{"text": turn["content"]}]}
            for turn in (history or [])
        ]
        contents.append({"role": "user", "parts": [{"text": f"System Context:\n{system_prompt}\n\nUser Query:\n{user_query}"}]})
        return contents

    @staticmethod
    async def chat_with_tools(messages: List[Dict[str, Any]], tools: List[Dict[str, Any]], temperature: float = 0.2) -> Optional[Dict[str, Any]]:
        """A reply or one tool call, from the first provider that answers.

        All four providers speak OpenAI's chat format. Models sometimes write a
        malformed tool call, which the provider rejects, so the cascade runs
        twice. Returns None when nobody answered; there is no canned reply here.
        """
        from openai import AsyncOpenAI

        providers = [
            ("groq", settings.GROQ_API_KEY, settings.GROQ_CHAT_MODEL, "https://api.groq.com/openai/v1"),
            ("gemini", settings.GEMINI_API_KEY, settings.GEMINI_CHAT_MODEL, "https://generativelanguage.googleapis.com/v1beta/openai/"),
            ("xai", settings.XAI_API_KEY, settings.XAI_CHAT_MODEL, "https://api.x.ai/v1"),
            ("openai", settings.OPENAI_API_KEY, settings.OPENAI_CHAT_MODEL, None),
        ]
        for name, api_key, model, base_url in [p for p in providers if p[1]] * 2:
            try:
                client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=20.0, max_retries=0)
                resp = await client.chat.completions.create(
                    model=model, messages=messages, tools=tools, tool_choice="auto", temperature=temperature, max_tokens=800,
                )
                message = resp.choices[0].message
                content = (message.content or "").strip()
                calls = message.tool_calls or []
                if not content and not calls:
                    raise ValueError("empty answer")
                return {
                    "content": content,
                    # One step at a time: a second call would act on details the first may change.
                    "tool_call": {
                        "id": calls[0].id, "name": calls[0].function.name, "arguments": calls[0].function.arguments,
                    } if calls else None,
                    "model": f"{name}:{model}",
                    "prompt_tokens": resp.usage.prompt_tokens if resp.usage else 0,
                    "completion_tokens": resp.usage.completion_tokens if resp.usage else 0,
                }
            except Exception as e:
                logger.warning(f"[LLMFactory] {name} did not answer with tools: {e}")

        return None

    @classmethod
    async def generate_response(
        cls,
        system_prompt: str,
        user_query: str,
        temperature: float = 0.3,
        max_tokens: int = 800,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Reply to `user_query`, given the conversation so far (`history`, oldest first)."""
        start_time = time.time()
        messages = cls.chat_messages(system_prompt, user_query, history)

        # 1. Primary Engine: Groq
        if settings.GROQ_API_KEY:
            try:
                from groq import AsyncGroq
                client = AsyncGroq(api_key=settings.GROQ_API_KEY)
                model_name = settings.GROQ_CHAT_MODEL

                resp = await client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )

                latency_ms = int((time.time() - start_time) * 1000)
                content = resp.choices[0].message.content.strip()
                prompt_tokens = resp.usage.prompt_tokens if resp.usage else len(system_prompt + user_query) // 4
                completion_tokens = resp.usage.completion_tokens if resp.usage else len(content) // 4

                logger.info(f"[LLMFactory] Primary (Groq {model_name}) succeeded in {latency_ms}ms ({completion_tokens} tokens)")
                return {
                    "content": content,
                    "model": f"groq:{model_name}",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "latency_ms": latency_ms,
                    "confidence_score": None
                }
            except Exception as e:
                logger.warning(f"[LLMFactory] Groq failed: {e}. Cascading to Gemini...")

        # 2. Secondary Engine: Google Gemini
        if settings.GEMINI_API_KEY:
            try:
                model_name = settings.GEMINI_CHAT_MODEL
                # The key travels in a header, never in the URL: request URLs are logged.
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                payload = {
                    "contents": cls.gemini_contents(system_prompt, user_query, history),
                    "generationConfig": {
                        "temperature": temperature,
                        "maxOutputTokens": max_tokens
                    }
                }
                async with httpx.AsyncClient(timeout=12.0) as http_client:
                    resp = await http_client.post(url, json=payload, headers={"x-goog-api-key": settings.GEMINI_API_KEY})
                    if resp.status_code == 200:
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            content = candidates[0]["content"]["parts"][0]["text"].strip()
                            latency_ms = int((time.time() - start_time) * 1000)
                            prompt_tokens = data.get("usageMetadata", {}).get("promptTokenCount", 0)
                            completion_tokens = data.get("usageMetadata", {}).get("candidatesTokenCount", 0)

                            logger.info(f"[LLMFactory] Secondary (Gemini {model_name}) succeeded in {latency_ms}ms")
                            return {
                                "content": content,
                                "model": f"gemini:{model_name}",
                                "prompt_tokens": prompt_tokens,
                                "completion_tokens": completion_tokens,
                                "latency_ms": latency_ms,
                                "confidence_score": None
                            }
            except Exception as e:
                logger.warning(f"[LLMFactory] Gemini failed: {e}. Cascading to xAI Grok...")

        # 3. Tertiary Engine: xAI Grok
        if settings.XAI_API_KEY:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=settings.XAI_API_KEY, base_url="https://api.x.ai/v1")
                model_name = settings.XAI_CHAT_MODEL

                resp = await client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )

                latency_ms = int((time.time() - start_time) * 1000)
                content = resp.choices[0].message.content.strip()
                prompt_tokens = resp.usage.prompt_tokens if resp.usage else len(system_prompt + user_query) // 4
                completion_tokens = resp.usage.completion_tokens if resp.usage else len(content) // 4

                logger.info(f"[LLMFactory] Tertiary (xAI {model_name}) succeeded in {latency_ms}ms")
                return {
                    "content": content,
                    "model": f"xai:{model_name}",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "latency_ms": latency_ms,
                    "confidence_score": None
                }
            except Exception as e:
                logger.warning(f"[LLMFactory] xAI Grok failed: {e}. Cascading to OpenAI...")

        # 4. Quaternary Engine: OpenAI
        if settings.OPENAI_API_KEY:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                model_name = settings.OPENAI_CHAT_MODEL

                resp = await client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )

                latency_ms = int((time.time() - start_time) * 1000)
                content = resp.choices[0].message.content.strip()
                prompt_tokens = resp.usage.prompt_tokens if resp.usage else len(system_prompt + user_query) // 4
                completion_tokens = resp.usage.completion_tokens if resp.usage else len(content) // 4

                logger.info(f"[LLMFactory] Quaternary (OpenAI {model_name}) succeeded in {latency_ms}ms")
                return {
                    "content": content,
                    "model": f"openai:{model_name}",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "latency_ms": latency_ms,
                    "confidence_score": None
                }
            except Exception as e:
                logger.error(f"[LLMFactory] OpenAI failed: {e}")

        # 5. Deterministic Fallback Generation (Offline / Mock / Sandbox Mode)
        latency_ms = int((time.time() - start_time) * 1000)
        fallback_reply = (
            "Thank you for contacting us! We have received your inquiry and our support team "
            "will assist you shortly."
        )
        return {
            "content": fallback_reply,
            "model": "fallback:rules_engine",
            "prompt_tokens": len(system_prompt + user_query) // 4,
            "completion_tokens": len(fallback_reply) // 4,
            "latency_ms": latency_ms,
            "confidence_score": None
        }
