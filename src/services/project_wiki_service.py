from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.db.connection import db_session

DEFAULT_PROJECT_PATHS = {
    "proj_smart_photobooth": r"C:\Users\Hoang\dev\projects\smart-photobooth",
    "proj_embedded_design": r"C:\Users\Hoang\dev\projects\embedded-systems-design",
}


def resolve_project_root(workspace_id: str) -> Path | None:
    """Lay duong dan thu muc code cua do an tu SQLite hoac cau hinh mac dinh."""
    with db_session() as conn:
        cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(workspaces)").fetchall()
        }
        if "root_path" in cols:
            row = conn.execute(
                "SELECT root_path FROM workspaces WHERE id = ?", (workspace_id,)
            ).fetchone()
            if row and row["root_path"]:
                return Path(row["root_path"])

    default_str = DEFAULT_PROJECT_PATHS.get(workspace_id)
    return Path(default_str) if default_str else None


def save_project_root_path(workspace_id: str, path_str: str) -> Path:
    """Luu duong dan thu muc code cua do an vao cot root_path cua SQLite."""
    clean = path_str.strip()
    if not clean:
        raise ValueError("Đường dẫn thư mục dự án không được để trống.")
    p = Path(clean)
    if not p.exists() or not p.is_dir():
        raise ValueError(f"Thư mục không tồn tại trên máy: {clean}")

    with db_session() as conn:
        cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(workspaces)").fetchall()
        }
        if "root_path" in cols:
            conn.execute(
                "UPDATE workspaces SET root_path = ? WHERE id = ?",
                (str(p.resolve()), workspace_id),
            )
    return p.resolve()


def read_project_context(workspace_id: str) -> dict[str, Any]:
    """Doc file PROJECT_CONTEXT.md cua do an (neu co)."""
    root = resolve_project_root(workspace_id)
    if not root:
        return {
            "found": False,
            "root_path": "",
            "file_path": "",
            "content": "",
            "message": "Chưa gán đường dẫn thư mục dự án cho workspace này.",
        }

    ctx_file = root / "PROJECT_CONTEXT.md"
    if not ctx_file.exists():
        return {
            "found": False,
            "root_path": str(root),
            "file_path": str(ctx_file),
            "content": "",
            "message": f"Chưa thấy file PROJECT_CONTEXT.md tại {root}. Bạn có thể tạo mới ngay bên dưới.",
        }

    return {
        "found": True,
        "root_path": str(root),
        "file_path": str(ctx_file),
        "content": ctx_file.read_text(encoding="utf-8"),
        "message": "",
    }


def save_project_context(workspace_id: str, content: str) -> Path:
    """Ghi noi dung moi vao file PROJECT_CONTEXT.md cua do an."""
    root = resolve_project_root(workspace_id)
    if not root or not root.exists():
        raise ValueError("Chưa cấu hình đường dẫn thư mục hợp lệ cho đồ án này.")
    ctx_file = root / "PROJECT_CONTEXT.md"
    ctx_file.write_text(content, encoding="utf-8")
    return ctx_file


def _parse_json_list(val: Any) -> list[str]:
    if not val:
        return []
    if isinstance(val, list):
        return [str(x) for x in val if str(x).strip()]
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            if isinstance(parsed, list):
                return [str(x) for x in parsed if str(x).strip()]
        except Exception:
            return [val.strip()] if val.strip() else []
    return []


def get_latest_handoff_insights(workspace_id: str) -> dict[str, Any]:
    """Lay tom tat, blockers va relevant_decisions tu bao cao handoff gan nhat."""
    empty = {
        "has_data": False,
        "summary": "",
        "blockers": [],
        "decisions": [],
        "updated_at": "",
    }

    # 1. Uu tien doc tu bang handoff trong SQLite
    with db_session() as conn:
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        handoff_table = None
        for candidate in ("project_updates", "handoff_reports", "handoff_logs"):
            if candidate in tables:
                handoff_table = candidate
                break

        if handoff_table:
            row = conn.execute(
                f"SELECT * FROM {handoff_table} WHERE workspace_id = ? ORDER BY rowid DESC LIMIT 1",
                (workspace_id,),
            ).fetchone()
            if row:
                d = dict(row)
                raw = d.get("raw_payload_json") or d.get("payload_json")
                payload: dict[str, Any] = {}
                if isinstance(raw, str):
                    try:
                        payload = json.loads(raw)
                    except Exception:
                        payload = {}

                blockers = (
                    _parse_json_list(d.get("blockers_json"))
                    or _parse_json_list(payload.get("blockers"))
                )
                decisions = (
                    _parse_json_list(d.get("decisions_json"))
                    or _parse_json_list(d.get("relevant_decisions_json"))
                    or _parse_json_list(payload.get("relevant_decisions"))
                )
                summary = d.get("summary") or payload.get("summary") or ""
                updated_at = d.get("created_at") or d.get("imported_at") or payload.get("timestamp") or ""
                return {
                    "has_data": bool(summary or blockers or decisions),
                    "summary": str(summary),
                    "blockers": blockers,
                    "decisions": decisions,
                    "updated_at": str(updated_at),
                }

    # 2. Du phong: doc truc tiep handoff/latest_update.json trong thu muc do an (neu co)
    root = resolve_project_root(workspace_id)
    if root:
        latest_json = root / "handoff" / "latest_update.json"
        if latest_json.exists():
            try:
                payload = json.loads(latest_json.read_text(encoding="utf-8"))
                return {
                    "has_data": True,
                    "summary": str(payload.get("summary") or ""),
                    "blockers": _parse_json_list(payload.get("blockers")),
                    "decisions": _parse_json_list(payload.get("relevant_decisions")),
                    "updated_at": str(payload.get("timestamp") or ""),
                }
            except Exception:
                pass

    return empty