import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from src.graph.graph import compiled_agent_graph
from src.services.llm_factory import LLMFactory

router = APIRouter(prefix="/agent", tags=["AI Agent"])


class DirectAgentRequest(BaseModel):
    # Owning tenant: retrieval only searches this tenant's knowledge base.
    tenant_id: Optional[str] = None
    thread_id: str
    contact_id: str
    channel: str = "whatsapp"
    channel_identity_id: Optional[str] = None
    sender_id: str
    message_type: str = "text"
    content: Optional[str] = None
    media_id: Optional[str] = None
    access_token: Optional[str] = ""
    ai_config: Optional[Dict[str, Any]] = None


class CopilotRequest(BaseModel):
    thread_id: str
    conversation_history: List[Dict[str, str]]
    latest_message: str


@router.post("/execute")
async def execute_agent_pipeline(request: DirectAgentRequest) -> Dict[str, Any]:
    """Synchronous test endpoint to run the full LangGraph state machine directly."""
    initial_state = {
        "tenant_id": request.tenant_id,
        "thread_id": request.thread_id,
        "message_id": None,
        "contact_id": request.contact_id,
        "channel": request.channel,
        "channel_identity_id": request.channel_identity_id or "",
        "sender_id": request.sender_id,
        "message_type": request.message_type,
        "raw_content": request.content,
        "media_id": request.media_id,
        "access_token": request.access_token or "",
        "messages": [],
        "rag_context": "",
        "intent": "",
        "final_response": "",
        "decision": "reply",
        "telemetry": {},
        "ai_config": request.ai_config or {},
    }

    final_state = await compiled_agent_graph.ainvoke(initial_state)
    return {
        "intent": final_state.get("intent"),
        "decision": final_state.get("decision"),
        "final_response": final_state.get("final_response"),
        "rag_context": final_state.get("rag_context"),
        "telemetry": final_state.get("telemetry")
    }


@router.post("/copilot/suggest")
async def copilot_suggest(request: CopilotRequest) -> Dict[str, Any]:
    """Two suggested replies for the member of staff who is answering."""
    conversation = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in request.conversation_history[-5:])
    result = await LLMFactory.complete([{"role": "user", "content": (
        "You help a customer service agent answer a customer.\n"
        f"Recent conversation:\n{conversation}\n"
        f"Latest customer message: \"{request.latest_message}\"\n"
        "Write 2 distinct, professional, concise replies the agent could send, in the customer's language. Do not invent facts. "
        'Answer only with JSON: {"suggestions": ["...", "..."]}'
    )}], temperature=0.7, max_tokens=500)
    if result is None:
        return {"suggested_replies": [], "error": "No AI provider is configured or available."}
    try:
        raw = result["content"]
        suggestions = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])["suggestions"]
    except (ValueError, KeyError, TypeError):
        return {"suggested_replies": [], "error": "The AI gave an unusable answer."}
    return {"suggested_replies": [str(suggestion) for suggestion in suggestions][:2]}
