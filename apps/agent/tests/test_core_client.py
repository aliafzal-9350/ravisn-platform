"""Calls to Laravel's internal API."""
import httpx
import pytest

from src.config import settings
from src.services import core_client
from src.services.core_client import CoreUnavailable, call_core

STATE = {"tenant_id": "1", "thread_id": "t", "message_id": "m"}


@pytest.fixture
def server(monkeypatch):
    """Answers each request with the next scripted response."""
    seen, answers = [], []

    def handle(request):
        seen.append(request)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    real_client = httpx.AsyncClient
    monkeypatch.setattr(core_client.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handle), **kw))
    monkeypatch.setattr(core_client, "RETRY_DELAYS", (0, 0))
    monkeypatch.setattr(settings, "INTERNAL_API_TOKEN", "secret")
    return seen, answers


async def test_sends_the_token_and_the_conversation(server):
    seen, answers = server
    answers.append(httpx.Response(200, json={"outcome": "none"}))

    assert await call_core("turn", STATE) == {"outcome": "none"}
    assert seen[0].headers["X-Internal-Token"] == "secret"
    assert seen[0].url.path == "/api/internal/ai-actions/turn"


async def test_a_short_outage_is_retried(server):
    seen, answers = server
    answers += [httpx.ConnectError("restarting"), httpx.Response(502), httpx.Response(200, json={"ok": 1})]

    assert await call_core("turn", STATE) == {"ok": 1}
    assert len(seen) == 3


async def test_a_refusal_is_not_retried(server):
    seen, answers = server
    answers += [httpx.Response(404)]

    with pytest.raises(CoreUnavailable):
        await call_core("turn", STATE)
    assert len(seen) == 1
