from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services import gmail_service, memory_service

router = APIRouter()
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"


class ProfileUpdate(BaseModel):
    content: str


class MemoryCreate(BaseModel):
    content: str
    category: str = "general"


class FocusModeUpdate(BaseModel):
    enabled: bool


class GmailConnectBody(BaseModel):
    label: str = ""


class ApiKeyUpdate(BaseModel):
    google_api_key: str


@router.get("/profile")
def get_profile(lang: str = "vi") -> dict[str, str]:
    return {"content": memory_service.get_profile(lang=lang)}


@router.put("/profile")
def save_profile(body: ProfileUpdate) -> dict[str, Any]:
    memory_service.save_profile(body.content)
    return {"saved": True}


@router.get("/items")
def list_memories() -> list[dict[str, Any]]:
    return memory_service.list_memories()


@router.post("/items")
def add_memory(body: MemoryCreate) -> dict[str, Any]:
    try:
        return memory_service.add_memory(body.content, category=body.category, source="user")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/items/{memory_id}")
def delete_memory(memory_id: str) -> dict[str, Any]:
    ok = memory_service.delete_memory(memory_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Memory item not found.")
    return {"deleted": True, "id": memory_id}


@router.put("/focus-mode")
def set_focus_mode(body: FocusModeUpdate) -> dict[str, Any]:
    return memory_service.set_focus_mode(body.enabled)


# --- Gmail Multi-Account OAuth ---
@router.post("/gmail/connect")
def connect_gmail(body: GmailConnectBody) -> dict[str, Any]:
    try:
        added = gmail_service.connect_gmail_account(body.label)
        return {"connected": added, "status": gmail_service.get_gmail_connection_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/gmail/{account_id}")
def disconnect_gmail(account_id: str) -> dict[str, Any]:
    gmail_service.disconnect_gmail_account(account_id)
    return gmail_service.get_gmail_connection_status()


# --- Onboarding: Luu GOOGLE_API_KEY vao .env ---
@router.post("/settings/api-key")
def save_google_api_key(body: ApiKeyUpdate) -> dict[str, Any]:
    key = body.google_api_key.strip()
    if not key:
        raise HTTPException(status_code=400, detail="GOOGLE_API_KEY cannot be empty.")

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    replaced = False
    new_lines: list[str] = []
    for line in lines:
        if line.strip().startswith("GOOGLE_API_KEY="):
            new_lines.append(f"GOOGLE_API_KEY={key}")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f"GOOGLE_API_KEY={key}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    os.environ["GOOGLE_API_KEY"] = key
    return {"saved": True, "has_google_api_key": True}