from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from src.config import now_iso
from src.db.connection import db_session
from src.services.workspace_service import ValidationError

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

# 11 ma mau chinh thuc cua Google Calendar API (colorId -> RGB)
GOOGLE_EVENT_COLORS: dict[str, tuple[int, int, int]] = {
    "1": (121, 134, 203),  # Lavender
    "2": (51, 182, 121),   # Sage
    "3": (142, 36, 170),   # Grape
    "4": (230, 124, 115),  # Flamingo
    "5": (246, 191, 38),   # Banana
    "6": (244, 81, 30),    # Tangerine
    "7": (3, 155, 229),    # Peacock
    "8": (97, 97, 97),     # Graphite
    "9": (63, 81, 181),    # Blueberry
    "10": (11, 128, 67),   # Basil
    "11": (213, 0, 0),     # Tomato
}


def normalize_hex(color_hex: str) -> str:
    cleaned = (color_hex or "").strip().upper()
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    if not _HEX_RE.match(cleaned):
        raise ValidationError(f"Invalid hex color '{color_hex}'. Expected format #RRGGBB.")
    return cleaned


def hex_to_rgb(color_hex: str) -> tuple[int, int, int]:
    h = normalize_hex(color_hex)[1:]
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def hex_to_rgba(color_hex: str, alpha: float = 0.22) -> str:
    r, g, b = hex_to_rgb(color_hex)
    return f"rgba({r}, {g}, {b}, {alpha})"


def nearest_google_color_id(color_hex: str) -> str:
    """Anh xa bat ky ma mau hex nao sang colorId (1..11) gan nhat cua Google Calendar."""
    r, g, b = hex_to_rgb(color_hex)
    best_id = "7"
    best_dist = float("inf")
    for cid, (gr, gg, gb) in GOOGLE_EVENT_COLORS.items():
        dist = (r - gr) ** 2 + (g - gg) ** 2 + (b - gb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_id = cid
    return best_id


def list_categories(db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM calendar_categories ORDER BY sort_order ASC, id ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_category(category_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM calendar_categories WHERE id = ?", (category_id,)
        ).fetchone()
        return dict(row) if row else None


def create_category(
    name: str, color_hex: str, db_path: Path | None = None
) -> dict[str, Any]:
    cleaned_name = (name or "").strip()
    if not cleaned_name:
        raise ValidationError("Category name cannot be empty.")
    norm_hex = normalize_hex(color_hex)
    ts = now_iso()

    with db_session(db_path) as conn:
        exists = conn.execute(
            "SELECT id FROM calendar_categories WHERE lower(name) = lower(?)",
            (cleaned_name,),
        ).fetchone()
        if exists:
            raise ValidationError(f"Category '{cleaned_name}' already exists.")

        max_ord = conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) AS m FROM calendar_categories"
        ).fetchone()["m"]

        cur = conn.execute(
            """
            INSERT INTO calendar_categories (name, color_hex, sort_order, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (cleaned_name, norm_hex, int(max_ord) + 1, ts, ts),
        )
        row = conn.execute(
            "SELECT * FROM calendar_categories WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)


def update_category(
    category_id: int,
    name: str | None = None,
    color_hex: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    existing = get_category(category_id, db_path=db_path)
    if not existing:
        raise ValidationError(f"Category #{category_id} not found.")

    new_name = (name if name is not None else existing["name"]).strip()
    if not new_name:
        raise ValidationError("Category name cannot be empty.")
    new_hex = normalize_hex(color_hex) if color_hex is not None else existing["color_hex"]
    ts = now_iso()

    with db_session(db_path) as conn:
        dup = conn.execute(
            "SELECT id FROM calendar_categories WHERE lower(name) = lower(?) AND id != ?",
            (new_name, category_id),
        ).fetchone()
        if dup:
            raise ValidationError(f"Category '{new_name}' already exists.")

        conn.execute(
            """
            UPDATE calendar_categories
            SET name = ?, color_hex = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_name, new_hex, ts, category_id),
        )
        row = conn.execute(
            "SELECT * FROM calendar_categories WHERE id = ?", (category_id,)
        ).fetchone()
        return dict(row)


def delete_category(category_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE schedule_blocks SET category_id = NULL WHERE category_id = ?",
            (category_id,),
        )
        conn.execute(
            "DELETE FROM google_event_categories WHERE category_id = ?",
            (category_id,),
        )
        conn.execute("DELETE FROM calendar_categories WHERE id = ?", (category_id,))


def get_google_event_category_map(db_path: Path | None = None) -> dict[str, int]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT google_event_id, category_id FROM google_event_categories"
        ).fetchall()
        return {r["google_event_id"]: int(r["category_id"]) for r in rows}


def set_google_event_category(
    google_event_id: str, category_id: int | None, db_path: Path | None = None
) -> None:
    ts = now_iso()
    with db_session(db_path) as conn:
        if category_id is None:
            conn.execute(
                "DELETE FROM google_event_categories WHERE google_event_id = ?",
                (google_event_id,),
            )
        else:
            conn.execute(
                """
                INSERT INTO google_event_categories (google_event_id, category_id, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(google_event_id)
                DO UPDATE SET category_id = excluded.category_id, updated_at = excluded.updated_at
                """,
                (google_event_id, category_id, ts),
            )