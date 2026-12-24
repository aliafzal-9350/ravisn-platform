import logging

from src.config import settings
from src.graph.state import AgentState
from src.services import intent_classifier

logger = logging.getLogger(__name__)


def frustration_threshold(ai_config) -> float:
    """The client's own threshold, kept within 0.70 to 0.95."""
    try:
        value = float((ai_config or {}).get("frustration_threshold", settings.FRUSTRATION_THRESHOLD))
    except (TypeError, ValueError):
        value = settings.FRUSTRATION_THRESHOLD
    return min(max(value, 0.70), 0.95)


async def router_node(state: AgentState) -> AgentState:
    """Finds what the customer wants and how upset they are.

    Asking for a person, or being too upset, sends the conversation to one.
    """
    result = await intent_classifier.classify(state.get("raw_content") or "")
    telemetry = state["telemetry"]
    telemetry["intent_source"] = result.source
    telemetry["frustration"] = result.frustration

    state["intent"] = result.intent
    if result.frustration >= frustration_threshold(state.get("ai_config")):
        telemetry["intent_before_escalation"] = result.intent
        state["intent"] = "human_escalation"

    logger.info(f"[RouterNode] {state['intent']} (frustration {result.frustration:.2f}, {result.source})")
    return state
