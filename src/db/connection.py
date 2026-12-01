from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from src.config import WORKBENCH_DB_PATH, ensure_data_dirs


class DatabaseError(Exception):
    """Loi chung khi thao tac voi co so du lieu SQLite."""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Mo ket noi SQLite, bat foreign_keys va cau hinh an toan cho Windows."""
    ensure_data_dirs()
    target_path = db_path or WORKBENCH_DB_PATH
    try:
        conn = sqlite3.connect(target_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn
    except sqlite3.Error as exc:
        raise DatabaseError(f"Khong the ket noi toi SQLite tai {target_path}: {exc}") from exc


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager tu dong commit khi thanh cong va rollback khi co loi."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"Loi thao tac co so du lieu: {exc}") from exc
    finally:
        conn.close()