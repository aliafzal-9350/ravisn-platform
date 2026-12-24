"""Bookings, orders and follow-ups.

`settle_proposal_node` runs first: when the customer answers an open proposal,
Laravel decides whether that was a clear yes or no, and no model is involved.
`act_node` gives the model tools to *propose* an action or hand over to staff.
There is deliberately no tool to confirm one.
"""
import json
import logging
import re
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator

from src.db.models import ToolExecution
from src.db.session import async_session_factory
from src.graph.nodes.response_generator_node import build_system_prompt, finish_reply
from src.graph.state import AgentState
from src.services import language
from src.services.conversation_history import load_history
from src.services.core_client import CoreUnavailable, call_core
from src.services.llm_factory import LLMFactory

logger = logging.getLogger(__name__)

# Model calls per customer message before a person takes over.
MAX_STEPS = 5
# Tool calls with unusable arguments before a person takes over.
MAX_INVALID_CALLS = 2

# Stages the AI may set, in order. Contract Pending and Closed Won are for staff.
LEAD_STAGES = ["New Lead", "Qualified Opportunity", "Enterprise Lead (High Priority)", "Discovery Call Booked"]

_TEXT = {"type": "string"}


def _tool(name: str, description: str, properties: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "function", "function": {
        "name": name,
        "description": description,
        "parameters": {"type": "object", "properties": properties, "required": [key for key in properties if key != "phone"]},
    }}


TOOLS = [
    _tool("book_consultation_slot", "Show the customer the details of an appointment to confirm. Only when they gave every detail.", {
        "service": _TEXT, "customer_name": _TEXT,
        "starts_at": {"type": "string", "description": "Local time, like 2026-12-24T15:00"},
    }),
    _tool("propose_order", "Show the customer the details of a cash-on-delivery order to confirm. Only when they gave every detail.", {
        "items": {"type": "array", "items": {
            "type": "object",
            "properties": {"product": {"type": "string", "description": "Exact name from the price list"}, "quantity": {"type": "integer"}},
            "required": ["product", "quantity"],
        }},
        "customer_name": _TEXT, "address": _TEXT, "city": _TEXT,
        "phone": {"type": "string", "description": "Only if the customer gave a different number for the delivery"},
    }),
    _tool("propose_follow_up", "Offer to message the customer again later. Only when they asked for it and gave a time.", {
        "topic": {"type": "string", "description": "What to message about, in a few words"},
        "due_at": {"type": "string", "description": "Local time, like 2026-12-24T15:00"},
    }),
    _tool("lookup_product_inventory", "Look up products, their prices and whether they are available. Use it before answering about a product.", {
        "query": {"type": "string", "description": "Product name or part of it; empty for the whole list"},
    }),
    _tool("update_crm_lead_stage", "Record for staff how far this customer is. The customer does not see it. Only when they clearly said so.", {
        "stage": {"type": "string", "enum": LEAD_STAGES},
        "reason": {"type": "string", "description": "One short sentence for staff, without names, phone numbers or addresses"},
    }),
    _tool("escalate_to_human_staff", "Give the conversation to staff: you are unsure, it is not on the price list, or it is about changing, refunding or complaining about something already confirmed.", {
        "reason": {"type": "string", "description": "One short sentence for staff, without names, phone numbers or addresses"},
    }),
]
_PROPOSALS = {"book_consultation_slot": "booking", "propose_order": "order", "propose_follow_up": "follow_up"}
_VALIDATORS = {tool["function"]["name"]: Draft202012Validator(tool["function"]["parameters"]) for tool in TOOLS}
# Not copied into the tool log; the order or booking itself has them.
_PERSONAL = {"customer_name", "address", "phone"}

# "your order has been confirmed", "order confirm ho gaya", "appointment booked"
_CLAIMS_DONE = re.compile(
    r"\b(order|booking|appointment|follow.?up)\b.{0,40}?((?<!be )\b(confirmed|placed|booked|scheduled)\b|\bho (ga|gay|chuk)[aiy]+)",
    re.IGNORECASE | re.DOTALL,
)


def _actions(state: AgentState) -> Optional[Dict[str, Any]]:
    """The client's action settings; None when it has none or there is no real message (simulator)."""
    actions = (state.get("ai_config") or {}).get("ai_actions") or {}
    return actions if actions.get("enabled") and state.get("message_id") and state.get("tenant_id") else None


def _hand_over(state: AgentState, why: str) -> AgentState:
    """Send the conversation to human_handoff_node."""
    logger.info(f"[ActionNodes] Handing thread {state.get('thread_id')} to staff: {why}")
    state["decision"] = "handoff"
    state["final_response"] = ""
    state["telemetry"]["action"] = "handoff"
    return state


