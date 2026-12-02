from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import APP_TZ
from src.db.connection import db_session

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACES_DIR = _PROJECT_ROOT / "workspaces"
ALLOWED_SOURCE_EXTS = {".pdf", ".md", ".txt"}


def slugify_workspace_id(name: str, ws_type: str) -> str:
    """Tao ma workspace_id an toan tu ten tieng Viet (vd: course_mach_dien_tu)."""
    text = name.strip().replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    slug = slug[:32] or "workspace"
    prefix = "course_" if ws_type == "subject" else "proj_"
    if slug.startswith(prefix):
        return slug
    return f"{prefix}{slug}"


def create_workspace_from_ui(
    name: str,
    ws_type: str,
    course_code: str = "",
    semester: str = "",
    description: str = "",
    custom_id: str = "",
) -> dict[str, Any]:
    """Tao workspace moi trong SQLite va khoi tao thu muc neu la mon hoc."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Tên workspace không được để trống.")
    if ws_type not in ("project", "subject"):
        raise ValueError("Loại workspace phải là 'project' hoặc 'subject'.")

    ws_id = custom_id.strip() or slugify_workspace_id(clean_name, ws_type)
    if not re.fullmatch(r"[a-z0-9_]+", ws_id):
        raise ValueError("Mã workspace chỉ được chứa chữ thường, số và dấu gạch dưới (_).")

    now = datetime.now(APP_TZ).isoformat(timespec="seconds")

    with db_session() as conn:
        exists = conn.execute("SELECT 1 FROM workspaces WHERE id = ?", (ws_id,)).fetchone()
        if exists:
            raise ValueError(f"Workspace với mã '{ws_id}' đã tồn tại. Hãy đổi tên hoặc nhập mã khác.")

        cols_info = conn.execute("PRAGMA table_info(workspaces)").fetchall()
        available_cols = {row["name"] for row in cols_info}

        candidate_values: dict[str, Any] = {
            "id": ws_id,
            "name": clean_name,
            "type": ws_type,
            "status": "active",
            "progress_percent": None,
            "description": description.strip() or None,
            "root_path": str((WORKSPACES_DIR / ws_id).resolve()) if ws_type == "subject" else None,
            "created_at": now,
            "updated_at": now,
        }
        insert_cols = [c for c in candidate_values if c in available_cols]
        placeholders = ", ".join(["?"] * len(insert_cols))
        col_sql = ", ".join(insert_cols)
        conn.execute(
            f"INSERT INTO workspaces ({col_sql}) VALUES ({placeholders})",
            [candidate_values[c] for c in insert_cols],
        )

    # Khoi tao cau truc thu muc cho Subject Workspace
    if ws_type == "subject":
        ws_dir = WORKSPACES_DIR / ws_id
        (ws_dir / "sources").mkdir(parents=True, exist_ok=True)
        (ws_dir / "confirmed_notes").mkdir(parents=True, exist_ok=True)
        profile_path = ws_dir / "profile.json"
        if not profile_path.exists():
            profile_data = {
                "workspace_id": ws_id,
                "subject_name": clean_name,
                "course_code": course_code.strip() or None,
                "semester": semester.strip() or None,
                "updated_at": now,
            }
            profile_path.write_text(
                json.dumps(profile_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    return {"id": ws_id, "name": clean_name, "type": ws_type}


def save_uploaded_source_file(workspace_id: str, filename: str, data: bytes) -> Path:
    """Luu file PDF/MD/TXT nguoi dung tai len vao thu muc sources/ cua mon hoc."""
    safe_name = Path(filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_SOURCE_EXTS:
        raise ValueError("Chỉ hỗ trợ tải lên file .pdf, .md hoặc .txt.")

    sources_dir = WORKSPACES_DIR / workspace_id / "sources"
    sources_dir.mkdir(parents=True, exist_ok=True)
    target = sources_dir / safe_name
    target.write_bytes(data)
    return target


def delete_subject_file(workspace_id: str, subfolder: str, filename: str) -> None:
    """Xoa an toan 1 file trong sources/ hoac confirmed_notes/ cua mon hoc."""
    if subfolder not in ("sources", "confirmed_notes"):
        raise ValueError("Thư mục không hợp lệ.")
    safe_name = Path(filename).name
    target = WORKSPACES_DIR / workspace_id / subfolder / safe_name
    if target.exists() and target.is_file():
        target.unlink()