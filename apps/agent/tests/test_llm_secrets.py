"""API keys must never appear in request URLs: URLs are written to logs."""
import httpx
import openai
import pytest

from src.config import settings
from src.services.llm_factory import LLMFactory


@pytest.mark.parametrize("provider", ["GROQ", "GEMINI", "XAI", "OPENAI"])
async def test_the_key_is_sent_in_a_header_not_the_url(monkeypatch, provider):
    requests = []

    def answer(request):
        requests.append(request)
        return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "Hello!"}}]})

    real = openai.AsyncOpenAI
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: real(http_client=httpx.AsyncClient(transport=httpx.MockTransport(answer)), **kwargs))
    for name in ("GROQ", "GEMINI", "XAI", "OPENAI"):
        monkeypatch.setattr(settings, f"{name}_API_KEY", "secret-key" if name == provider else None)

    result = await LLMFactory.generate_response(system_prompt="Be helpful.", user_query="Hi")

    assert result["content"] == "Hello!"
    assert "secret-key" not in str(requests[0].url)
    assert requests[0].headers["authorization"] == "Bearer secret-key"
