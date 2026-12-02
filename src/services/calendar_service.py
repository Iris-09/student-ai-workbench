from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from src.config import (
    APP_TIMEZONE_NAME,
    APP_TZ,
    GOOGLE_CALENDAR_ID,
    GOOGLE_CREDENTIALS_PATH,
    GOOGLE_TOKEN_PATH,
    ensure_data_dirs,
    now_iso,
)
from src.db.connection import db_session
from src.services import calendar_category_service
from src.services.workspace_service import (
    ConfirmationRequiredError,
    ServiceError,
    ValidationError,
    get_workspace,
    log_audit,
)

GOOGLE_CALENDAR_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


def _parse_iso_datetime(raw_value: str, field_name: str = "thời gian") -> datetime:
    """Phan tich chuoi ngay gio ISO (hoac 'YYYY-MM-DD HH:MM') va gan mui gio APP_TZ."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        raise ValidationError(f"Trường {field_name} không được để trống.")
    normalized = cleaned.replace(" ", "T").replace("Z", "+00:00")
    if len(normalized) == 10:
        raise ValidationError(
            f"Trường {field_name} cần có đủ giờ phút (vd: '2026-12-05T19:00'), không chỉ có ngày."
        )
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValidationError(
            f"Định dạng {field_name} '{raw_value}' không hợp lệ. Dùng dạng 'YYYY-MM-DDTHH:MM'."
        ) from exc

    if dt.tzinfo is None:
        return dt.replace(tzinfo=APP_TZ)
    return dt.astimezone(APP_TZ)


def _format_iso(dt: datetime) -> str:
    return dt.astimezone(APP_TZ).isoformat(timespec="seconds")


def is_google_calendar_configured(
    credentials_path: Path | None = None,
) -> bool:
    """Kiem tra xem file OAuth credentials.json da duoc dat trong data/secrets/ chua."""
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH
    return cred_file.exists() and cred_file.is_file()


def get_calendar_connection_status(
    credentials_path: Path | None = None,
    token_path: Path | None = None,
) -> dict[str, Any]:
    """Tra ve trang thai ket noi Google Calendar hien tai."""
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH
    tok_file = token_path or GOOGLE_TOKEN_PATH
    return {
        "google_credentials_found": cred_file.exists(),
        "google_token_authorized": tok_file.exists(),
        "calendar_id": GOOGLE_CALENDAR_ID,
        "credentials_expected_path": str(cred_file),
        "mode": "google_calendar_ready" if cred_file.exists() else "local_sqlite_only",
    }


def _get_google_calendar_service(
    credentials_path: Path | None = None,
    token_path: Path | None = None,
):
    """Khoi tao client Google Calendar API qua OAuth2 Desktop Flow (tu dong mo trinh duyet lan dau)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    ensure_data_dirs()
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH
    tok_file = token_path or GOOGLE_TOKEN_PATH

    if not cred_file.exists():
        raise ValidationError(
            f"Chưa tìm thấy file OAuth '{cred_file}'. "
            "Hãy tải credentials.json từ Google Cloud Console vào data/secrets/ hoặc lưu lịch ở chế độ local (sync_to_google=False)."
        )

    creds = None
    if tok_file.exists():
        creds = Credentials.from_authorized_user_file(str(tok_file), GOOGLE_CALENDAR_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(cred_file), GOOGLE_CALENDAR_SCOPES
            )
            creds = flow.run_local_server(port=0)
        tok_file.write_text(creds.to_json(), encoding="utf-8")

    return build("calendar", "v3", credentials=creds)