async def settle_proposal_node(state: AgentState) -> AgentState:
    """Let Laravel settle an open proposal if this message answers it."""
    if not _actions(state):
        return state

    try:
        result = await call_core("turn", state)
    except CoreUnavailable:
        # This may have been the customer's yes; never guess an answer to it.
        return _hand_over(state, "Laravel is unreachable")

    outcome = result.get("outcome")
    if result.get("reply"):
        state["final_response"] = result["reply"]
        state["decision"] = "handoff" if result.get("handoff") else "reply"
        state["intent"] = "ai_action"
        state["telemetry"].update(action=outcome, model="rules:ai_actions")
    elif outcome == "none":
        state["action_context"] = {"pending": result.get("pending"), "recent": result.get("recent") or []}

    return state


def _instructions(actions: Dict[str, Any], context: Dict[str, Any]) -> str:
    booking = actions["booking"]
    now = datetime.now(ZoneInfo(actions["timezone"]))
    days = ", ".join(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][day - 1] for day in booking["days"]) or "no days"
    prices = "\n".join(f"- {p['name']}: Rs {p['price']}" + ("" if p.get("available", True) else " (not available now)") for p in actions["products"]) or "(none: hand over anyone who wants to order)"

    parts = [
        "You can take bookings, cash-on-delivery orders and follow-up requests with your tools.",
        f"Local time now: {now:%A %Y-%m-%d %H:%M} ({actions['timezone']}).",
        f"Bookings: {days}, {booking['open']} to {booking['close']}, {booking['slot_minutes']} minutes each.",
        f"Price list:\n{prices}",
        "Rules:\n"
        "- Ask for missing details one or two at a time. Never invent a detail, price, time or address.\n"
        "- Customers write Roman Urdu, Urdu or English, with loose spelling (kal = tomorrow, parso = in two days, shaam = evening). Answer in their language. If a day or time is unclear, ask.\n"
        "- The booking tool and the propose tools send the details to the customer and ask for a yes. Nothing is booked or ordered until they confirm, so never say that it is.\n"
        "- Only propose something the customer asked for in this conversation.\n"
        "- When unsure, use escalate_to_human_staff.",
    ]
    if context.get("pending"):
        parts.append(
            "This proposal is waiting for the customer's answer, and their new message was not a clear yes or no:\n"
            f"{context['pending']['summary']}\n"
            "If they changed something, propose again with the corrected details. If they seem to agree, ask them to type HAAN (or YES)."
        )
    if context.get("recent"):
        parts.append("This customer's latest records:\n" + "\n".join(f"- {line}" for line in context["recent"]))

    return "\n\n".join(parts)


async def act_node(state: AgentState) -> AgentState:
    """Answer the customer with tools available, one model step at a time."""
    actions, context = _actions(state), state.get("action_context")
    if not actions or context is None or state.get("final_response") or not (state.get("raw_content") or "").strip():
        return state

    ai_config = state.get("ai_config") or {}
    system = build_system_prompt(state.get("channel", "whatsapp"), state.get("rag_context", ""), ai_config)
    history = await load_history(state.get("thread_id"), state.get("message_id"))
    customer_language = language.of_customer(state["raw_content"], history)
    system = f"{system}\n\n{_instructions(actions, context)}{language.instruction(customer_language)}"
    messages: List[Dict[str, Any]] = LLMFactory.chat_messages(system, state["raw_content"], history)
    state["telemetry"]["history_turns"] = len(history)

    invalid_calls = 0
    try:
        for _ in range(MAX_STEPS):
            result = await LLMFactory.chat_with_tools(messages, TOOLS)
            if result is None:
                await call_core("handoff", state, reason="The AI could not answer (no AI provider replied).")
                return _hand_over(state, "no model answered")

            telemetry = state["telemetry"]
            telemetry["model"] = result["model"]
            for key in ("prompt_tokens", "completion_tokens"):
                telemetry[key] = telemetry.get(key, 0) + result[key]
            call = result["tool_call"]

            if call is None:
                if not context["recent"] and _CLAIMS_DONE.search(result["content"]):
                    messages += [
                        {"role": "assistant", "content": result["content"]},
                        {"role": "user", "content": "[System check, not the customer: nothing has been booked or ordered, so that reply is wrong and was not sent. Use a tool, or ask for what is missing.]"},
                    ]
                    continue
                return finish_reply(state, result["content"])

            arguments, problem = _read_arguments(call)
            started = time.perf_counter()
            try:
                feedback = problem or await _run_tool(state, call["name"], dict(arguments), customer_language or "roman_urdu")
            except CoreUnavailable:
                await _record_tool(state, call["name"], arguments, "failed", "Laravel is unreachable", started)
                raise
            await _record_tool(state, call["name"], arguments, "invalid" if problem else "ok", feedback, started)
            if feedback is None:
                return state
            if problem:
                invalid_calls += 1
                if invalid_calls > MAX_INVALID_CALLS:
                    break

            messages += [
                {"role": "assistant", "content": result["content"] or "", "tool_calls": [
                    {"id": call["id"], "type": "function", "function": {"name": call["name"], "arguments": call["arguments"]},
                     "extra_content": call.get("extra_content")},
                ]},
                {"role": "tool", "tool_call_id": call["id"], "content": feedback},
            ]

        await call_core("handoff", state, reason="The AI could not work out what the customer needs.")
    except CoreUnavailable:
        pass
    return _hand_over(state, "the AI could not finish")


