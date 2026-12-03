from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services import chat_service, memory_service, proposal_service
from src.ui.agent_runner import AGENT_REGISTRY, WorkbenchAgentClient

router = APIRouter()

_AGENT_CLIENTS: dict[str, WorkbenchAgentClient] = {}


def _get_client(agent_key: str) -> WorkbenchAgentClient:
    if agent_key not in AGENT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Unknown agent: {agent_key}")
    if agent_key not in _AGENT_CLIENTS:
        _AGENT_CLIENTS[agent_key] = WorkbenchAgentClient(agent_key)
    return _AGENT_CLIENTS[agent_key]


class SessionCreate(BaseModel):
    agent_key: str = "student_agent"


class ChatMessageSend(BaseModel):
    agent_key: str = "student_agent"
    content: str
    lang: str = "vi"


@router.get("/agents")
def list_agents() -> list[str]:
    return list(AGENT_REGISTRY.keys())


@router.get("/sessions")
def list_sessions(agent_key: str = "student_agent") -> list[dict[str, Any]]:
    sessions = chat_service.list_chat_sessions(agent_key)
    if not sessions:
        chat_service.create_chat_session(agent_key)
        sessions = chat_service.list_chat_sessions(agent_key)
    return sessions


@router.post("/sessions")
def create_session(body: SessionCreate) -> dict[str, Any]:
    if body.agent_key not in AGENT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Unknown agent: {body.agent_key}")
    return chat_service.create_chat_session(body.agent_key)


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str) -> dict[str, Any]:
    proposal_service.delete_proposals_for_session(session_id)
    chat_service.delete_chat_session(session_id)
    return {"deleted": True, "session_id": session_id}


@router.get("/sessions/{session_id}/messages")
def get_session_messages(session_id: str) -> dict[str, Any]:
    return {
        "session_id": session_id,
        "messages": chat_service.get_chat_messages(session_id),
        "pending_proposals": proposal_service.list_pending_proposals(session_id=session_id),
    }


@router.post("/sessions/{session_id}/messages")
def send_message(session_id: str, body: ChatMessageSend) -> dict[str, Any]:
    text = body.content.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message content cannot be empty.")

    prior_msgs = chat_service.get_chat_messages(session_id)
    chat_service.append_chat_message(session_id, "user", text)

    proposal_service.set_active_session_id(session_id)
    try:
        client = _get_client(body.agent_key)
        result = client.send_message(
            session_id=session_id,
            user_text=memory_service.inject_context_into_prompt(text, lang=body.lang),
            prior_messages=prior_msgs,
        )
        reply = result["reply"]
        tools_used = result["tools_used"]
    except Exception as exc:
        reply = f"⚠️ Error: `{exc}`"
        tools_used = []
    finally:
        proposal_service.set_active_session_id(None)

    chat_service.append_chat_message(
        session_id,
        "assistant",
        reply,
        tools_used=tools_used,
    )

    return {
        "reply": reply,
        "tools_used": tools_used,
        "pending_proposals": proposal_service.list_pending_proposals(session_id=session_id),
    }