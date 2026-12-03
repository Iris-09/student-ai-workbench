from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from src.services import calendar_service, task_service, workspace_service

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROPOSALS_DIR = PROJECT_ROOT / "data" / "proposals"
PROPOSALS_PATH = PROPOSALS_DIR / "proposals.json"

_ACTIVE_SESSION_ID: str | None = None


def set_active_session_id(session_id: str | None) -> None:
    """Gan session_id hien tai truoc khi goi Agent de tu dong gan vao cac de xuat."""
    global _ACTIVE_SESSION_ID
    _ACTIVE_SESSION_ID = session_id


def get_active_session_id() -> str | None:
    return _ACTIVE_SESSION_ID


def _ensure_dir() -> None:
    PROPOSALS_DIR.mkdir(parents=True, exist_ok=True)


def _load_all() -> list[dict[str, Any]]:
    _ensure_dir()
    if not PROPOSALS_PATH.exists():
        return []
    try:
        data = json.loads(PROPOSALS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_all(items: list[dict[str, Any]]) -> None:
    _ensure_dir()
    PROPOSALS_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def _resolve_workspace_id(workspace_id: str | None) -> str:
    """Chuan hoa workspace_id; neu Agent truyen ten workspace hoac rong thi tu khop."""
    workspaces = workspace_service.list_workspaces()
    if not workspaces:
        raise ValueError("Chưa có workspace nào. Hãy tạo ít nhất 1 workspace trước.")

    raw = (workspace_id or "").strip()
    by_id = {w["id"]: w["id"] for w in workspaces}
    if raw in by_id:
        return raw

    raw_low = raw.lower()
    for w in workspaces:
        if w["name"].strip().lower() == raw_low or raw_low in w["id"].lower():
            return w["id"]

    return workspaces[0]["id"]


def list_pending_proposals(session_id: str | None = None) -> list[dict[str, Any]]:
    """Tra ve danh sach cac de xuat dang cho duyet (co the loc theo session_id)."""
    pending = [it for it in _load_all() if it.get("status") == "pending"]
    if session_id is not None:
        return [it for it in pending if it.get("session_id") == session_id]
    return pending


def delete_proposals_for_session(session_id: str) -> int:
    """Xoa cac de xuat cho duyet thuoc ve mot phien chat khi nguoi dung xoa phien do."""
    items = _load_all()
    kept = [
        it
        for it in items
        if not (it.get("status") == "pending" and it.get("session_id") == session_id)
    ]
    removed = len(items) - len(kept)
    if removed > 0:
        _save_all(kept)
    return removed


def create_task_proposal(
    workspace_id: str,
    title: str,
    priority: str = "medium",
    deadline: str | None = None,
    reason: str = "",
    session_id: str | None = None,
) -> dict[str, Any]:
    """Tao de xuat them Task cho nguoi dung duyet 1 cham."""
    clean_title = (title or "").strip()
    if not clean_title:
        raise ValueError("Task title cannot be empty.")

    resolved_ws = _resolve_workspace_id(workspace_id)
    sid = session_id if session_id is not None else _ACTIVE_SESSION_ID
    prio = (priority or "medium").strip().lower()
    if prio not in {"low", "medium", "high", "urgent"}:
        prio = "medium"

    items = _load_all()
    for it in items:
        if (
            it.get("status") == "pending"
            and it.get("kind") == "create_task"
            and it.get("session_id") == sid
            and it.get("payload", {}).get("title", "").strip().lower() == clean_title.lower()
        ):
            return it

    proposal = {
        "id": uuid.uuid4().hex[:8],
        "session_id": sid,
        "kind": "create_task",
        "status": "pending",
        "reason": (reason or "").strip(),
        "payload": {
            "workspace_id": resolved_ws,
            "title": clean_title,
            "priority": prio,
            "deadline": (deadline or "").strip() or None,
        },
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    items.insert(0, proposal)
    _save_all(items)
    return proposal


def create_schedule_proposal(
    workspace_id: str,
    title: str,
    start_time: str,
    end_time: str,
    reason: str = "",
    session_id: str | None = None,
) -> dict[str, Any]:
    """Tao de xuat them Block lich cho nguoi dung duyet 1 cham."""
    clean_title = (title or "").strip()
    if not clean_title:
        raise ValueError("Event title cannot be empty.")
    if not (start_time or "").strip() or not (end_time or "").strip():
        raise ValueError("start_time and end_time are required.")

    resolved_ws = _resolve_workspace_id(workspace_id)
    sid = session_id if session_id is not None else _ACTIVE_SESSION_ID

    items = _load_all()
    for it in items:
        if (
            it.get("status") == "pending"
            and it.get("kind") == "create_schedule_block"
            and it.get("session_id") == sid
            and it.get("payload", {}).get("title", "").strip().lower() == clean_title.lower()
            and it.get("payload", {}).get("start_time") == start_time.strip()
        ):
            return it

    proposal = {
        "id": uuid.uuid4().hex[:8],
        "session_id": sid,
        "kind": "create_schedule_block",
        "status": "pending",
        "reason": (reason or "").strip(),
        "payload": {
            "workspace_id": resolved_ws,
            "title": clean_title,
            "start_time": start_time.strip(),
            "end_time": end_time.strip(),
        },
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    items.insert(0, proposal)
    _save_all(items)
    return proposal


def approve_proposal(proposal_id: str) -> dict[str, Any]:
    """Thuc thi de xuat (tao Task hoac Block lich) va danh dau da duyet."""
    items = _load_all()
    target = next((it for it in items if it.get("id") == proposal_id and it.get("status") == "pending"), None)
    if not target:
        raise ValueError(f"Proposal '{proposal_id}' not found or already processed.")

    payload = target["payload"]
    kind = target["kind"]

    if kind == "create_task":
        created = task_service.create_task(
            workspace_id=payload["workspace_id"],
            title=payload["title"],
            priority=payload.get("priority", "medium"),
            deadline=payload.get("deadline"),
        )
    elif kind == "create_schedule_block":
        cal_status = calendar_service.get_calendar_connection_status()
        created = calendar_service.create_schedule_block(
            workspace_id=payload["workspace_id"],
            title=payload["title"],
            start_time=payload["start_time"],
            end_time=payload["end_time"],
            sync_to_google=bool(cal_status.get("google_token_authorized")),
            confirmed_by_user=True,
        )
    else:
        raise ValueError(f"Unsupported proposal kind: {kind}")

    target["status"] = "approved"
    target["processed_at"] = datetime.now().isoformat(timespec="seconds")
    _save_all(items)
    return {"proposal": target, "created": created}


def dismiss_proposal(proposal_id: str) -> bool:
    """Bo qua de xuat."""
    items = _load_all()
    for it in items:
        if it.get("id") == proposal_id and it.get("status") == "pending":
            it["status"] = "dismissed"
            it["processed_at"] = datetime.now().isoformat(timespec="seconds")
            _save_all(items)
            return True
    return False