def _read_arguments(call: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[str]]:
    """The arguments, and what is wrong with them for the model to correct."""
    validator = _VALIDATORS.get(call["name"])
    if validator is None:
        return {}, "There is no such tool."
    try:
        arguments = json.loads(call["arguments"] or "{}")
    except ValueError:
        return {}, "The arguments were not valid JSON. Try again."
    error = next(validator.iter_errors(arguments), None)
    if error is None:
        return arguments, None
    where = ".".join(str(part) for part in error.path) or "arguments"
    return arguments if isinstance(arguments, dict) else {}, f"Wrong arguments, nothing was done: {where}: {error.message[:300]}. Try again."


async def _record_tool(state: AgentState, name: str, arguments: Dict[str, Any], status: str, result: Optional[str], started: float) -> None:
    """Keep what the AI did, for staff and for debugging. Never stops the reply."""
    duration = int((time.perf_counter() - started) * 1000)
    result = result or state["telemetry"].get("action") or "done"
    state["telemetry"].setdefault("tools", []).append({"name": name, "status": status, "duration_ms": duration})
    try:
        async with async_session_factory() as session:
            session.add(ToolExecution(
                tenant_id=str(state["tenant_id"]), thread_id=uuid.UUID(state["thread_id"]), message_id=uuid.UUID(state["message_id"]),
                tool=name[:100], arguments={key: value for key, value in arguments.items() if key not in _PERSONAL},
                result=result[:1000], status=status, duration_ms=duration,
            ))
            await session.commit()
    except Exception as e:
        logger.warning(f"[ActionNodes] Could not record tool {name}: {e}")


def _look_up_products(state: AgentState, query: str) -> str:
    products = _actions(state)["products"]
    words = query.lower().split()
    found = [p for p in products if all(word in p["name"].lower() for word in words)]
    if not found:
        names = ", ".join(p["name"] for p in products) or "none"
        return f"Nothing on the price list matches. Products on it: {names}."
    return "\n".join(f"{p['name']}: Rs {p['price']}, {'available' if p.get('available', True) else 'not available now'}" for p in found[:20])


async def _run_tool(state: AgentState, name: str, arguments: Dict[str, Any], customer_language: str) -> Optional[str]:
    """Run one checked tool call. `customer_language` is for the text Laravel writes. Returns feedback for the model, or None when the turn is over."""
    if name == "escalate_to_human_staff":
        reason = arguments["reason"][:500] or "The AI was unsure."
        await call_core("handoff", state, reason=reason)
        _hand_over(state, reason)
        return None

    if name == "lookup_product_inventory":
        return _look_up_products(state, arguments["query"])

    if name == "update_crm_lead_stage":
        result = await call_core("lead-stage", state, stage=arguments["stage"], reason=arguments["reason"][:500])
        return f"The stage is now {result['stage']}. Do not mention this to the customer; answer their message."

    kind = _PROPOSALS[name]
    result = await call_core("propose", state, type=kind, details=arguments, language=customer_language)

    if result["status"] == "proposed":
        # Sent word for word: Laravel only accepts a yes to exactly this text.
        state["final_response"] = result["reply"]
        state["decision"] = "reply"
        state["intent"] = "ai_action"
        state["telemetry"]["action"] = f"proposed_{kind}"
        return None
    if result["status"] == "needs_staff":
        _hand_over(state, result.get("reason", ""))
        return None
    if result["status"] == "invalid":
        return f"Not sent to the customer: {result['problem']}"
    return "Actions are not available right now. Tell the customer the team will get back to them."
