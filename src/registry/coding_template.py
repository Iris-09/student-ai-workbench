from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import CODING_TEMPLATE_DIR, HANDOFF_INBOX_DIR, PROJECT_ROOT, now_iso
from src.db.connection import db_session
from src.db.migrate import run_migrations
from src.services.workspace_service import ValidationError


def _render(text: str, mapping: dict[str, str]) -> str:
    rendered = text
    for key, value in mapping.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", value)
    return rendered


def init_coding_workspace(
    workspace_id: str,
    project_name: str,
    description: str,
    target_dir: Path | None = None,
    inbox_dir: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Khoi tao khung Coding Workspace cho Google Antigravity (khong ghi de file cu)
    va dong bo workspace_location vao Project Registry.
    """
    cleaned_id = (workspace_id or "").strip()
    cleaned_name = (project_name or "").strip()
    if not cleaned_id or any(ch in cleaned_id for ch in ("/", "\\", "..", " ")):
        raise ValidationError("workspace_id không hợp lệ.")
    if not cleaned_name:
        raise ValidationError("project_name không được để trống.")

    run_migrations(db_path)

    projects_root = PROJECT_ROOT.parent / "projects"
    ws_dir = (target_dir or (projects_root / cleaned_id)).resolve()
    handoff_dir = ws_dir / "handoff"
    ws_dir.mkdir(parents=True, exist_ok=True)
    handoff_dir.mkdir(parents=True, exist_ok=True)

    resolved_inbox = (inbox_dir or HANDOFF_INBOX_DIR).resolve()
    mapping = {
        "WORKSPACE_ID": cleaned_id,
        "PROJECT_NAME": cleaned_name,
        "DESCRIPTION": description.strip(),
        "WORKSPACE_DIR": str(ws_dir),
        "WORKBENCH_INBOX_DIR": str(resolved_inbox),
    }

    file_targets = [
        ("AGENT_RULES.md", ws_dir / "AGENT_RULES.md"),
        ("PROJECT_CONTEXT.md", ws_dir / "PROJECT_CONTEXT.md"),
        ("export_handoff.py", handoff_dir / "export_handoff.py"),
    ]

    created_files: list[str] = []
    for tpl_name, dest_path in file_targets:
        tpl_path = CODING_TEMPLATE_DIR / tpl_name
        if not tpl_path.exists():
            raise FileNotFoundError(f"Không tìm thấy template: {tpl_path}")
        if not dest_path.exists():
            content = _render(tpl_path.read_text(encoding="utf-8"), mapping)
            dest_path.write_text(content, encoding="utf-8")
            created_files.append(str(dest_path.relative_to(ws_dir)))

    # Dong bo duong dan vao workbench.db
    timestamp = now_iso()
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
                VALUES (?, ?, 'project', ?, 'active', NULL, NULL, ?, ?, ?)
                """,
                (cleaned_id, cleaned_name, description, str(ws_dir), timestamp, timestamp),
            )
            registry_action = "inserted"
        else:
            conn.execute(
                "UPDATE workspaces SET workspace_location = ?, updated_at = ? WHERE id = ?",
                (str(ws_dir), timestamp, cleaned_id),
            )
            registry_action = "existing_synced"

    return {
        "workspace_id": cleaned_id,
        "project_name": cleaned_name,
        "workspace_dir": str(ws_dir),
        "created_files": created_files,
        "registry_action": registry_action,
    }


def bootstrap_default_coding_workspaces() -> list[dict[str, Any]]:
    """Khoi tao 2 Coding Workspaces mac dinh trong Project Registry."""
    projects_root = PROJECT_ROOT.parent / "projects"
    specs = [
        {
            "workspace_id": "proj_embedded_design",
            "project_name": "Đồ án Thiết kế hệ thống nhúng",
            "description": (
                "Dự án kỹ thuật độc lập: nghiên cứu yêu cầu, kiến trúc hệ thống, "
                "phần cứng, firmware, giao tiếp và kiểm thử."
            ),
            "target_dir": projects_root / "embedded-systems-design",
        },
        {
            "workspace_id": "proj_smart_photobooth",
            "project_name": "Đồ án 1 - Smart Photobooth",
            "description": (
                "Phát triển bằng Python, OpenCV, MediaPipe; định hướng tích hợp "
                "AIoT, Edge Computing, Raspberry Pi và AR."
            ),
            "target_dir": projects_root / "smart-photobooth",
        },
    ]
    return [init_coding_workspace(**spec) for spec in specs]


if __name__ == "__main__":
    results = bootstrap_default_coding_workspaces()
    print("Da khoi tao 2 Coding Workspaces thanh cong:")
    print(json.dumps(results, ensure_ascii=False, indent=2))