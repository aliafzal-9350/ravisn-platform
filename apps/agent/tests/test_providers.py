"""What is sent to each AI provider, without calling one."""
import asyncio
import io
import json
import math
import struct
import wave
from types import SimpleNamespace

import httpx
import openai
import pytest

from src.config import settings
from src.db.models import KnowledgeBase, KnowledgeChunk
from src.graph import graph as graph_module
from src.services import audio_service, llm_factory, usage
from src.services.audio_service import AudioService, speech_ms
from src.services.embedding_service import EmbeddingService, EmbeddingUnavailableError, _pseudo_embedding
from src.services.hybrid_retriever import HybridRetrieverService
from src.services.llm_factory import FOREIGN_CALL, LLMFactory
from src.services.meta_client import MetaGraphClient


@pytest.fixture(autouse=True)
def only_gemini(monkeypatch):
    for key in ("GROQ_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY"):
        monkeypatch.setattr(settings, key, "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "key")
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "")


@pytest.fixture
def google(monkeypatch):
    """Google's REST API, answered by the test."""
    server = SimpleNamespace(requests=[], answer=None)

    def respond(request):
        server.requests.append(request)
        status, body = server.answer(json.loads(request.content))
        return httpx.Response(status, json=body)

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **options: client(transport=httpx.MockTransport(respond), **options))
    return server


async def test_a_gemini_key_alone_is_enough_for_the_search(google):
    google.answer = lambda body: (200, {"embeddings": [{"values": [0.1] * 1536} for _ in body["requests"]]})

    await EmbeddingService.generate_embedding("price?")
    vectors = await EmbeddingService.generate_batch_embeddings(["one", "two"])

    question, passages = (json.loads(r.content)["requests"] for r in google.requests)
    assert len(vectors) == 2 and EmbeddingService.model() == "gemini-embedding-2"
    assert question[0]["content"]["parts"][0]["text"] == "task: search result | query: price?"
    assert [p["content"]["parts"][0]["text"] for p in passages] == ["title: none | text: one", "title: none | text: two"]
    assert google.requests[0].headers["x-goog-api-key"] == "key" and "key=" not in str(google.requests[0].url)


@pytest.mark.parametrize("answer", [(429, {}), (200, {"embeddings": []}), (200, {"embeddings": [{"values": [0.1]}]})])
async def test_a_bad_embedding_answer_is_an_error(google, answer):
    google.answer = lambda _body: answer
    with pytest.raises(EmbeddingUnavailableError):
        await EmbeddingService.generate_embedding("price?")


def test_an_openai_key_keeps_openai_for_the_search(monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "k")
    assert EmbeddingService.model() == "text-embedding-3-small"


async def test_vectors_of_another_model_are_not_compared(db, monkeypatch):
    async with db() as session:
        base = KnowledgeBase(tenant_id="1", name="KB")
        session.add(base)
        await session.flush()
        for text, metadata in (("old", {}), ("openai", {"embedding_model": "text-embedding-3-small"}), ("gemini", {"embedding_model": "gemini-embedding-2"})):
            session.add(KnowledgeChunk(knowledge_base_id=base.id, tenant_id="1", content=text, metadata_=metadata, embedding=_pseudo_embedding("same")))
        await session.commit()

    async def embed(_text, _kind="query"):
        return _pseudo_embedding("same")

    monkeypatch.setattr(EmbeddingService, "generate_embedding", embed)

    async def found():
        async with db() as session:
            return {item["content"] for item in await HybridRetrieverService.hybrid_search(session, "xyz", "1")}

    assert await found() == {"gemini"}
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "k")
    assert await found() == {"old", "openai"}


@pytest.fixture
def chat(monkeypatch):
    class Sent(list):
        """The requests, and what each model should fail with."""

    sent = Sent()
    sent.errors = {}

    class Client:
        def __init__(self, **_options):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        async def create(self, **request):
            sent.append(request)
            if request["model"] in sent.errors:
                raise sent.errors[request["model"]]
            message = SimpleNamespace(content="ok", tool_calls=None)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=100_000))

    monkeypatch.setattr(openai, "AsyncOpenAI", Client)
    return sent


@pytest.mark.parametrize("key, limit, effort", [
    ("GROQ_API_KEY", "max_completion_tokens", "low"), ("GEMINI_API_KEY", "max_tokens", "low"),
    ("XAI_API_KEY", "max_completion_tokens", "none"), ("OPENAI_API_KEY", "max_completion_tokens", "none"),
])
async def test_a_short_answer_leaves_room_to_think(chat, monkeypatch, key, limit, effort):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, key, "k")
    await LLMFactory.complete([{"role": "user", "content": "hi"}], max_tokens=60)
    assert chat[0]["reasoning_effort"] == effort
    assert chat[0][limit] == (1084 if effort == "low" else 60)


