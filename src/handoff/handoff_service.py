from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import ValidationError as PydanticValidationError

from src.config import (
    APP_TZ,
    HANDOFF_INBOX_DIR,
    HANDOFF_PROCESSED_DIR,
    HANDOFF_REJECTED_DIR,
    ensure_data_dirs,
    now_iso,
)
from src.db.connection import db_session
from src.handoff.schema import ProjectUpdateReport
from src.services import task_service, workspace_service
from src.services.workspace_service import (
    ValidationError,
    WorkspaceNotFoundError,
    get_workspace,
    log_audit,
)


def _resolve_safe_inbox_file(filename: str, inbox_dir: Path) -> Path:
    """Khoa duong dan: chi cho phep doc file .json nam trong thu muc inbox."""
    cleaned = (filename or "").strip()
    if not cleaned:
        raise ValidationError("Tên file báo cáo không được để trống.")

    inbox_root = inbox_dir.resolve()
    target = (inbox_root / cleaned).resolve()

    if not target.is_relative_to(inbox_root) or target == inbox_root:
        raise ValidationError(
            f"Đường dẫn '{filename}' không hợp lệ. Chỉ cho phép đọc file nằm trực tiếp trong inbox."
        )
    if target.suffix.lower() != ".json":
        raise ValidationError("Chỉ chấp nhận file báo cáo định dạng .json.")
    if not target.exists() or not target.is_file():
        raise ValidationError(f"Không tìm thấy file '{cleaned}' trong thư mục inbox.")

    return target


