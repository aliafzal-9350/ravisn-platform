import json
import logging

from redis.asyncio import Redis
from sqlalchemy import select, update

from src.config import settings
from src.db.models import Thread
from src.db.session import async_session_factory
from src.graph.state import AgentState
from src.services import language

logger = logging.getLogger(__name__)


async def request_takeover(thread_id, contact_id, channel, reason: str) -> None:
    """Tell the CRM that a conversation needs a person."""
    try:
        redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        await redis_client.publish(settings.CRM_BROADCAST_CHANNEL, json.dumps({
            "event": "HumanTakeoverRequested",
            # Laravel then records the alert for staff; its own handoffs already did.
            "source": "agent",
            "thread_id": str(thread_id),
            "contact_id": str(contact_id),
            "channel": channel,
            "reason": reason,
        }))
        await redis_client.aclose()
    except Exception as e:
        logger.warning(f"[HumanHandoffNode] Redis Pub/Sub broadcast skipped: {e}")


def _reason(state: AgentState) -> str:
    telemetry = state["telemetry"]
    if telemetry.get("transcribed") is False:
        return "Voice note could not be transcribed. Please listen to it and reply."
    if str(telemetry.get("model", "")).startswith("fallback:"):
        return "The AI could not answer (no AI provider replied)."
    if "intent_before_escalation" in telemetry:
        return f"The customer is upset (frustration {telemetry['frustration']:.2f})."
    return state.get("raw_content") or "Customer requested human support"


async def human_handoff_node(state: AgentState) -> AgentState:
    """Pauses the AI for this conversation, alerts staff and tells the customer."""
    thread_id = state.get("thread_id")
    telemetry = state["telemetry"]
    telemetry["human_handoff"] = True
    state["decision"] = "handoff"
    if telemetry.get("transcribed") is False:
        state["final_response"] = language.VOICE_NOTE_HANDOFF
    else:
        closed = (state.get("ai_config") or {}).get("open_now") is False
        state["final_response"] = language.message("handoff_closed" if closed else "handoff", state.get("raw_content"))

    try:
        async with async_session_factory() as session:
            # One statement, so a member of staff who clicks "Take over" at the
            # same moment either comes before it or after it.
            paused = await session.scalar(
                update(Thread)
                .where(Thread.id == thread_id, Thread.bot_active.is_(True))
                .values(bot_active=False, status="human_takeover")
                .returning(Thread.id)
            )
            await session.commit()
            if paused is None:
                already_paused = await session.scalar(select(Thread.id).where(Thread.id == thread_id))
                # Laravel paused it on our own request: the customer still has to be told.
                if already_paused and telemetry.get("action") != "handoff":
                    logger.info(f"[HumanHandoffNode] Thread {thread_id} already has a person; staying silent.")
                    state["decision"] = "ignore"
                    state["final_response"] = ""
                return state
    except Exception as e:
        logger.error(f"[HumanHandoffNode] Failed to update Thread in DB: {e}")

    logger.info(f"[HumanHandoffNode] Thread {thread_id} handed to a person")
    await request_takeover(thread_id, state.get("contact_id"), state.get("channel"), _reason(state))
    return state
