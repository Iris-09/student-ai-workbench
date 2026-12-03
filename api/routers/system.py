from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from src.config import (
    APP_LANGUAGE,
    APP_TZ,
    MODEL_FALLBACK_CHAIN,
    STUDENT_AGENT_MODEL,
    USER_NAME,
)
from src.handoff import handoff_service
from src.services import (
    calendar_service,
    gmail_service,
    memory_service,
    proposal_service,
    quick_note_service,
    search_service,
    workspace_service,
)

router = APIRouter()


class QuickNoteCreate(BaseModel):
    content: str


@router.get("/status")
def get_system_status() -> dict[str, Any]:
    now_dt = datetime.now(APP_TZ)
    cal_status = calendar_service.get_calendar_connection_status()
    gmail_status = gmail_service.get_gmail_connection_status()
    inbox_files = handoff_service.list_inbox_files()
    workspaces = workspace_service.list_workspaces()
    prefs = memory_service.get_prefs()

    return {
        "user_name": USER_NAME,
        "default_language": APP_LANGUAGE,
        "server_time": now_dt.isoformat(),
        "has_google_api_key": bool(os.getenv("GOOGLE_API_KEY", "").strip()),
        "student_model": STUDENT_AGENT_MODEL,
        "subject_fallback_chain": MODEL_FALLBACK_CHAIN,
        "focus_mode": bool(prefs.get("focus_mode", False)),
        "workspace_count": len(workspaces),
        "handoff_inbox_count": len(inbox_files),
        "calendar": cal_status,
        "gmail": gmail_status,
    }


@router.get("/search")
def global_search(q: str = Query(..., min_length=1)) -> dict[str, Any]:
    results = search_service.global_search(q.strip())
    total = sum(len(v) for v in results.values())
    return {"query": q.strip(), "total": total, "results": results}


# --- Quick Capture ---
@router.get("/quick-notes")
def list_quick_notes(status: str = "inbox") -> list[dict[str, Any]]:
    return quick_note_service.list_quick_notes(status=status)


@router.post("/quick-notes")
def add_quick_note(body: QuickNoteCreate) -> dict[str, Any]:
    text = body.content.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Quick note content cannot be empty.")
    return quick_note_service.add_quick_note(text)


@router.delete("/quick-notes/{note_id}")
def delete_quick_note(note_id: int) -> dict[str, Any]:
    quick_note_service.delete_quick_note(note_id)
    return {"deleted": True, "id": note_id}


# --- 1-Click Approval Proposals ---
@router.get("/proposals")
def list_pending_proposals(session_id: str | None = None) -> list[dict[str, Any]]:
    return proposal_service.list_pending_proposals(session_id=session_id)


@router.post("/proposals/{proposal_id}/approve")
def approve_proposal(proposal_id: str) -> dict[str, Any]:
    try:
        return proposal_service.approve_proposal(proposal_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/proposals/{proposal_id}/dismiss")
def dismiss_proposal(proposal_id: str) -> dict[str, Any]:
    ok = proposal_service.dismiss_proposal(proposal_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Proposal '{proposal_id}' not found.")
    return {"dismissed": True, "id": proposal_id}