def _move_file_safely(src_file: Path, dest_dir: Path) -> Path:
    """Di chuyen file sang thu muc dich, tu them hau to thoi gian neu bi trung ten."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / src_file.name
    if dest_path.exists():
        stamp = datetime.now(APP_TZ).strftime("%Y%m%d_%H%M%S")
        dest_path = dest_dir / f"{src_file.stem}_{stamp}{src_file.suffix}"
    shutil.move(str(src_file), str(dest_path))
    return dest_path


def _record_rejection_audit(
    reason: str,
    details: dict[str, Any],
    workspace_id: str | None = None,
    db_path: Path | None = None,
) -> None:
    """Ghi vet bao cao bi tu choi vao audit_logs (an toan ngay ca khi workspace_id khong hop le)."""
    with db_session(db_path) as conn:
        log_audit(
            conn,
            actor="student_agent",
            action="handoff.rejected",
            workspace_id=workspace_id,
            approved_by_user=False,
            details={"reason": reason, **details},
        )


def list_inbox_files(inbox_dir: Path | None = None) -> list[str]:
    """Liet ke danh sach cac file .json dang cho xu ly trong thu muc inbox."""
    ensure_data_dirs()
    target_dir = inbox_dir or HANDOFF_INBOX_DIR
    if not target_dir.exists():
        return []
    return sorted(f.name for f in target_dir.glob("*.json") if f.is_file())


def import_project_update_data(
    raw_data: dict[str, Any] | str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Xac thuc va nhap mot bao cao JSON Project Update vao workbench.db.
    - Chi cap nhat dung workspace_id duoc khai bao.
    - Chong nhap trung bang report_id.
    - Tu dong tao task moi tu next_actions va danh dau xong cac completed_tasks khop tieu de.
    """
    # 1. Phan tich JSON neu dau vao la chuoi
    if isinstance(raw_data, str):
        try:
            payload_dict = json.loads(raw_data)
        except json.JSONDecodeError as exc:
            msg = f"JSON sai cú pháp tại dòng {exc.lineno}, cột {exc.colno}: {exc.msg}"
            _record_rejection_audit(msg, {"stage": "json_decode"}, db_path=db_path)
            raise ValidationError(msg) from exc
    elif isinstance(raw_data, dict):
        payload_dict = raw_data
    else:
        raise ValidationError("Dữ liệu báo cáo phải là chuỗi JSON hoặc dictionary.")

    # 2. Kiem duyet bang Pydantic Schema
    try:
        report = ProjectUpdateReport.model_validate(payload_dict)
    except PydanticValidationError as exc:
        errors_summary = "; ".join(
            f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        )
        msg = f"Báo cáo không đúng chuẩn schema: {errors_summary}"
        _record_rejection_audit(
            msg,
            {"stage": "pydantic_validation"},
            workspace_id=str(payload_dict.get("workspace_id")) if isinstance(payload_dict, dict) else None,
            db_path=db_path,
        )
        raise ValidationError(msg) from exc

    # 3. Kiem tra workspace_id phai ton tai trong Project Registry
    try:
        ws = get_workspace(report.workspace_id, db_path=db_path)
    except WorkspaceNotFoundError as exc:
        _record_rejection_audit(
            str(exc),
            {"stage": "workspace_lookup", "report_id": report.report_id},
            workspace_id=report.workspace_id,
            db_path=db_path,
        )
        raise

    timestamp = now_iso()
    normalized_json = report.model_dump_json()

    # 4. Thuc hien giao dich SQLite (toan ven: loi giua chung se rollback toan bo)
    with db_session(db_path) as conn:
        # 4a. Chong nhap trung report_id
        existing_log = conn.execute(
            "SELECT report_id, imported_at FROM handoff_logs WHERE report_id = ?",
            (report.report_id,),
        ).fetchone()
        if existing_log is not None:
            msg = (
                f"Từ chối nhập trùng: report_id '{report.report_id}' "
                f"đã được nhập trước đó lúc {existing_log['imported_at']}."
            )
            log_audit(
                conn,
                actor="student_agent",
                action="handoff.duplicate_rejected",
                workspace_id=ws["id"],
                approved_by_user=False,
                details={"report_id": report.report_id},
            )
            raise ValidationError(msg)

        # 4b. Cap nhat progress_percent cho dung workspace_id (chi khi bao cao co cung cap)
        if report.progress_percent is not None:
            conn.execute(
                "UPDATE workspaces SET progress_percent = ?, updated_at = ? WHERE id = ?",
                (report.progress_percent, timestamp, ws["id"]),
            )
        else:
            conn.execute(
                "UPDATE workspaces SET updated_at = ? WHERE id = ?",
                (timestamp, ws["id"]),
            )

        # 4c. Cap nhat hoac tao moi milestone trong dung workspace_id
        existing_ms = conn.execute(
            """
            SELECT id FROM milestones
            WHERE workspace_id = ? AND lower(title) = lower(?)
            """,
            (ws["id"], report.milestone),
        ).fetchone()

        completed_at = timestamp if report.status == "completed" else None
        if existing_ms is not None:
            milestone_id = existing_ms["id"]
            conn.execute(
                """
                UPDATE milestones
                SET status = ?, completed_at = COALESCE(?, completed_at)
                WHERE id = ? AND workspace_id = ?
                """,
                (report.status, completed_at, milestone_id, ws["id"]),
            )
        else:
            ms_cursor = conn.execute(
                """
                INSERT INTO milestones (workspace_id, title, status, due_date, completed_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    ws["id"],
                    report.milestone,
                    report.status,
                    report.suggested_deadlines[0] if report.suggested_deadlines else None,
                    completed_at,
                    timestamp,
                ),
            )
            milestone_id = ms_cursor.lastrowid

        # 4d. Danh dau hoan thanh cac task hien co khop ten trong completed_tasks
        completed_task_ids: list[int] = []
        for done_title in report.completed_tasks:
            matched = conn.execute(
                """
                SELECT id FROM tasks
                WHERE workspace_id = ? AND lower(title) = lower(?) AND status != 'done'
                """,
                (ws["id"], done_title),
            ).fetchone()
            if matched is not None:
                conn.execute(
                    """
                    UPDATE tasks
                    SET status = 'done', milestone_id = COALESCE(milestone_id, ?), updated_at = ?
                    WHERE id = ? AND workspace_id = ?
                    """,
                    (milestone_id, timestamp, matched["id"], ws["id"]),
                )
                completed_task_ids.append(matched["id"])

        # 4e. Tao task moi tu next_actions (bo qua neu da co task chua xong trung ten trong workspace)
        created_tasks: list[dict[str, Any]] = []
        skipped_duplicate_actions: list[str] = []

        for action in report.next_actions:
            dup = conn.execute(
                """
                SELECT id FROM tasks
                WHERE workspace_id = ? AND lower(title) = lower(?) AND status != 'done'
                """,
                (ws["id"], action.title),
            ).fetchone()
            if dup is not None:
                skipped_duplicate_actions.append(action.title)
                continue

            t_cursor = conn.execute(
                """
                INSERT INTO tasks (
                    workspace_id, milestone_id, title, description,
                    priority, status, estimated_hours, deadline,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'todo', ?, ?, ?, ?)
                """,
                (
                    ws["id"],
                    milestone_id,
                    action.title,
                    action.description,
                    action.priority,
                    action.estimated_hours or report.estimated_hours,
                    action.suggested_deadline,
                    timestamp,
                    timestamp,
                ),
            )
            created_tasks.append(
                {
                    "id": t_cursor.lastrowid,
                    "title": action.title,
                    "priority": action.priority,
                    "deadline": action.suggested_deadline,
                }
            )

        # 4f. Luu lich su vao handoff_logs va audit_logs
        conn.execute(
            """
            INSERT INTO handoff_logs (
                report_id, workspace_id, source_agent, milestone,
                progress_percent, payload_json, import_status, error_message, imported_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'accepted', NULL, ?)
            """,
            (
                report.report_id,
                ws["id"],
                report.source_agent,
                report.milestone,
                report.progress_percent,
                normalized_json,
                timestamp,
            ),
        )

        log_audit(
            conn,
            actor="student_agent",
            action="handoff.imported",
            workspace_id=ws["id"],
            approved_by_user=True,
            details={
                "report_id": report.report_id,
                "milestone": report.milestone,
                "progress_percent": report.progress_percent,
                "created_tasks_count": len(created_tasks),
                "completed_matched_count": len(completed_task_ids),
            },
        )

    return {
        "report_id": report.report_id,
        "workspace_id": ws["id"],
        "workspace_name": ws["name"],
        "milestone": report.milestone,
        "milestone_status": report.status,
        "progress_percent": report.progress_percent,
        "matched_completed_task_ids": completed_task_ids,
        "created_tasks": created_tasks,
        "skipped_duplicate_actions": skipped_duplicate_actions,
        "blockers": report.blockers,
        "relevant_decisions": report.relevant_decisions,
        "imported_at": timestamp,
    }


def import_project_update_file(
    filename: str,
    db_path: Path | None = None,
    inbox_dir: Path | None = None,
    processed_dir: Path | None = None,
    rejected_dir: Path | None = None,
) -> dict[str, Any]:
    """
    Doc file JSON tu thu muc inbox, nhap vao SQLite va tu dong di chuyen file:
    - Hop le -> chuyen sang processed/
    - Loi -> chuyen sang rejected/ va nem ValidationError kem ly do cu the
    """
    ensure_data_dirs()
    in_dir = inbox_dir or HANDOFF_INBOX_DIR
    ok_dir = processed_dir or HANDOFF_PROCESSED_DIR
    err_dir = rejected_dir or HANDOFF_REJECTED_DIR

    src_file = _resolve_safe_inbox_file(filename, in_dir)

    try:
        raw_text = src_file.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationError(f"Không thể đọc file '{src_file.name}': {exc}") from exc

    try:
        result = import_project_update_data(raw_text, db_path=db_path)
    except ValidationError:
        moved_rejected = _move_file_safely(src_file, err_dir)
        raise ValidationError(
            f"File '{src_file.name}' không hợp lệ và đã được chuyển sang '{moved_rejected.parent.name}/{moved_rejected.name}'. "
            "Vui lòng kiểm tra lại định dạng báo cáo."
        )

    moved_processed = _move_file_safely(src_file, ok_dir)
    result["processed_file"] = str(moved_processed)
    return result


def get_project_status(
    workspace_id: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Tong hop trang thai chi tiet cua 1 workspace (milestones, tasks, bao cao handoff gan nhat)."""
    ws = get_workspace(workspace_id, db_path=db_path)
    tasks = task_service.list_tasks(workspace_id=ws["id"], db_path=db_path)

    with db_session(db_path) as conn:
        milestones = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, status, due_date, completed_at FROM milestones WHERE workspace_id = ? ORDER BY id DESC",
                (ws["id"],),
            ).fetchall()
        ]
        recent_reports = [
            dict(r)
            for r in conn.execute(
                """
                SELECT report_id, source_agent, milestone, progress_percent, import_status, imported_at
                FROM handoff_logs
                WHERE workspace_id = ?
                ORDER BY imported_at DESC
                LIMIT 5
                """,
                (ws["id"],),
            ).fetchall()
        ]

    return {
        "workspace": ws,
        "milestones": milestones,
        "task_summary": {
            "total": len(tasks),
            "todo": sum(1 for t in tasks if t["status"] == "todo"),
            "in_progress": sum(1 for t in tasks if t["status"] == "in_progress"),
            "done": sum(1 for t in tasks if t["status"] == "done"),
            "blocked": sum(1 for t in tasks if t["status"] == "blocked"),
        },
        "open_tasks": [t for t in tasks if t["status"] != "done"],
        "recent_handoff_reports": recent_reports,
    }


