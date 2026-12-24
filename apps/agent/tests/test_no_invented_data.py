"""When something fails, the agent says so. It never makes up customer words,
scores or suggestions."""
import sys
from types import SimpleNamespace

import pytest

from src.api.v1.agent import CopilotRequest, copilot_suggest
from src.config import settings
from src.graph import graph as graph_module
from src.graph.nodes import human_handoff_node as handoff_module
from src.graph.nodes.lead_scoring_node import lead_scoring_node
from src.scoring.lead_scorer import LeadScoringEngine
from src.services.audio_service import AudioService
from src.services.llm_factory import LLMFactory
from src.services.meta_client import MetaGraphClient

AI_KEYS = ("GROQ_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY")


@pytest.fixture(autouse=True)
def no_ai_keys(monkeypatch):
    for key in AI_KEYS:
        monkeypatch.setattr(settings, key, "")


def fake_whisper(monkeypatch, result):
    """Install a Groq and an OpenAI client that return `result`, or raise it."""
    async def create(**_kwargs):
        if isinstance(result, Exception):
            raise result
        return result

    client = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
    monkeypatch.setitem(sys.modules, "groq", SimpleNamespace(AsyncGroq=lambda **_: client))
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(AsyncOpenAI=lambda **_: client, APIConnectionError=ConnectionError))


def voice_state(**overrides):
    return {
        "thread_id": "not-a-real-thread", "contact_id": "c-1", "channel": "whatsapp",
        "channel_identity_id": "", "sender_id": "+1", "message_type": "audio", "raw_content": None,
        "media_id": "media-1", "mime_type": "audio/ogg", "access_token": "token", "messages": [],
        "rag_context": "", "intent": "", "final_response": "", "decision": "reply", "telemetry": {},
        **overrides,
    }


async def test_no_provider_means_no_transcript():
    text, confidence, metrics = await AudioService.transcribe_audio(b"audio")
    assert (text, confidence, metrics["asr_provider"]) == (None, None, "none")


async def test_every_provider_failing_means_no_transcript(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "k")
    fake_whisper(monkeypatch, RuntimeError("provider down"))
    text, _, metrics = await AudioService.transcribe_audio(b"audio")
    assert text is None
    assert metrics["asr_provider"] == "none"


async def test_a_silent_recording_means_no_transcript(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    fake_whisper(monkeypatch, SimpleNamespace(text="  "))
    text, _, _ = await AudioService.transcribe_audio(b"audio")
    assert text is None


async def test_a_real_transcript_is_kept_without_a_made_up_confidence(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    fake_whisper(monkeypatch, SimpleNamespace(text=" Do you deliver? "))
    text, confidence, _ = await AudioService.transcribe_audio(b"audio")
    assert (text, confidence) == ("Do you deliver?", None)


@pytest.mark.parametrize("overrides, downloaded, reason", [
    ({}, b"audio", "transcription_failed"),
    ({}, None, "download_failed"),
    ({"media_id": None}, None, "audio_unavailable"),
    ({"access_token": ""}, None, "audio_unavailable"),
])
async def test_an_unreadable_voice_note_goes_to_a_person(monkeypatch, overrides, downloaded, reason):
    published = []

    async def fetch(*_args):
        return downloaded

    async def publish(_channel, payload):
        published.append(payload)

    async def aclose():
        pass

    async def must_not_answer(**_kwargs):
        raise AssertionError("the AI must not answer a voice note nobody could read")

    monkeypatch.setattr(MetaGraphClient, "fetch_media_bytes", fetch)
    monkeypatch.setattr(LLMFactory, "generate_response", must_not_answer)
    monkeypatch.setattr(handoff_module, "Redis", SimpleNamespace(
        from_url=lambda *_a, **_k: SimpleNamespace(publish=publish, aclose=aclose)))

    final = await graph_module.compiled_agent_graph.ainvoke(voice_state(**overrides))

    assert final["decision"] == "handoff"
    assert final["raw_content"] is None
    assert final["telemetry"]["transcription_error"] == reason
    assert "lead_scoring" not in final["telemetry"]
    assert "voice note" in final["final_response"]
    assert len(published) == 1 and "could not be transcribed" in published[0]


async def test_a_scoring_error_leaves_the_lead_unscored(monkeypatch):
    def fail(_state):
        raise ValueError("boom")

    monkeypatch.setattr(LeadScoringEngine, "score_lead", fail)
    state = await lead_scoring_node({"raw_content": "price?", "telemetry": {}})
    assert state["telemetry"]["lead_scoring"] is None


async def test_when_no_provider_answers_a_person_does(monkeypatch):
    async def publish(*_args):
        pass

    monkeypatch.setattr(handoff_module, "request_takeover", publish)
    final = await graph_module.compiled_agent_graph.ainvoke(voice_state(message_type="text", raw_content="Hello there"))
    assert final["decision"] == "handoff" and "human support team" in final["final_response"]
    assert final["telemetry"]["model"] == "fallback:no_provider"


async def test_copilot_offers_nothing_when_the_ai_is_unavailable():
    result = await copilot_suggest(CopilotRequest(thread_id="t", conversation_history=[], latest_message="hi"))
    assert result["suggested_replies"] == [] and result["error"]
