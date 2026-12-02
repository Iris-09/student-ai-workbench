from __future__ import annotations

from datetime import datetime
from typing import Any

from src.config import APP_TZ
from src.db.connection import db_session


def _now_iso() -> str:
    return datetime.now(APP_TZ).isoformat(timespec="seconds")


def add_quick_note(content: str) -> dict[str, Any]:
    """Luu 1 ghi chu nhanh vao hop thu den (inbox)."""
    clean = content.strip()
    if not clean:
        raise ValueError("Nội dung ghi chú không được để trống.")
    now = _now_iso()
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO quick_notes (content, status, created_at, updated_at)
            VALUES (?, 'inbox', ?, ?)
            """,
            (clean, now, now),
        )
        note_id = cur.lastrowid
    return {
        "id": note_id,
        "content": clean,
        "status": "inbox",
        "created_at": now,
        "updated_at": now,
    }


def list_quick_notes(status: str | None = "inbox", limit: int = 30) -> list[dict[str, Any]]:
    """Liet ke danh sach ghi chu nhanh (mac dinh lay cac ghi chu chua xu ly)."""
    with db_session() as conn:
        if status:
            rows = conn.execute(
                """
                SELECT id, content, status, created_at, updated_at
                FROM quick_notes
                WHERE status = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, content, status, created_at, updated_at
                FROM quick_notes
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def mark_note_processed(note_id: int) -> None:
    """Danh dau ghi chu da duoc phan loai thanh cong viec."""
    now = _now_iso()
    with db_session() as conn:
        conn.execute(
            "UPDATE quick_notes SET status = 'processed', updated_at = ? WHERE id = ?",
            (now, note_id),
        )


def delete_quick_note(note_id: int) -> None:
    """Xoa vinh vien 1 ghi chu nhanh."""
    with db_session() as conn:
        conn.execute("DELETE FROM quick_notes WHERE id = ?", (note_id,))