def export_project_update_template(
    workspace_id: str,
    milestone: str = "Ten Milestone Hien Tai",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Tao khung JSON bao cao chuan (template) cho 1 workspace de Coding/Subject Agent dien thong tin."""
    ws = get_workspace(workspace_id, db_path=db_path)
    stamp = datetime.now(APP_TZ).strftime("%Y%m%d_%H%M%S")
    open_tasks = [
        t["title"]
        for t in task_service.list_tasks(workspace_id=ws["id"], db_path=db_path)
        if t["status"] != "done"
    ]

    return {
        "schema_version": "1.0",
        "report_id": f"rep_{ws['id']}_{stamp}",
        "workspace_id": ws["id"],
        "project_name": ws["name"],
        "source_agent": "antigravity_coding_agent" if ws["type"] == "project" else "subject_agent",
        "updated_at": now_iso(),
        "milestone": milestone,
        "status": "in_progress",
        "progress_percent": ws["progress_percent"],
        "completed_tasks": [],
        "next_actions": open_tasks[:3],
        "blockers": [],
        "estimated_hours": None,
        "suggested_deadlines": [],
        "relevant_decisions": [],
    }


def generate_weekly_report(
    days: int = 7,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Tao bao cao tong hop cong viec va tien do trong tuan cho tat ca workspace."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValidationError("Tham số days phải là số nguyên lớn hơn hoặc bằng 1.")

    now_dt = datetime.now(APP_TZ)
    since_iso = (now_dt - timedelta(days=days)).isoformat(timespec="seconds")

    overview = workspace_service.get_all_workspaces_overview(db_path=db_path)
    upcoming = task_service.get_upcoming_tasks(days=days, db_path=db_path)
    overdue = task_service.get_overdue_tasks(db_path=db_path)

    with db_session(db_path) as conn:
        recent_handoffs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT report_id, workspace_id, source_agent, milestone, progress_percent, imported_at
                FROM handoff_logs
                WHERE imported_at >= ? AND import_status = 'accepted'
                ORDER BY imported_at DESC
                """,
                (since_iso,),
            ).fetchall()
        ]
        recently_completed = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, workspace_id, title, updated_at
                FROM tasks
                WHERE status = 'done' AND updated_at >= ?
                ORDER BY updated_at DESC
                """,
                (since_iso,),
            ).fetchall()
        ]

    return {
        "generated_at": now_iso(),
        "window_days": days,
        "workspaces_overview": overview,
        "recently_completed_tasks": recently_completed,
        "upcoming_deadlines": upcoming,
        "overdue_tasks": overdue,
        "recent_handoff_updates": recent_handoffs,
    }