@pytest.mark.parametrize("signature", [None, {"google": {"thought_signature": "abc"}}])
async def test_only_gemini_gets_the_signature_of_a_tool_call(chat, monkeypatch, signature):
    messages = [{"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}, "extra_content": signature}]}]
    await LLMFactory.complete(messages)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    await LLMFactory.complete(messages)

    gemini, groq = (request["messages"][0]["tool_calls"][0] for request in chat)
    assert gemini["extra_content"] == (signature or FOREIGN_CALL)
    assert "extra_content" not in groq


def overloaded(model, status=503):
    response = httpx.Response(status, request=httpx.Request("POST", "https://example.com"))
    return openai.APIStatusError(f"{model} says {status}", response=response, body=None)


async def test_an_overloaded_model_is_replaced_and_then_asked_last(chat, monkeypatch):
    chat.errors["gemini-3.8-flash"] = overloaded("gemini-3.8-flash")
    question = [{"role": "user", "content": "hi"}]

    assert (await LLMFactory.complete(question))["model"] == "gemini:gemini-3.5-flash-lite"
    await LLMFactory.complete(question)
    assert [r["model"] for r in chat] == ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]

    chat.errors["gemini-3.5-flash-lite"] = overloaded("gemini-3.5-flash-lite", 429)
    chat.errors.pop("gemini-3.8-flash")
    assert (await LLMFactory.complete(question))["model"] == "gemini:gemini-3.8-flash"

    monkeypatch.setattr(llm_factory, "REST_SECONDS", -1)
    chat.errors["gemini-3.8-flash"] = overloaded("gemini-3.8-flash")
    llm_factory._resting.clear()
    await LLMFactory.complete(question)
    chat.clear()
    await LLMFactory.complete(question)
    assert chat[0]["model"] == "gemini-3.8-flash"


async def test_a_refused_request_does_not_rest_the_model(chat):
    chat.errors["gemini-3.8-flash"] = overloaded("gemini-3.8-flash", 400)
    await LLMFactory.complete([{"role": "user", "content": "hi"}])
    assert llm_factory._resting == {}


async def test_a_model_that_does_not_answer_in_time_rests():
    """With the real client, whose errors depend on its own HTTP library."""
    async def silent(_reader, _writer):
        await asyncio.sleep(1)

    server = await asyncio.start_server(silent, "127.0.0.1", 0)
    client = openai.AsyncOpenAI(api_key="k", base_url=f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}", timeout=0.1, max_retries=0)
    with pytest.raises(openai.APITimeoutError) as raised:
        await client.chat.completions.create(model="slow", messages=[{"role": "user", "content": "hi"}])
    server.close()

    llm_factory.note_failure("slow", raised.value)
    assert set(llm_factory._resting) == {"slow"}


async def test_an_overloaded_model_does_not_lose_a_voice_note(google):
    good = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "salam"}]}}]}
    google.answer = lambda _body: (503, {}) if len(google.requests) == 1 else (200, good)
    text, _, metrics = await AudioService.transcribe_audio(recording(8000))
    assert text == "salam" and metrics["asr_model"] == "gemini-3.5-flash-lite"


async def test_the_cost_adds_up_all_calls_and_is_unknown_for_an_unknown_model(chat, monkeypatch):
    usage.start()
    await LLMFactory.complete([{"role": "user", "content": "a"}])
    await LLMFactory.complete([{"role": "user", "content": "b"}])
    assert usage.summary() == {"model_calls": 2, "total_tokens": 2_200_000, "estimated_cost_usd": 4.5}

    monkeypatch.setattr(settings, "GEMINI_CHAT_MODEL", "something-new")
    await LLMFactory.complete([{"role": "user", "content": "c"}])
    assert usage.summary()["estimated_cost_usd"] is None


def recording(volume):
    """Two seconds of a 200 Hz buzz with overtones, which counts as voice, or of silence."""
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1), out.setsampwidth(2), out.setframerate(16000)
        out.writeframes(b"".join(struct.pack("<h", int(volume * sum(math.sin(2 * math.pi * 200 * k * i / 16000) / k for k in range(1, 8)))) for i in range(32000)))
    return file.getvalue()


async def test_silence_is_told_from_sound():
    assert await speech_ms(recording(0)) == 0
    assert await speech_ms(recording(8000)) > 1000
    assert await speech_ms(b"not audio") is None


async def test_gemini_transcribes_a_voice_note(google, monkeypatch):
    google.answer = lambda _body: (200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "hmm", "thought": True}, {"text": "قیمت کیا ہے؟"}]}}]})
    text, _, metrics = await AudioService.transcribe_audio(recording(8000), mime_type="audio/ogg; codecs=opus")
    assert text == "قیمت کیا ہے؟" and metrics["asr_provider"] == "gemini"
    assert json.loads(google.requests[0].content)["contents"][0]["parts"][1]["inlineData"]["mimeType"] == "audio/ogg"


async def test_a_cut_off_transcript_is_not_used(google):
    google.answer = lambda _body: (200, {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "I do not"}]}}]})
    text, _, metrics = await AudioService.transcribe_audio(recording(8000))
    assert text is None and "no_speech" not in metrics


async def test_the_customer_is_asked_again_when_nobody_speaks(google, monkeypatch, caplog):
    async def fetch(*_args):
        return recording(0)

    monkeypatch.setattr(MetaGraphClient, "fetch_media_bytes", fetch)
    final = await graph_module.compiled_agent_graph.ainvoke({
        "thread_id": "t", "contact_id": "c", "channel": "whatsapp", "message_type": "audio", "raw_content": None, "media_id": "m",
        "access_token": "t", "final_response": "", "decision": "reply", "telemetry": {},
    })
    assert final["decision"] == "reply" and "send it again" in final["final_response"]
    assert final["telemetry"]["clarification_needed"] is True and "transcribe_audio" in final["telemetry"]["steps"]
    assert google.requests == []


async def test_what_a_customer_says_is_not_logged(google, caplog):
    caplog.set_level("INFO")
    google.answer = lambda _body: (200, {"candidates": [{"content": {"parts": [{"text": "my secret address"}]}}]})
    assert (await AudioService.transcribe_audio(recording(8000)))[0] == "my secret address"
    assert audio_service.logger.name in {r.name for r in caplog.records} and "secret" not in caplog.text
