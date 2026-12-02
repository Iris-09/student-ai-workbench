from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from src.config import APP_TZ
from src.db.connection import db_session

DEFAULT_SESSION_TITLE = "Phiên chat mới"


def _now_iso() -> str:
    return datetime.now(APP_TZ).isoformat(timespec="seconds")


def create_chat_session(
    agent_key: str,
    title: str = DEFAULT_SESSION_TITLE,
) -> dict[str, Any]:
    """Tao 1 phien chat moi trong SQLite."""
    session_id = f"chat_{agent_key}_{uuid.uuid4().hex[:8]}"
    now = _now_iso()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO ui_chat_sessions (id, agent_key, title, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, agent_key, title.strip() or DEFAULT_SESSION_TITLE, now, now),
        )
    return {
        "id": session_id,
        "agent_key": agent_key,
        "title": title.strip() or DEFAULT_SESSION_TITLE,
        "created_at": now,
        "updated_at": now,
    }


def list_chat_sessions(agent_key: str, limit: int = 30) -> list[dict[str, Any]]:
    """Liet ke cac phien chat gan nhat cua 1 Agent."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.agent_key, s.title, s.created_at, s.updated_at,
                   COUNT(m.id) AS message_count
            FROM ui_chat_sessions s
            LEFT JOIN ui_chat_messages m ON m.session_id = s.id
            WHERE s.agent_key = ?
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            LIMIT ?
            """,
            (agent_key, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_chat_messages(session_id: str) -> list[dict[str, Any]]:
    """Lay toan bo tin nhan cua 1 phien chat theo thu tu thoi gian."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, session_id, role, content, tools_json, created_at
            FROM ui_chat_messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        ).fetchall()

    messages: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        raw_tools = item.pop("tools_json", None)
        item["tools_used"] = json.loads(raw_tools) if raw_tools else []
        messages.append(item)
    return messages


def append_chat_message(
    session_id: str,
    role: str,
    content: str,
    tools_used: list[str] | None = None,
) -> dict[str, Any]:
    """Luu 1 tin nhan moi va tu dong dat tieu de phien tu cau hoi dau tien."""
    now = _now_iso()
    tools_list = list(tools_used or [])
    tools_json = json.dumps(tools_list, ensure_ascii=False) if tools_list else None

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO ui_chat_messages (session_id, role, content, tools_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, role, content, tools_json, now),
        )
        msg_id = cur.lastrowid

        if role == "user":
            row = conn.execute(
                "SELECT title FROM ui_chat_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            if row and row["title"] == DEFAULT_SESSION_TITLE:
                clean = " ".join(content.strip().split())
                short_title = (clean[:48] + "…") if len(clean) > 48 else clean
                conn.execute(
                    "UPDATE ui_chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
                    (short_title or DEFAULT_SESSION_TITLE, now, session_id),
                )
            else:
                conn.execute(
                    "UPDATE ui_chat_sessions SET updated_at = ? WHERE id = ?",
                    (now, session_id),
                )
        else:
            conn.execute(
                "UPDATE ui_chat_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )

    return {
        "id": msg_id,
        "session_id": session_id,
        "role": role,
        "content": content,
        "tools_used": tools_list,
        "created_at": now,
    }


def delete_chat_session(session_id: str) -> None:
    """Xoa 1 phien chat va toan bo tin nhan ben trong."""
    with db_session() as conn:
        conn.execute("DELETE FROM ui_chat_sessions WHERE id = ?", (session_id,))