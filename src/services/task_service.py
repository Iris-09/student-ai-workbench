from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from src.config import APP_TZ, now_iso
from src.db.connection import db_session
from src.services.workspace_service import (
    ConfirmationRequiredError,
    ValidationError,
    get_workspace,
    log_audit,
)

VALID_PRIORITIES = ("low", "medium", "high", "urgent")
VALID_STATUSES = ("todo", "in_progress", "done", "blocked")
IMPORTANT_PRIORITIES = ("high", "urgent")


def normalize_deadline(deadline: str | None) -> str | None:
    """
    Kiem tra va chuan hoa deadline ve dinh dang ISO-8601 kem mui gio +07:00.
    Ho tro: 'YYYY-MM-DD' (mac dinh 23:59:00+07:00) hoac 'YYYY-MM-DD HH:MM' / ISO-8601 day du.
    """
    if deadline is None:
        return None
    text = deadline.strip()
    if not text:
        return None

    try:
        if len(text) == 10:
            parsed_date = date.fromisoformat(text)
            dt = datetime(
                parsed_date.year,
                parsed_date.month,
                parsed_date.day,
                23,
                59,
                0,
                tzinfo=APP_TZ,
            )
            return dt.isoformat(timespec="seconds")

        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=APP_TZ)
        else:
            dt = dt.astimezone(APP_TZ)
        return dt.isoformat(timespec="seconds")
    except ValueError as exc:
        raise ValidationError(
            f"Định dạng deadline '{deadline}' không hợp lệ. "
            "Hãy dùng chuẩn 'YYYY-MM-DD' (vd: 2026-12-10) hoặc 'YYYY-MM-DDTHH:MM:SS+07:00'."
        ) from exc


def _validate_priority(priority: str) -> str:
    cleaned = (priority or "").strip().lower()
    if cleaned not in VALID_PRIORITIES:
        raise ValidationError(
            f"Mức ưu tiên '{priority}' không hợp lệ. "
            f"Chỉ chấp nhận một trong: {', '.join(VALID_PRIORITIES)}."
        )
    return cleaned


def _validate_status(status: str) -> str:
    cleaned = (status or "").strip().lower()
    if cleaned not in VALID_STATUSES:
        raise ValidationError(
            f"Trạng thái '{status}' không hợp lệ. "
            f"Chỉ chấp nhận một trong: {', '.join(VALID_STATUSES)}."
        )
    return cleaned


def _validate_estimated_hours(hours: float | None) -> float | None:
    if hours is None:
        return None
    if isinstance(hours, bool) or not isinstance(hours, (int, float)) or hours <= 0:
        raise ValidationError("estimated_hours phải là số dương lớn hơn 0.")
    return float(hours)


def _get_task_with_workspace_guard(conn, workspace_id: str, task_id: int) -> dict[str, Any]:
    """
    Lay task theo task_id va kiem tra bat buoc task phai thuoc dung workspace_id.
    Ngan chan thao tac nham sang workspace khac (Context Isolation o backend).
    """
    row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        raise ValidationError(f"Không tìm thấy task có ID = {task_id}.")

    task = dict(row)
    if task["workspace_id"] != workspace_id:
        raise ValidationError(
            f"Từ chối thao tác: Task #{task_id} KHÔNG thuộc workspace '{workspace_id}'. "
            "Vui lòng xác nhận lại đúng workspace của task này trước khi thực hiện."
        )
    return task


def create_task(
    workspace_id: str,
    title: str,
    description: str | None = None,
    priority: str = "medium",
    deadline: str | None = None,
    estimated_hours: float | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Tao task moi sau khi kiem tra workspace_id va toan bo du lieu dau vao."""
    ws = get_workspace(workspace_id, db_path=db_path)

    cleaned_title = (title or "").strip()
    if not cleaned_title:
        raise ValidationError("Tiêu đề task (title) không được để trống.")

    valid_priority = _validate_priority(priority)
    valid_deadline = normalize_deadline(deadline)
    valid_hours = _validate_estimated_hours(estimated_hours)
    cleaned_desc = description.strip() if isinstance(description, str) and description.strip() else None
    timestamp = now_iso()

    with db_session(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (
                workspace_id, title, description, priority, status,
                estimated_hours, deadline, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, 'todo', ?, ?, ?, ?)
            """,
            (
                ws["id"],
                cleaned_title,
                cleaned_desc,
                valid_priority,
                valid_hours,
                valid_deadline,
                timestamp,
                timestamp,
            ),
        )
        new_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (new_id,)).fetchone()
        return dict(row)


