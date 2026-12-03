from __future__ import annotations

import inspect
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.handoff import handoff_service
from src.services import task_service
from src.ui.task_helpers import update_task_from_ui

router = APIRouter()


class TaskCreate(BaseModel):
    workspace_id: str
    title: str
    priority: str = "medium"
    deadline: str | None = None


class TaskUpdate(BaseModel):
    workspace_id: str
    title: str | None = None
    priority: str | None = None
    status: str | None = None
    deadline: str | None = None


def _safe_delete_task(workspace_id: str, task_id: int) -> None:
    fn = getattr(task_service, "delete_task", None)
    if fn is None:
        raise RuntimeError("task_service.delete_task is not available.")
    params = inspect.signature(fn).parameters
    kwargs = {"confirmed_by_user": True} if "confirmed_by_user" in params else {}
    if "workspace_id" in params:
        fn(workspace_id=workspace_id, task_id=task_id, **kwargs)
    else:
        fn(task_id, **kwargs)


@router.get("")
def list_tasks(
    workspace_id: str | None = None,
    status: str | None = None,
    priority: str | None = None,
) -> list[dict[str, Any]]:
    tasks = task_service.list_tasks(workspace_id=workspace_id, status=status)
    if priority:
        tasks = [t for t in tasks if t.get("priority") == priority]
    return tasks


@router.get("/upcoming")
def get_upcoming_tasks(days: int = 7) -> list[dict[str, Any]]:
    return task_service.get_upcoming_tasks(days=days)


@router.get("/overdue")
def get_overdue_tasks() -> list[dict[str, Any]]:
    return task_service.get_overdue_tasks()


@router.post("")
def create_task(body: TaskCreate) -> dict[str, Any]:
    if not body.title.strip():
        raise HTTPException(status_code=400, detail="Task title is required.")
    try:
        return task_service.create_task(
            workspace_id=body.workspace_id,
            title=body.title.strip(),
            priority=body.priority,
            deadline=body.deadline.strip() if body.deadline else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{task_id}")
def update_task(task_id: int, body: TaskUpdate) -> dict[str, Any]:
    try:
        update_task_from_ui(
            workspace_id=body.workspace_id,
            task_id=task_id,
            title=body.title,
            priority=body.priority,
            status=body.status,
            deadline=body.deadline,
        )
        return {"updated": True, "id": task_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{task_id}/complete")
def complete_task(task_id: int, workspace_id: str) -> dict[str, Any]:
    try:
        task_service.complete_task(workspace_id, task_id)
        return {"completed": True, "id": task_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/completed/clear")
def clear_completed_tasks(workspace_id: str | None = None) -> dict[str, Any]:
    done_tasks = [
        t
        for t in task_service.list_tasks(workspace_id=workspace_id, status=None)
        if t.get("status") == "done"
    ]
    removed = 0
    for t in done_tasks:
        try:
            _safe_delete_task(t["workspace_id"], int(t["id"]))
            removed += 1
        except Exception:
            pass
    return {"cleared": removed}


@router.delete("/{task_id}")
def delete_task(task_id: int, workspace_id: str) -> dict[str, Any]:
    try:
        _safe_delete_task(workspace_id, task_id)
        return {"deleted": True, "id": task_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Handoff Inbox ---
@router.get("/handoff/inbox")
def list_handoff_inbox() -> list[str]:
    return handoff_service.list_inbox_files()


@router.post("/handoff/import/{filename}")
def import_handoff_file(filename: str) -> dict[str, Any]:
    try:
        return handoff_service.import_project_update_file(filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc