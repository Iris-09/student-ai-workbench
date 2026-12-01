from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import APP_TZ, now_iso
from src.db.connection import db_session


class ServiceError(Exception):
    """Loi nghiep vu chung o tang backend."""


class ValidationError(ServiceError):
    """Loi du lieu dau vao khong hop le hoac vi pham co lap workspace."""


class WorkspaceNotFoundError(ValidationError):
    """Loi khi workspace_id khong ton tai trong Project Registry."""


class ConfirmationRequiredError(ServiceError):
    """Loi khi hanh dong nhay cam chua co xac nhan tu nguoi dung."""


def log_audit(
    conn,
    actor: str,
    action: str,
    workspace_id: str | None = None,
    approved_by_user: bool = False,
    details: dict[str, Any] | None = None,
) -> None:
    """Ghi vet hanh dong quan trong vao bang audit_logs."""
    conn.execute(
        """
        INSERT INTO audit_logs (timestamp, actor, action, workspace_id, approved_by_user, details_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            now_iso(),
            actor,
            action,
            workspace_id,
            1 if approved_by_user else 0,
            json.dumps(details or {}, ensure_ascii=False),
        ),
    )


def list_workspaces(db_path: Path | None = None) -> list[dict[str, Any]]:
    """Lay danh sach toan bo workspace trong Project Registry."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, name, type, description, status, deadline,
                   progress_percent, workspace_location, updated_at
            FROM workspaces
            ORDER BY id
            """
        ).fetchall()
        return [dict(row) for row in rows]


def get_workspace(workspace_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Kiem tra va tra ve thong tin 1 workspace. Bao loi neu workspace_id khong hop le."""
    cleaned_id = (workspace_id or "").strip()
    if not cleaned_id:
        raise ValidationError("workspace_id không được để trống.")

    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, name, type, description, status, deadline,
                   progress_percent, workspace_location, updated_at
            FROM workspaces
            WHERE id = ?
            """,
            (cleaned_id,),
        ).fetchone()

        if row is None:
            valid_rows = conn.execute("SELECT id FROM workspaces ORDER BY id").fetchall()
            valid_ids = [r["id"] for r in valid_rows]
            raise WorkspaceNotFoundError(
                f"Workspace '{cleaned_id}' không tồn tại. "
                f"Các workspace hợp lệ hiện có: {', '.join(valid_ids)}."
            )

        return dict(row)


def update_workspace_progress(
    workspace_id: str,
    progress_percent: int | None,
    confirmed_by_user: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Cap nhat thu cong progress_percent cho workspace (hoac dat None de bo trong).
    M1: Khong cho phep AI tu suy doan — chi cap nhat khi nguoi dung cung cap ro rang.
    """
    ws = get_workspace(workspace_id, db_path=db_path)

    if not confirmed_by_user:
        raise ConfirmationRequiredError(
            "Không được tự suy đoán progress_percent. "
            "Chỉ cập nhật tiến độ khi người dùng trực tiếp cung cấp con số hoặc yêu cầu để trống."
        )

    if progress_percent is not None:
        if isinstance(progress_percent, bool) or not isinstance(progress_percent, int):
            raise ValidationError("progress_percent phải là số nguyên từ 0 đến 100 (hoặc None).")
        if not (0 <= progress_percent <= 100):
            raise ValidationError("progress_percent phải nằm trong khoảng từ 0 đến 100.")

    updated_at = now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE workspaces
            SET progress_percent = ?, updated_at = ?
            WHERE id = ?
            """,
            (progress_percent, updated_at, ws["id"]),
        )
        log_audit(
            conn,
            actor="student_agent",
            action="workspace.update_progress",
            workspace_id=ws["id"],
            approved_by_user=True,
            details={
                "old_progress": ws["progress_percent"],
                "new_progress": progress_percent,
            },
        )

    return get_workspace(ws["id"], db_path=db_path)


def get_all_workspaces_overview(db_path: Path | None = None) -> list[dict[str, Any]]:
    """Tong hop tinh hinh cong viec cua tat ca workspace trong Project Registry."""
    workspaces = list_workspaces(db_path=db_path)
    now_dt = datetime.now(APP_TZ)
    overview: list[dict[str, Any]] = []

    with db_session(db_path) as conn:
        for ws in workspaces:
            tasks = conn.execute(
                """
                SELECT status, priority, deadline
                FROM tasks
                WHERE workspace_id = ?
                """,
                (ws["id"],),
            ).fetchall()

            counts = {"todo": 0, "in_progress": 0, "done": 0, "blocked": 0}
            overdue_count = 0
            nearest_deadline: str | None = None
            nearest_dt: datetime | None = None

            for t in tasks:
                status = t["status"]
                if status in counts:
                    counts[status] += 1

                if status != "done" and t["deadline"]:
                    try:
                        dl_dt = datetime.fromisoformat(t["deadline"]).astimezone(APP_TZ)
                        if dl_dt < now_dt:
                            overdue_count += 1
                        elif nearest_dt is None or dl_dt < nearest_dt:
                            nearest_dt = dl_dt
                            nearest_deadline = t["deadline"]
                    except ValueError:
                        pass

            overview.append(
                {
                    "workspace_id": ws["id"],
                    "name": ws["name"],
                    "type": ws["type"],
                    "status": ws["status"],
                    "progress_percent": ws["progress_percent"],
                    "total_tasks": len(tasks),
                    "todo": counts["todo"],
                    "in_progress": counts["in_progress"],
                    "done": counts["done"],
                    "blocked": counts["blocked"],
                    "overdue_tasks": overdue_count,
                    "nearest_upcoming_deadline": nearest_deadline,
                }
            )

    return overview