def list_tasks(
    workspace_id: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Liet ke task, co the loc theo workspace_id, status va priority."""
    clauses: list[str] = []
    params: list[Any] = []

    if workspace_id is not None and workspace_id.strip():
        ws = get_workspace(workspace_id, db_path=db_path)
        clauses.append("workspace_id = ?")
        params.append(ws["id"])

    if status is not None and status.strip():
        clauses.append("status = ?")
        params.append(_validate_status(status))

    if priority is not None and priority.strip():
        clauses.append("priority = ?")
        params.append(_validate_priority(priority))

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT *
        FROM tasks
        {where_sql}
        ORDER BY
            CASE WHEN status = 'done' THEN 1 ELSE 0 END,
            CASE WHEN deadline IS NULL THEN 1 ELSE 0 END,
            deadline ASC,
            id ASC
    """

    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def update_task(
    workspace_id: str,
    task_id: int,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    deadline: str | None = None,
    estimated_hours: float | None = None,
    confirm_deadline_overwrite: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Sua thong tin task thuoc dung workspace_id.
    Chan ghi de deadline chinh thuc neu chua co confirm_deadline_overwrite=True.
    """
    ws = get_workspace(workspace_id, db_path=db_path)

    with db_session(db_path) as conn:
        current = _get_task_with_workspace_guard(conn, ws["id"], task_id)

        updates: dict[str, Any] = {}
        deadline_overwritten = False

        if title is not None:
            cleaned_title = title.strip()
            if not cleaned_title:
                raise ValidationError("Tiêu đề task mới không được để trống.")
            updates["title"] = cleaned_title

        if description is not None:
            updates["description"] = description.strip() or None

        if priority is not None:
            updates["priority"] = _validate_priority(priority)

        if status is not None:
            updates["status"] = _validate_status(status)

        if estimated_hours is not None:
            updates["estimated_hours"] = _validate_estimated_hours(estimated_hours)

        if deadline is not None:
            new_deadline = normalize_deadline(deadline)
            old_deadline = current["deadline"]
            if old_deadline and new_deadline != old_deadline and not confirm_deadline_overwrite:
                raise ConfirmationRequiredError(
                    f"Task #{task_id} ('{current['title']}') đã có deadline chính thức là "
                    f"'{old_deadline}'. Cần người dùng xác nhận đồng ý trước khi ghi đè sang '{new_deadline}'."
                )
            if old_deadline and new_deadline != old_deadline:
                deadline_overwritten = True
            updates["deadline"] = new_deadline

        if not updates:
            raise ValidationError("Không có trường thông tin nào được cung cấp để cập nhật.")

        updates["updated_at"] = now_iso()
        set_clause = ", ".join(f"{col} = ?" for col in updates)
        values = list(updates.values()) + [task_id, ws["id"]]

        conn.execute(
            f"UPDATE tasks SET {set_clause} WHERE id = ? AND workspace_id = ?",
            values,
        )

        if deadline_overwritten:
            log_audit(
                conn,
                actor="student_agent",
                action="task.overwrite_deadline",
                workspace_id=ws["id"],
                approved_by_user=True,
                details={
                    "task_id": task_id,
                    "old_deadline": current["deadline"],
                    "new_deadline": updates["deadline"],
                },
            )

        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row)


def complete_task(
    workspace_id: str,
    task_id: int,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Danh dau hoan thanh 1 task thuoc dung workspace_id."""
    return update_task(
        workspace_id=workspace_id,
        task_id=task_id,
        status="done",
        db_path=db_path,
    )


def delete_task(
    workspace_id: str,
    task_id: int,
    confirm_important_delete: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Xoa task thuoc dung workspace_id.
    Bat buoc confirm_important_delete=True doi voi task co muc uu tien high/urgent.
    """
    ws = get_workspace(workspace_id, db_path=db_path)

    with db_session(db_path) as conn:
        current = _get_task_with_workspace_guard(conn, ws["id"], task_id)

        if current["priority"] in IMPORTANT_PRIORITIES and not confirm_important_delete:
            raise ConfirmationRequiredError(
                f"Task #{task_id} ('{current['title']}') có mức ưu tiên quan trọng "
                f"('{current['priority']}'). Cần người dùng xác nhận rõ ràng trước khi xóa."
            )

        conn.execute(
            "DELETE FROM tasks WHERE id = ? AND workspace_id = ?",
            (task_id, ws["id"]),
        )
        log_audit(
            conn,
            actor="student_agent",
            action="task.delete",
            workspace_id=ws["id"],
            approved_by_user=confirm_important_delete or (current["priority"] not in IMPORTANT_PRIORITIES),
            details={
                "task_id": task_id,
                "title": current["title"],
                "priority": current["priority"],
            },
        )
        return {"deleted_task_id": task_id, "workspace_id": ws["id"], "title": current["title"]}


def get_upcoming_tasks(
    days: int = 7,
    workspace_id: str | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Lay cac task chua hoan thanh co deadline trong vong `days` ngay toi."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValidationError("Tham số days phải là số nguyên lớn hơn hoặc bằng 1.")

    tasks = list_tasks(workspace_id=workspace_id, db_path=db_path)
    now_dt = datetime.now(APP_TZ)
    limit_dt = now_dt + timedelta(days=days)
    upcoming: list[dict[str, Any]] = []

    for t in tasks:
        if t["status"] == "done" or not t["deadline"]:
            continue
        try:
            dl_dt = datetime.fromisoformat(t["deadline"]).astimezone(APP_TZ)
        except ValueError:
            continue
        if now_dt <= dl_dt <= limit_dt:
            upcoming.append(t)

    return upcoming


def get_overdue_tasks(
    workspace_id: str | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Lay cac task chua hoan thanh nhung da qua han so voi thoi diem hien tai."""
    tasks = list_tasks(workspace_id=workspace_id, db_path=db_path)
    now_dt = datetime.now(APP_TZ)
    overdue: list[dict[str, Any]] = []

    for t in tasks:
        if t["status"] == "done" or not t["deadline"]:
            continue
        try:
            dl_dt = datetime.fromisoformat(t["deadline"]).astimezone(APP_TZ)
        except ValueError:
            continue
        if dl_dt < now_dt:
            overdue.append(t)

    return overdue