def _fetch_google_events_between(
    start_dt: datetime,
    end_dt: datetime,
    credentials_path: Path | None = None,
    token_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Lay danh sach su kien tren Google Calendar trong khoang thoi gian [start_dt, end_dt]."""
    service = _get_google_calendar_service(credentials_path=credentials_path, token_path=token_path)
    result = (
        service.events()
        .list(
            calendarId=GOOGLE_CALENDAR_ID,
            timeMin=_format_iso(start_dt),
            timeMax=_format_iso(end_dt),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    events: list[dict[str, Any]] = []
    for item in result.get("items", []):
        s_raw = item.get("start", {}).get("dateTime")
        e_raw = item.get("end", {}).get("dateTime")
        if not s_raw or not e_raw:
            continue
        events.append(
            {
                "source": "google_calendar",
                "google_event_id": item.get("id"),
                "title": item.get("summary", "(Không có tiêu đề)"),
                "start_time": _format_iso(_parse_iso_datetime(s_raw)),
                "end_time": _format_iso(_parse_iso_datetime(e_raw)),
            }
        )
    return events


def list_schedule_blocks(
    start_date: str | None = None,
    end_date: str | None = None,
    workspace_id: str | None = None,
    include_google: bool = False,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Liet ke cac khoi lich hoc trong SQLite (va tuy chon gop them su kien tu Google Calendar)."""
    clauses = ["sync_status != 'cancelled'"]
    params: list[Any] = []

    if workspace_id:
        ws = get_workspace(workspace_id, db_path=db_path)
        clauses.append("workspace_id = ?")
        params.append(ws["id"])

    range_start: datetime | None = None
    range_end: datetime | None = None

    if start_date:
        s_clean = start_date.strip()
        range_start = _parse_iso_datetime(
            f"{s_clean}T00:00:00" if len(s_clean) == 10 else s_clean, "start_date"
        )
        clauses.append("end_time > ?")
        params.append(_format_iso(range_start))

    if end_date:
        e_clean = end_date.strip()
        range_end = _parse_iso_datetime(
            f"{e_clean}T23:59:59" if len(e_clean) == 10 else e_clean, "end_date"
        )
        clauses.append("start_time < ?")
        params.append(_format_iso(range_end))

    query = (
        f"SELECT * FROM schedule_blocks WHERE {' AND '.join(clauses)} "
        "ORDER BY start_time ASC"
    )
    with db_session(db_path) as conn:
        local_rows = [dict(r) for r in conn.execute(query, params).fetchall()]

    for row in local_rows:
        row["source"] = "workbench_sqlite"

    if include_google and is_google_calendar_configured():
        now_dt = datetime.now(APP_TZ)
        g_start = range_start or now_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        g_end = range_end or (g_start + timedelta(days=7))
        google_events = _fetch_google_events_between(g_start, g_end)
        synced_ids = {r["google_event_id"] for r in local_rows if r.get("google_event_id")}
        extra_google = [
            ev for ev in google_events if ev.get("google_event_id") not in synced_ids
        ]
        combined = local_rows + extra_google
        combined.sort(key=lambda x: x["start_time"])
        return combined

    return local_rows


def check_conflicts(
    start_time: str,
    end_time: str,
    check_google: bool = False,
    exclude_block_id: int | None = None,
    exclude_google_event_id: str | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Kiem tra xem khoang thoi gian [start_time, end_time] co bi trung voi lich nao khong."""
    start_dt = _parse_iso_datetime(start_time, "start_time")
    end_dt = _parse_iso_datetime(end_time, "end_time")
    if end_dt <= start_dt:
        raise ValidationError("end_time phải lớn hơn start_time.")

    start_iso = _format_iso(start_dt)
    end_iso = _format_iso(end_dt)

    clauses = [
        "sync_status != 'cancelled'",
        "start_time < ?",
        "end_time > ?",
    ]
    params: list[Any] = [end_iso, start_iso]
    if exclude_block_id is not None:
        clauses.append("id != ?")
        params.append(exclude_block_id)

    with db_session(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT id, workspace_id, title, start_time, end_time, sync_status, google_event_id
            FROM schedule_blocks
            WHERE {' AND '.join(clauses)}
            ORDER BY start_time ASC
            """,
            params,
        ).fetchall()
        conflicts = [{**dict(r), "source": "workbench_sqlite"} for r in rows]

    if check_google and is_google_calendar_configured():
        g_events = _fetch_google_events_between(start_dt, end_dt)
        synced_ids = {c["google_event_id"] for c in conflicts if c.get("google_event_id")}
        if exclude_google_event_id:
            synced_ids.add(exclude_google_event_id)
        for ev in g_events:
            if ev.get("google_event_id") in synced_ids:
                continue
            ev_start = _parse_iso_datetime(ev["start_time"])
            ev_end = _parse_iso_datetime(ev["end_time"])
            if ev_start < end_dt and ev_end > start_dt:
                conflicts.append(ev)

    return conflicts


def suggest_study_slots(
    date_str: str,
    duration_hours: float = 2.0,
    work_start_hour: int = 8,
    work_end_hour: int = 22,
    check_google: bool = False,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Quet cac khoang thoi gian trong trong 1 ngay de de xuat khung gio hoc phu hop."""
    cleaned_date = (date_str or "").strip()
    if len(cleaned_date) != 10:
        raise ValidationError("date_str phải có định dạng 'YYYY-MM-DD'.")
    if duration_hours <= 0 or duration_hours > 12:
        raise ValidationError("duration_hours phải lớn hơn 0 và không vượt quá 12 giờ.")
    if not (0 <= work_start_hour < work_end_hour <= 24):
        raise ValidationError("Khung giờ làm việc trong ngày không hợp lệ.")

    day_start = _parse_iso_datetime(f"{cleaned_date}T{work_start_hour:02d}:00:00", "date_str")
    if work_end_hour == 24:
        day_end = _parse_iso_datetime(f"{cleaned_date}T00:00:00", "date_str") + timedelta(days=1)
    else:
        day_end = _parse_iso_datetime(f"{cleaned_date}T{work_end_hour:02d}:00:00", "date_str")

    busy_items = list_schedule_blocks(
        start_date=cleaned_date,
        end_date=cleaned_date,
        include_google=check_google,
        db_path=db_path,
    )

    intervals: list[tuple[datetime, datetime]] = []
    for item in busy_items:
        b_start = max(day_start, _parse_iso_datetime(item["start_time"]))
        b_end = min(day_end, _parse_iso_datetime(item["end_time"]))
        if b_end > b_start:
            intervals.append((b_start, b_end))
    intervals.sort(key=lambda pair: pair[0])

    merged: list[tuple[datetime, datetime]] = []
    for s, e in intervals:
        if not merged or s > merged[-1][1]:
            merged.append((s, e))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))

    needed = timedelta(hours=duration_hours)
    suggestions: list[dict[str, Any]] = []
    cursor = day_start

    for busy_start, busy_end in merged + [(day_end, day_end)]:
        free_delta = busy_start - cursor
        if free_delta >= needed:
            available_hours = round(free_delta.total_seconds() / 3600, 2)
            suggestions.append(
                {
                    "window_start": _format_iso(cursor),
                    "window_end": _format_iso(busy_start),
                    "available_hours": available_hours,
                    "requested_duration_hours": duration_hours,
                }
            )
        cursor = max(cursor, busy_end)

    return suggestions


def create_schedule_block(
    workspace_id: str,
    title: str,
    start_time: str,
    end_time: str,
    task_id: int | None = None,
    notes: str | None = None,
    category_id: int | None = None,
    sync_to_google: bool = False,
    confirmed_by_user: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Tao 1 khoi lich hoc trong SQLite va (tuy chon) dong bo len Google Calendar.
    Bat buoc confirmed_by_user=True (Human-in-the-loop) va khong trung lich.
    """
    ws = get_workspace(workspace_id, db_path=db_path)
    cleaned_title = (title or "").strip()
    if not cleaned_title:
        raise ValidationError("Tiêu đề lịch học không được để trống.")

    start_dt = _parse_iso_datetime(start_time, "start_time")
    end_dt = _parse_iso_datetime(end_time, "end_time")
    if end_dt <= start_dt:
        raise ValidationError("end_time phải lớn hơn start_time.")

    start_iso = _format_iso(start_dt)
    end_iso = _format_iso(end_dt)

    if task_id is not None:
        with db_session(db_path) as conn:
            t_row = conn.execute(
                "SELECT id, workspace_id FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
            if t_row is None:
                raise ValidationError(f"Không tìm thấy task #{task_id}.")
            if t_row["workspace_id"] != ws["id"]:
                raise ValidationError(
                    f"Task #{task_id} thuộc workspace '{t_row['workspace_id']}', không thuộc '{ws['id']}'."
                )

    conflicts = check_conflicts(
        start_iso, end_iso, check_google=sync_to_google, db_path=db_path
    )
    if conflicts:
        conflict_desc = ", ".join(
            f"'{c['title']}' ({c['start_time']} -> {c['end_time']})" for c in conflicts
        )
        raise ValidationError(
            f"Bị trùng lịch với: {conflict_desc}. Vui lòng chọn khung giờ trống khác."
        )

    if not confirmed_by_user:
        target_label = "SQLite + Google Calendar" if sync_to_google else "SQLite cục bộ"
        raise ConfirmationRequiredError(
            f"Cần người dùng xác nhận trước khi tạo lịch '{cleaned_title}' "
            f"[{start_iso} -> {end_iso}] cho workspace '{ws['id']}' ({target_label})."
        )

    google_event_id: str | None = None
    sync_status = "local_only"

    if sync_to_google:
        try:
            service = _get_google_calendar_service()
            event_body: dict[str, Any] = {
                "summary": f"[{ws['id']}] {cleaned_title}",
                "description": (notes or f"Scheduled from Personal AI Workbench ({ws['name']})."),
                "start": {"dateTime": start_iso, "timeZone": APP_TIMEZONE_NAME},
                "end": {"dateTime": end_iso, "timeZone": APP_TIMEZONE_NAME},
            }
            if category_id is not None:
                cat = calendar_category_service.get_category(category_id, db_path=db_path)
                if cat:
                    event_body["colorId"] = calendar_category_service.nearest_google_color_id(
                        cat["color_hex"]
                    )
            created_ev = (
                service.events()
                .insert(calendarId=GOOGLE_CALENDAR_ID, body=event_body)
                .execute()
            )
            google_event_id = created_ev.get("id")
            sync_status = "synced"
        except ValidationError:
            raise
        except Exception as exc:
            raise ServiceError(f"Lỗi khi đồng bộ sang Google Calendar: {exc}") from exc

    timestamp = now_iso()
    with db_session(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO schedule_blocks (
                workspace_id, task_id, title, start_time, end_time,
                notes, sync_status, google_event_id, category_id, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ws["id"],
                task_id,
                cleaned_title,
                start_iso,
                end_iso,
                notes.strip() if isinstance(notes, str) and notes.strip() else None,
                sync_status,
                google_event_id,
                category_id,
                timestamp,
                timestamp,
            ),
        )
        block_id = cursor.lastrowid
        log_audit(
            conn,
            actor="student_agent",
            action="calendar.create_block",
            workspace_id=ws["id"],
            approved_by_user=True,
            details={
                "block_id": block_id,
                "title": cleaned_title,
                "start_time": start_iso,
                "end_time": end_iso,
                "category_id": category_id,
                "sync_status": sync_status,
            },
        )
        row = conn.execute(
            "SELECT * FROM schedule_blocks WHERE id = ?", (block_id,)
        ).fetchone()
        return dict(row)


def delete_schedule_block(
    block_id: int,
    confirmed_by_user: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Huy 1 khoi lich hoc trong SQLite (va xoa tren Google Calendar neu da dong bo). Bat buoc xac nhan."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM schedule_blocks WHERE id = ? AND sync_status != 'cancelled'",
            (block_id,),
        ).fetchone()
        if row is None:
            raise ValidationError(f"Không tìm thấy khối lịch #{block_id} đang hoạt động.")
        block = dict(row)

    if not confirmed_by_user:
        raise ConfirmationRequiredError(
            f"Cần người dùng xác nhận trước khi hủy lịch #{block_id} "
            f"('{block['title']}', {block['start_time']} -> {block['end_time']})."
        )

    google_deleted = False
    if block.get("google_event_id") and is_google_calendar_configured():
        try:
            service = _get_google_calendar_service()
            service.events().delete(
                calendarId=GOOGLE_CALENDAR_ID, eventId=block["google_event_id"]
            ).execute()
            google_deleted = True
        except Exception as exc:
            raise ServiceError(f"Không thể xóa sự kiện trên Google Calendar: {exc}") from exc

    timestamp = now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE schedule_blocks SET sync_status = 'cancelled', updated_at = ? WHERE id = ?",
            (timestamp, block_id),
        )
        log_audit(
            conn,
            actor="student_agent",
            action="calendar.delete_block",
            workspace_id=block["workspace_id"],
            approved_by_user=True,
            details={"block_id": block_id, "google_deleted": google_deleted},
        )

    return {
        "deleted_block_id": block_id,
        "title": block["title"],
        "workspace_id": block["workspace_id"],
        "google_deleted": google_deleted,
    }


def reschedule_schedule_block(
    block_id: int,
    new_start_time: str,
    new_end_time: str,
    check_google: bool = False,
    actor: str = "dashboard_ui",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Doi gio 1 khoi lich (tu keo-tha UI hoac Agent), kiem tra trung lich va dong bo Google Calendar."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM schedule_blocks WHERE id = ? AND sync_status != 'cancelled'",
            (block_id,),
        ).fetchone()
        if row is None:
            raise ValidationError(f"Schedule block #{block_id} not found.")
        block = dict(row)

    start_dt = _parse_iso_datetime(new_start_time, "new_start_time")
    end_dt = _parse_iso_datetime(new_end_time, "new_end_time")
    if end_dt <= start_dt:
        raise ValidationError("End time must be later than start time.")

    start_iso = _format_iso(start_dt)
    end_iso = _format_iso(end_dt)

    conflicts = check_conflicts(
        start_iso,
        end_iso,
        check_google=check_google,
        exclude_block_id=block_id,
        exclude_google_event_id=block.get("google_event_id"),
        db_path=db_path,
    )
    if conflicts:
        conflict_desc = ", ".join(
            f"'{c['title']}' ({c['start_time'][11:16]}–{c['end_time'][11:16]})"
            for c in conflicts
        )
        raise ValidationError(f"Time conflict with: {conflict_desc}.")

    google_updated = False
    if block.get("google_event_id") and is_google_calendar_configured():
        try:
            service = _get_google_calendar_service()
            service.events().patch(
                calendarId=GOOGLE_CALENDAR_ID,
                eventId=block["google_event_id"],
                body={
                    "start": {"dateTime": start_iso, "timeZone": APP_TIMEZONE_NAME},
                    "end": {"dateTime": end_iso, "timeZone": APP_TIMEZONE_NAME},
                },
            ).execute()
            google_updated = True
        except Exception as exc:
            raise ServiceError(f"Failed to update Google Calendar event: {exc}") from exc

    timestamp = now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE schedule_blocks
            SET start_time = ?, end_time = ?, updated_at = ?
            WHERE id = ?
            """,
            (start_iso, end_iso, timestamp, block_id),
        )
        log_audit(
            conn,
            actor=actor,
            action="calendar.reschedule_block",
            workspace_id=block["workspace_id"],
            approved_by_user=True,
            details={
                "block_id": block_id,
                "old_start": block["start_time"],
                "old_end": block["end_time"],
                "new_start": start_iso,
                "new_end": end_iso,
                "google_updated": google_updated,
            },
        )
        updated_row = conn.execute(
            "SELECT * FROM schedule_blocks WHERE id = ?", (block_id,)
        ).fetchone()
        return {**dict(updated_row), "google_updated": google_updated}


def reschedule_google_event(
    google_event_id: str,
    new_start_time: str,
    new_end_time: str,
    actor: str = "dashboard_ui",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Doi gio truc tiep 1 su kien Google Calendar khi nguoi dung keo-tha tren giao dien."""
    cleaned_id = (google_event_id or "").strip()
    if not cleaned_id:
        raise ValidationError("Missing Google Calendar event ID.")
    if not is_google_calendar_configured():
        raise ValidationError("Google Calendar is not configured.")

    start_dt = _parse_iso_datetime(new_start_time, "new_start_time")
    end_dt = _parse_iso_datetime(new_end_time, "new_end_time")
    if end_dt <= start_dt:
        raise ValidationError("End time must be later than start time.")

    start_iso = _format_iso(start_dt)
    end_iso = _format_iso(end_dt)

    try:
        service = _get_google_calendar_service()
        updated = (
            service.events()
            .patch(
                calendarId=GOOGLE_CALENDAR_ID,
                eventId=cleaned_id,
                body={
                    "start": {"dateTime": start_iso, "timeZone": APP_TIMEZONE_NAME},
                    "end": {"dateTime": end_iso, "timeZone": APP_TIMEZONE_NAME},
                },
            )
            .execute()
        )
    except Exception as exc:
        raise ServiceError(f"Cannot move Google Calendar event: {exc}") from exc

    with db_session(db_path) as conn:
        log_audit(
            conn,
            actor=actor,
            action="calendar.reschedule_google_event",
            workspace_id=None,
            approved_by_user=True,
            details={
                "google_event_id": cleaned_id,
                "title": updated.get("summary", ""),
                "new_start": start_iso,
                "new_end": end_iso,
            },
        )

    return {
        "google_event_id": cleaned_id,
        "title": updated.get("summary", "(Untitled)"),
        "start_time": start_iso,
        "end_time": end_iso,
    }


def assign_category_to_schedule_block(
    block_id: int,
    category_id: int | None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Gan hoac doi danh muc mau cho 1 khoi lich Workbench va dong bo colorId sang Google Calendar."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM schedule_blocks WHERE id = ? AND sync_status != 'cancelled'",
            (block_id,),
        ).fetchone()
        if row is None:
            raise ValidationError(f"Schedule block #{block_id} not found.")
        block = dict(row)

    cat = (
        calendar_category_service.get_category(category_id, db_path=db_path)
        if category_id is not None
        else None
    )

    if block.get("google_event_id") and is_google_calendar_configured() and cat:
        try:
            service = _get_google_calendar_service()
            service.events().patch(
                calendarId=GOOGLE_CALENDAR_ID,
                eventId=block["google_event_id"],
                body={
                    "colorId": calendar_category_service.nearest_google_color_id(
                        cat["color_hex"]
                    )
                },
            ).execute()
        except Exception:
            pass

    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE schedule_blocks SET category_id = ?, updated_at = ? WHERE id = ?",
            (category_id, now_iso(), block_id),
        )
        updated = conn.execute(
            "SELECT * FROM schedule_blocks WHERE id = ?", (block_id,)
        ).fetchone()
        return dict(updated)


def assign_category_to_google_event(
    google_event_id: str,
    category_id: int | None,
    db_path: Path | None = None,
) -> None:
    """Gan hoac doi danh muc mau cho 1 su kien Google Calendar va dong bo colorId."""
    cleaned_id = (google_event_id or "").strip()
    if not cleaned_id:
        raise ValidationError("Missing Google Calendar event ID.")

    calendar_category_service.set_google_event_category(
        cleaned_id, category_id, db_path=db_path
    )
    if category_id is not None and is_google_calendar_configured():
        cat = calendar_category_service.get_category(category_id, db_path=db_path)
        if cat:
            try:
                service = _get_google_calendar_service()
                service.events().patch(
                    calendarId=GOOGLE_CALENDAR_ID,
                    eventId=cleaned_id,
                    body={
                        "colorId": calendar_category_service.nearest_google_color_id(
                            cat["color_hex"]
                        )
                    },
                ).execute()
            except Exception:
                pass

def connect_google_calendar(
    credentials_path: Path | None = None,
    token_path: Path | None = None,
) -> dict[str, Any]:
    """Mo trinh duyet cap quyen Google Calendar OAuth2 va luu token.json."""
    _get_google_calendar_service(
        credentials_path=credentials_path,
        token_path=token_path,
    )
    return get_calendar_connection_status(
        credentials_path=credentials_path,
        token_path=token_path,
    )


def disconnect_google_calendar(token_path: Path | None = None) -> bool:
    """Ngat ket noi Google Calendar bang cach xoa file token.json."""
    tok_file = token_path or GOOGLE_TOKEN_PATH
    if tok_file.exists():
        tok_file.unlink(missing_ok=True)
        return True
    return False