from __future__ import annotations

from pathlib import Path

from src.config import now_iso
from src.db.connection import DatabaseError, get_connection

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def run_migrations(db_path: Path | None = None) -> list[str]:
    """Chay cac file migration .sql chua duoc ap dung theo thu tu phien ban."""
    applied_now: list[str] = []
    conn = get_connection(db_path)

    try:
        # 1. Tao bang theo doi phien ban migration neu chua co
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            """
        )
        conn.commit()

        # 2. Lay danh sach phien ban da ap dung
        rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
        applied_versions = {row["version"] for row in rows}

        # 3. Quet tat ca file .sql trong thu muc migrations theo thu tu ten file
        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
        if not migration_files:
            raise DatabaseError(f"Khong tim thay file migration nao trong {MIGRATIONS_DIR}")

        for sql_file in migration_files:
            version = sql_file.name
            if version in applied_versions:
                continue

            sql_content = sql_file.read_text(encoding="utf-8")
            conn.executescript(sql_content)
            # Dam bao foreign_keys van bat sau executescript
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, now_iso()),
            )
            conn.commit()
            applied_now.append(version)

        return applied_now
    except Exception as exc:
        conn.rollback()
        raise DatabaseError(f"Loi khi chay migration: {exc}") from exc
    finally:
        conn.close()


if __name__ == "__main__":
    newly_applied = run_migrations()
    if newly_applied:
        print("Da ap dung cac migration moi:")
        for v in newly_applied:
            print(f"  - {v}")
    else:
        print("Database da o phien ban moi nhat, khong co migration moi.")