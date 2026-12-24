import functools
import time

from langgraph.graph import StateGraph, END
from src.graph.state import AgentState
from src.graph.nodes.action_nodes import act_node, settle_proposal_node
from src.graph.nodes.audio_transcriber_node import audio_transcriber_node
from src.graph.nodes.router_node import router_node
from src.graph.nodes.rag_retriever_node import rag_retriever_node
from src.graph.nodes.guardrail_node import guardrail_node
from src.graph.nodes.response_generator_node import response_generator_node
from src.graph.nodes.human_handoff_node import human_handoff_node
from src.graph.nodes.lead_scoring_node import lead_scoring_node

# Initialize Multi-Agent StateGraph
workflow = StateGraph(AgentState)


def timed(step, node):
    """The node, which also notes how long it took (shown per reply in the inbox)."""
    @functools.wraps(node)
    async def run(state: AgentState) -> AgentState:
        start = time.perf_counter()
        result = await node(state)
        result["telemetry"].setdefault("steps", {})[step] = int((time.perf_counter() - start) * 1000)
        return result
    return run


# 1. Add Processing Nodes
workflow.add_node("transcribe_audio", timed("transcribe_audio", audio_transcriber_node))
workflow.add_node("settle_proposal", timed("settle_proposal", settle_proposal_node))
workflow.add_node("route_intent", timed("route_intent", router_node))
workflow.add_node("retrieve_rag", timed("retrieve_rag", rag_retriever_node))
workflow.add_node("check_guardrails", timed("check_guardrails", guardrail_node))
workflow.add_node("act", timed("act", act_node))
workflow.add_node("generate_response", timed("generate_response", response_generator_node))
workflow.add_node("score_lead", timed("score_lead", lead_scoring_node))
workflow.add_node("human_handoff", timed("human_handoff", human_handoff_node))

# 2. Set Entry Point
workflow.set_entry_point("transcribe_audio")

# 3. Define Flow Edges
def transcription_condition(state: AgentState) -> str:
    """A voice note that could not be transcribed goes to a person; a silent one already has its answer."""
    if state["telemetry"].get("transcription_error") == "no_speech":
        return "end"
    if state["telemetry"].get("transcribed") is False:
        return "human_handoff"
    return "settle_proposal"


workflow.add_conditional_edges(
    "transcribe_audio",
    transcription_condition,
    {
        "end": END,
        "human_handoff": "human_handoff",
        "settle_proposal": "settle_proposal",
    }
)


def after_settling(state: AgentState) -> str:
    """A settled proposal already has its answer; everything else is routed."""
    if state.get("final_response"):
        return "score_lead"
    return "human_handoff" if state.get("decision") == "handoff" else "route_intent"


workflow.add_conditional_edges("settle_proposal", after_settling, ["score_lead", "human_handoff", "route_intent"])


def intent_router_condition(state: AgentState) -> str:
    """Conditional branching based on detected intent."""
    if state.get("intent") == "human_escalation":
        return "human_handoff"
    return "retrieve_rag"


workflow.add_conditional_edges(
    "route_intent",
    intent_router_condition,
    {
        "human_handoff": "human_handoff",
        "retrieve_rag": "retrieve_rag",
    }
)

workflow.add_edge("retrieve_rag", "check_guardrails")
workflow.add_edge("check_guardrails", "act")


def after_acting(state: AgentState) -> str:
    """generate_response keeps an answer that is already there."""
    return "human_handoff" if state.get("decision") == "handoff" else "generate_response"


workflow.add_conditional_edges("act", after_acting, ["human_handoff", "generate_response"])


def after_generating(state: AgentState) -> str:
    """No AI provider answered: a person has to."""
    return "human_handoff" if state.get("decision") == "handoff" else "score_lead"


workflow.add_conditional_edges("generate_response", after_generating, ["human_handoff", "score_lead"])
workflow.add_edge("score_lead", END)
workflow.add_edge("human_handoff", END)

# Compile LangGraph State Machine
compiled_agent_graph = workflow.compile()
