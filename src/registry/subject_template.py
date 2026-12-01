from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import SUBJECT_TEMPLATE_DIR, WORKSPACES_DIR, now_iso
from src.db.connection import db_session
from src.db.migrate import run_migrations
from src.services.workspace_service import ValidationError


def _render_template(text: str, workspace_id: str, subject_name: str) -> str:
    return (
        text.replace("{{WORKSPACE_ID}}", workspace_id)
        .replace("{{SUBJECT_NAME}}", subject_name)
    )


def create_subject_workspace(
    workspace_id: str,
    subject_name: str,
    description: str | None = None,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Khoi tao mot Subject Workspace tu template va dang ky vao Project Registry (idempotent).
    Khong ghi de subject_profile.json hoac instructions.md neu da ton tai.
    """
    cleaned_id = (workspace_id or "").strip()
    cleaned_name = (subject_name or "").strip()

    if not cleaned_id or any(ch in cleaned_id for ch in ("/", "\\", "..", " ")):
        raise ValidationError(
            "workspace_id không hợp lệ (không được chứa khoảng trắng hoặc ký tự đường dẫn)."
        )
    if not cleaned_name:
        raise ValidationError("subject_name không được để trống.")

    run_migrations(db_path)

    root_dir = (workspaces_root or WORKSPACES_DIR).resolve()
    ws_dir = (root_dir / cleaned_id).resolve()
    if not ws_dir.is_relative_to(root_dir):
        raise ValidationError("Đường dẫn workspace vượt ra ngoài thư mục cho phép.")

    # 1. Tao cau truc thu muc chuan cua 1 Subject Workspace
    for sub in ("sources", "confirmed_notes", "exercises"):
        (ws_dir / sub).mkdir(parents=True, exist_ok=True)

    # 2. Sinh file subject_profile.json va instructions.md tu template (khong ghi de file cu)
    created_files: list[str] = []
    for tpl_name in ("subject_profile.json", "instructions.md"):
        tpl_path = SUBJECT_TEMPLATE_DIR / tpl_name
        if not tpl_path.exists():
            raise FileNotFoundError(f"Không tìm thấy file template: {tpl_path}")

        dest_path = ws_dir / tpl_name
        if not dest_path.exists():
            raw = tpl_path.read_text(encoding="utf-8")
            rendered = _render_template(raw, cleaned_id, cleaned_name)
            dest_path.write_text(rendered, encoding="utf-8")
            created_files.append(tpl_name)

    # 3. Dang ky hoac dong bo workspace_location vao bang workspaces trong workbench.db
    timestamp = now_iso()
    desc_text = description or f"Workspace học tập chuyên biệt cho môn {cleaned_name}."
    with db_session(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM workspaces WHERE id = ?",
            (cleaned_id,),
        ).fetchone()

        if existing is None:
            conn.execute(
                """
                INSERT INTO workspaces (
                    id, name, type, description, status,
                    deadline, progress_percent, workspace_location,
                    created_at, updated_at
                )
                VALUES (?, ?, 'subject', ?, 'active', NULL, NULL, ?, ?, ?)
                """,
                (cleaned_id, cleaned_name, desc_text, str(ws_dir), timestamp, timestamp),
            )
            registry_action = "inserted"
        else:
            conn.execute(
                "UPDATE workspaces SET workspace_location = ?, updated_at = ? WHERE id = ?",
                (str(ws_dir), timestamp, cleaned_id),
            )
            registry_action = "existing_synced"

    profile = json.loads((ws_dir / "subject_profile.json").read_text(encoding="utf-8"))
    return {
        "workspace_id": cleaned_id,
        "subject_name": profile.get("subject_name", cleaned_name),
        "workspace_dir": str(ws_dir),
        "created_files": created_files,
        "registry_action": registry_action,
    }


if __name__ == "__main__":
    result = create_subject_workspace(
        workspace_id="course_main_subject",
        subject_name="Môn học chuyên ngành (Chưa cấu hình tên)",
    )
    print("Da khoi tao Subject Workspace thanh cong:")
    print(json.dumps(result, ensure_ascii=False, indent=2))