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


def _now_iso() -> str:
    return datetime.now(APP_TZ).isoformat(timespec="seconds")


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


def create_workspace(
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

    now = _now_iso()

    with db_session() as conn:
        exists = conn.execute("SELECT 1 FROM workspaces WHERE id = ?", (ws_id,)).fetchone()
        if exists:
            raise ValueError(f"Workspace với mã '{ws_id}' đã tồn tại. Hãy đổi tên hoặc chọn mã khác.")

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

    if ws_type == "subject":
        ws_dir = WORKSPACES_DIR / ws_id
        (ws_dir / "sources").mkdir(parents=True, exist_ok=True)
        (ws_dir / "confirmed_notes").mkdir(parents=True, exist_ok=True)
        profile_path = ws_dir / "profile.json"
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


def get_workspace_detail(workspace_id: str) -> dict[str, Any]:
    """Lay thong tin day du cua 1 workspace (kem profile.json neu la mon hoc)."""
    with db_session() as conn:
        row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        if not row:
            raise ValueError(f"Không tìm thấy workspace '{workspace_id}'.")
        detail = dict(row)

    if detail.get("type") == "subject":
        profile_path = WORKSPACES_DIR / workspace_id / "profile.json"
        if profile_path.exists():
            try:
                prof = json.loads(profile_path.read_text(encoding="utf-8"))
                detail["course_code"] = prof.get("course_code") or ""
                detail["semester"] = prof.get("semester") or ""
            except Exception:
                detail["course_code"] = ""
                detail["semester"] = ""
        else:
            detail["course_code"] = ""
            detail["semester"] = ""

    return detail


def update_workspace_info(
    workspace_id: str,
    name: str | None = None,
    description: str | None = None,
    progress_percent: int | None = None,
    course_code: str | None = None,
    semester: str | None = None,
) -> dict[str, Any]:
    """Cap nhat ten, mo ta, tien do va thong tin mon hoc cua workspace."""
    now = _now_iso()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        if not row:
            raise ValueError(f"Không tìm thấy workspace '{workspace_id}'.")
        ws = dict(row)

        cols_info = conn.execute("PRAGMA table_info(workspaces)").fetchall()
        available_cols = {r["name"] for r in cols_info}

        updates: dict[str, Any] = {}
        if name is not None and name.strip():
            updates["name"] = name.strip()
        if description is not None and "description" in available_cols:
            updates["description"] = description.strip() or None
        if progress_percent is not None and "progress_percent" in available_cols:
            pct = int(progress_percent)
            if pct < 0 or pct > 100:
                raise ValueError("Tiến độ phải nằm trong khoảng 0 đến 100.")
            updates["progress_percent"] = pct
        if "updated_at" in available_cols:
            updates["updated_at"] = now

        if updates:
            set_sql = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE workspaces SET {set_sql} WHERE id = ?",
                [*updates.values(), workspace_id],
            )

    if ws.get("type") == "subject" and (
        name is not None or course_code is not None or semester is not None
    ):
        ws_dir = WORKSPACES_DIR / workspace_id
        ws_dir.mkdir(parents=True, exist_ok=True)
        profile_path = ws_dir / "profile.json"
        prof: dict[str, Any] = {}
        if profile_path.exists():
            try:
                prof = json.loads(profile_path.read_text(encoding="utf-8"))
            except Exception:
                prof = {}
        prof["workspace_id"] = workspace_id
        if name is not None and name.strip():
            prof["subject_name"] = name.strip()
        elif "subject_name" not in prof:
            prof["subject_name"] = ws.get("name", workspace_id)
        if course_code is not None:
            prof["course_code"] = course_code.strip() or None
        if semester is not None:
            prof["semester"] = semester.strip() or None
        prof["updated_at"] = now
        profile_path.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")

    return get_workspace_detail(workspace_id)


def delete_workspace(workspace_id: str) -> dict[str, Any]:
    """Xoa workspace khoi SQLite (giu nguyen thu muc file tren o cung de tranh mat tai lieu)."""
    with db_session() as conn:
        row = conn.execute("SELECT id, name, type FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        if not row:
            raise ValueError(f"Không tìm thấy workspace '{workspace_id}'.")
        deleted_info = dict(row)
        conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
    return deleted_info


def delete_study_progress_chapter(workspace_id: str, chapter_code: str) -> None:
    """Xoa 1 dong tien do chuong trong bang study_progress."""
    with db_session() as conn:
        conn.execute(
            "DELETE FROM study_progress WHERE workspace_id = ? AND chapter_code = ?",
            (workspace_id, chapter_code),
        )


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