from __future__ import annotations

from pathlib import Path

from src.config import PROJECT_ROOT, now_iso
from src.db.connection import db_session
from src.db.migrate import run_migrations


def get_initial_workspaces() -> list[dict]:
    """Danh sach 3 workspace mac dinh cua M1 (tu dong khop duong dan Windows hien tai)."""
    projects_root = PROJECT_ROOT.parent / "projects"
    return [
        {
            "id": "proj_embedded_design",
            "name": "Đồ án Thiết kế hệ thống nhúng",
            "type": "project",
            "description": (
                "Dự án kỹ thuật độc lập: nghiên cứu yêu cầu, kiến trúc hệ thống, "
                "phần cứng, firmware, giao tiếp và kiểm thử."
            ),
            "status": "active",
            "deadline": None,
            "progress_percent": None,  # M1: khong tu suy doan, de trong cho toi khi cap nhat thu cong
            "workspace_location": str(projects_root / "embedded-systems-design"),
        },
        {
            "id": "proj_smart_photobooth",
            "name": "Đồ án 1 - Smart Photobooth",
            "type": "project",
            "description": (
                "Phát triển bằng Python, OpenCV, MediaPipe; định hướng tích hợp "
                "AIoT, Edge Computing, Raspberry Pi và AR."
            ),
            "status": "active",
            "deadline": None,
            "progress_percent": None,
            "workspace_location": str(projects_root / "smart-photobooth"),
        },
        {
            "id": "course_main_subject",
            "name": "Môn học chuyên ngành (Chưa cấu hình tên)",
            "type": "subject",
            "description": (
                "Workspace học tập chuyên biệt cho môn học chuyên ngành; "
                "tên môn và tài liệu sẽ được cấu hình ở M3."
            ),
            "status": "active",
            "deadline": None,
            "progress_percent": None,
            "workspace_location": str(PROJECT_ROOT / "workspaces" / "course_main_subject"),
        },
    ]


def seed_initial_workspaces(db_path: Path | None = None) -> list[str]:
    """Nap 3 workspace mau neu chua ton tai (idempotent - chay nhieu lan khong bi trung)."""
    run_migrations(db_path)
    timestamp = now_iso()
    inserted_ids: list[str] = []

    with db_session(db_path) as conn:
        for ws in get_initial_workspaces():
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO workspaces (
                    id, name, type, description, status,
                    deadline, progress_percent, workspace_location,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ws["id"],
                    ws["name"],
                    ws["type"],
                    ws["description"],
                    ws["status"],
                    ws["deadline"],
                    ws["progress_percent"],
                    ws["workspace_location"],
                    timestamp,
                    timestamp,
                ),
            )
            if cursor.rowcount > 0:
                inserted_ids.append(ws["id"])

    return inserted_ids


if __name__ == "__main__":
    created = seed_initial_workspaces()
    if created:
        print("Da khoi tao cac workspace moi:")
        for ws_id in created:
            print(f"  - {ws_id}")
    else:
        print("Ca 3 workspace mau da ton tai trong Project Registry.")

    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, type, status, progress_percent FROM workspaces ORDER BY id"
        ).fetchall()
        print("\nDanh sach Project Registry hien tai:")
        for r in rows:
            print(
                f"  [{r['id']}] {r['name']} | type={r['type']} | "
                f"status={r['status']} | progress={r['progress_percent']}"
            )