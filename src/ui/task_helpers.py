from __future__ import annotations

import inspect
from typing import Any

from src.services import task_service


def update_task_from_ui(
    workspace_id: str,
    task_id: int,
    title: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    deadline: str | None = None,
) -> dict[str, Any]:
    """Cap nhat task tu giao dien UI (Kanban / Data Editor) qua task_service."""
    if status == "done" and title is None and priority is None and deadline is None:
        return task_service.complete_task(workspace_id, task_id)

    sig = inspect.signature(task_service.update_task)
    params = sig.parameters
    kwargs: dict[str, Any] = {}

    if "workspace_id" in params:
        kwargs["workspace_id"] = workspace_id
    if "task_id" in params:
        kwargs["task_id"] = task_id
    if title is not None and "title" in params:
        kwargs["title"] = title.strip()
    if priority is not None and "priority" in params:
        kwargs["priority"] = priority
    if status is not None and "status" in params:
        kwargs["status"] = status
    if deadline is not None and "deadline" in params:
        cleaned = deadline.strip()
        kwargs["deadline"] = cleaned if cleaned else None

    # Nguoi dung da chu dong thao tac & bam nut luu tren giao dien UI
    for confirm_key in ("confirmed_by_user", "confirm_deadline_change", "confirm"):
        if confirm_key in params:
            kwargs[confirm_key] = True

    return task_service.update_task(**kwargs)