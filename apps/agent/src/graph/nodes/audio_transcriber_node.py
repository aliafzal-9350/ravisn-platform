import logging
from src.graph.state import AgentState
from src.services.meta_client import MetaGraphClient
from src.services import language
from src.services.audio_service import AudioService

logger = logging.getLogger(__name__)


def _needs_person(state: AgentState, reason: str) -> AgentState:
    """Mark a voice note nobody could read, so the graph hands it to a person.

    raw_content stays empty: any text put there would be routed, answered and
    scored as if the customer had said it.
    """
    logger.warning(f"[AudioTranscriberNode] Voice note not transcribed ({reason}); handing over to a person.")
    state["raw_content"] = None
    state["telemetry"].update(transcribed=False, transcription_error=reason, clarification_needed=True)
    return state


async def audio_transcriber_node(state: AgentState) -> AgentState:
    """Detects voice notes/audio, fetches media buffer from Meta CDN, and transcribes to text."""
    if state.get("message_type", "text") not in ["audio", "voice"]:
        return state

    media_id = state.get("media_id")
    if not media_id or not state.get("access_token"):
        return _needs_person(state, "audio_unavailable")

    logger.info(f"[AudioTranscriberNode] Processing voice note media_id: {media_id}")
    audio_bytes = await MetaGraphClient().fetch_media_bytes(media_id, state["access_token"])
    if not audio_bytes:
        return _needs_person(state, "download_failed")

    transcript, confidence, metrics = await AudioService.transcribe_audio(audio_bytes, f"{media_id}.ogg", state.get("mime_type"))
    state["telemetry"].update(metrics)
    if metrics.get("no_speech"):
        # Nothing for a person to listen to either: the customer is asked to say it again.
        state["telemetry"].update(transcribed=False, transcription_error="no_speech", clarification_needed=True, model="rules:no_speech")
        state["final_response"] = language.VOICE_NOTE_EMPTY
        state["decision"] = "reply"
        return state
    if not transcript:
        return _needs_person(state, "transcription_failed")

    state["raw_content"] = transcript
    state["telemetry"]["transcribed"] = True
    state["telemetry"]["transcription_confidence"] = confidence
    logger.info(f"[AudioTranscriberNode] Transcription success ({metrics.get('asr_latency_ms')}ms)")
    return state
