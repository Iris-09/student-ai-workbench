from __future__ import annotations

from pathlib import Path
from typing import Any

from src.db.connection import db_session

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACES_DIR = _PROJECT_ROOT / "workspaces"


def _make_snippet(text: str, keyword: str, radius: int = 70) -> str:
    """Cat doan trich xung quanh tu khoa tim thay."""
    clean = " ".join(text.split())
    idx = clean.lower().find(keyword.lower())
    if idx == -1:
        return clean[: radius * 2] + ("..." if len(clean) > radius * 2 else "")
    start = max(0, idx - radius)
    end = min(len(clean), idx + len(keyword) + radius)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(clean) else ""
    return f"{prefix}{clean[start:end]}{suffix}"


def global_search(query: str, limit_per_group: int = 8) -> dict[str, list[dict[str, Any]]]:
    """Tim kiem toan cuc xuyen suot Tasks, Quick Notes, Confirmed Notes va Handoff."""
    kw = query.strip()
    results: dict[str, list[dict[str, Any]]] = {
        "tasks": [],
        "quick_notes": [],
        "confirmed_notes": [],
        "handoff": [],
    }
    if not kw:
        return results

    like_pat = f"%{kw}%"

    with db_session() as conn:
        # 1. Tim trong bang tasks
        task_rows = conn.execute(
            """
            SELECT id, workspace_id, title, status, priority, deadline
            FROM tasks
            WHERE LOWER(title) LIKE LOWER(?)
               OR LOWER(COALESCE(description, '')) LIKE LOWER(?)
            ORDER BY id DESC
            LIMIT ?
            """,
            (like_pat, like_pat, limit_per_group),
        ).fetchall()
        results["tasks"] = [dict(r) for r in task_rows]

        # 2. Tim trong bang quick_notes
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "quick_notes" in tables:
            qn_rows = conn.execute(
                """
                SELECT id, content, status, created_at
                FROM quick_notes
                WHERE LOWER(content) LIKE LOWER(?)
                ORDER BY id DESC
                LIMIT ?
                """,
                (like_pat, limit_per_group),
            ).fetchall()
            results["quick_notes"] = [dict(r) for r in qn_rows]

        # 3. Tim trong lich su handoff (tu nhan dien ten bang handoff trong DB)
        handoff_table = None
        for candidate in ("project_updates", "handoff_reports", "handoff_logs"):
            if candidate in tables:
                handoff_table = candidate
                break

        if handoff_table:
            cols = [
                r["name"]
                for r in conn.execute(f"PRAGMA table_info({handoff_table})").fetchall()
            ]
            searchable = [
                c
                for c in cols
                if c
                in (
                    "summary",
                    "blockers_json",
                    "decisions_json",
                    "relevant_decisions_json",
                    "raw_payload_json",
                    "payload_json",
                    "report_id",
                    "workspace_id",
                )
            ]
            if searchable:
                where_clause = " OR ".join(
                    f"LOWER(COALESCE({c}, '')) LIKE LOWER(?)" for c in searchable
                )
                h_rows = conn.execute(
                    f"SELECT * FROM {handoff_table} WHERE {where_clause} ORDER BY rowid DESC LIMIT ?",
                    [*([like_pat] * len(searchable)), limit_per_group],
                ).fetchall()
                for hr in h_rows:
                    d = dict(hr)
                    joined_text = " | ".join(str(d.get(c) or "") for c in searchable if d.get(c))
                    results["handoff"].append(
                        {
                            "workspace_id": d.get("workspace_id", "—"),
                            "report_id": d.get("report_id") or f"#{d.get('id', '?')}",
                            "snippet": _make_snippet(joined_text, kw),
                            "created_at": d.get("created_at") or d.get("imported_at") or "",
                        }
                    )

    # 4. Tim trong toan bo file Markdown cua confirmed_notes/
    if WORKSPACES_DIR.exists():
        kw_lower = kw.lower()
        for note_path in sorted(WORKSPACES_DIR.glob("*/confirmed_notes/*.md")):
            if len(results["confirmed_notes"]) >= limit_per_group:
                break
            try:
                content = note_path.read_text(encoding="utf-8")
            except Exception:
                continue
            if kw_lower in note_path.name.lower() or kw_lower in content.lower():
                ws_id = note_path.parents[1].name
                results["confirmed_notes"].append(
                    {
                        "workspace_id": ws_id,
                        "filename": note_path.name,
                        "snippet": _make_snippet(content, kw),
                    }
                )

    return results