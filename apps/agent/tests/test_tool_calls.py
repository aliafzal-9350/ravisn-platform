"""Asking the model providers for a reply or one tool call."""
import types

import pytest

from src.config import settings
from src.services.llm_factory import LLMFactory


def completion(content=None, calls=()):
    tool_calls = [types.SimpleNamespace(id=f"c{i}", function=types.SimpleNamespace(name=n, arguments=a)) for i, (n, a) in enumerate(calls)]
    message = types.SimpleNamespace(content=content, tool_calls=tool_calls or None)
    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)], usage=None)


@pytest.fixture
def providers(monkeypatch):
    """Scripted answers per provider base URL; records who was asked."""
    asked, answers = [], {}

    class FakeClient:
        def __init__(self, api_key, base_url=None, **_kwargs):
            self.name = "openai" if base_url is None else next(n for n in ("groq", "generativelanguage", "x.ai") if n in base_url)
            self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

        async def create(self, **kwargs):
            asked.append(self.name)
            answer = answers[self.name].pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    import openai
    monkeypatch.setattr(openai, "AsyncOpenAI", FakeClient)
    for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.setattr(settings, key, None)
    return asked, answers


async def test_returns_only_the_first_tool_call(providers, monkeypatch):
    _asked, answers = providers
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    answers["groq"] = [completion(calls=[("propose_order", "{}"), ("book_consultation_slot", "{}")])]

    result = await LLMFactory.chat_with_tools([], [])

    assert result["tool_call"] == {"id": "c0", "name": "propose_order", "arguments": "{}", "extra_content": None}


async def test_the_next_provider_is_asked_when_one_fails(providers, monkeypatch):
    asked, answers = providers
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "k")
    answers.update(groq=[RuntimeError("tool_use_failed")], generativelanguage=[completion("salam")])

    result = await LLMFactory.chat_with_tools([], [])

    assert result["content"] == "salam" and result["tool_call"] is None
    assert asked == ["groq", "generativelanguage"]


async def test_a_single_provider_gets_a_second_try_and_then_nothing(providers, monkeypatch):
    asked, answers = providers
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    answers["groq"] = [RuntimeError("tool_use_failed"), completion("  ")]

    assert await LLMFactory.chat_with_tools([], []) is None
    assert asked == ["groq", "groq"]


async def test_no_provider_configured_means_no_answer(providers):
    assert await LLMFactory.chat_with_tools([], []) is None


async def test_contact_details_never_reach_a_provider_but_the_answer_has_them(providers, monkeypatch):
    _asked, answers = providers
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    sent = []

    class Spy(list):
        def pop(self, _index):
            return completion("We will call [PHONE_1].")

    answers["groq"] = Spy()
    import openai
    original = openai.AsyncOpenAI.create

    async def create(self, **kwargs):
        sent.append(str(kwargs["messages"]))
        return await original(self, **kwargs)

    monkeypatch.setattr(openai.AsyncOpenAI, "create", create)
    result = await LLMFactory.generate_response("Be helpful.", "Call me on 0300 1234567")

    assert "1234567" not in sent[0] and result["content"] == "We will call 0300 1234567."
