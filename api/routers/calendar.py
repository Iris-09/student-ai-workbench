from __future__ import annotations

import inspect
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.config import APP_TZ
from src.services import calendar_category_service, calendar_service

router = APIRouter()


class ScheduleBlockCreate(BaseModel):
    workspace_id: str
    title: str
    start_time: str
    end_time: str
    category_id: int | None = None
    sync_to_google: bool = False


class ScheduleBlockReschedule(BaseModel):
    start_time: str
    end_time: str
    check_google: bool = True


class CategoryAssign(BaseModel):
    category_id: int | None = None


class CategoryCreate(BaseModel):
    name: str
    color_hex: str = "#3B82F6"


def _safe_delete_block(block_id: int) -> None:
    fn = getattr(calendar_service, "delete_schedule_block", None)
    if fn is None:
        raise RuntimeError("calendar_service.delete_schedule_block is not available.")
    params = inspect.signature(fn).parameters
    kwargs = {"confirmed_by_user": True} if "confirmed_by_user" in params else {}
    if "block_id" in params:
        fn(block_id=block_id, **kwargs)
    else:
        fn(block_id, **kwargs)


@router.get("/events")
def list_events(
    start_date: str | None = None,
    end_date: str | None = None,
    include_google: bool = True,
) -> dict[str, Any]:
    now_dt = datetime.now(APP_TZ)
    s_date = start_date or (now_dt - timedelta(days=14)).strftime("%Y-%m-%d")
    e_date = end_date or (now_dt + timedelta(days=45)).strftime("%Y-%m-%d")
    try:
        blocks = calendar_service.list_schedule_blocks(
            start_date=s_date,
            end_date=e_date,
            include_google=include_google,
        )
        gc_cat_map = calendar_category_service.get_google_event_category_map()
        categories = calendar_category_service.list_categories()
        return {
            "events": blocks,
            "google_event_categories": gc_cat_map,
            "categories": categories,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/events")
def create_event(body: ScheduleBlockCreate) -> dict[str, Any]:
    try:
        return calendar_service.create_schedule_block(
            workspace_id=body.workspace_id,
            title=body.title.strip(),
            start_time=body.start_time,
            end_time=body.end_time,
            category_id=body.category_id,
            sync_to_google=body.sync_to_google,
            confirmed_by_user=True,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/events/{event_id}/reschedule")
def reschedule_event(event_id: str, body: ScheduleBlockReschedule) -> dict[str, Any]:
    """event_id dang 'wb_<id>' (Workbench) hoac 'gc_<google_event_id>' (Google)."""
    try:
        if event_id.startswith("wb_"):
            return calendar_service.reschedule_schedule_block(
                block_id=int(event_id[3:]),
                new_start_time=body.start_time,
                new_end_time=body.end_time,
                check_google=body.check_google,
            )
        if event_id.startswith("gc_"):
            return calendar_service.reschedule_google_event(
                google_event_id=event_id[3:],
                new_start_time=body.start_time,
                new_end_time=body.end_time,
            )
        raise ValueError(f"Unsupported event_id format: {event_id}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/events/{event_id}/category")
def assign_event_category(event_id: str, body: CategoryAssign) -> dict[str, Any]:
    try:
        if event_id.startswith("wb_"):
            calendar_service.assign_category_to_schedule_block(
                int(event_id[3:]), body.category_id
            )
        elif event_id.startswith("gc_"):
            calendar_service.assign_category_to_google_event(
                event_id[3:], body.category_id
            )
        else:
            raise ValueError(f"Unsupported event_id format: {event_id}")
        return {"updated": True, "event_id": event_id, "category_id": body.category_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/events/{block_id}")
def delete_event(block_id: int) -> dict[str, Any]:
    try:
        _safe_delete_block(block_id)
        return {"deleted": True, "block_id": block_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Custom Color Categories ---
@router.get("/categories")
def list_categories() -> list[dict[str, Any]]:
    return calendar_category_service.list_categories()


@router.post("/categories")
def create_category(body: CategoryCreate) -> dict[str, Any]:
    try:
        return calendar_category_service.create_category(body.name, body.color_hex)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/categories/{category_id}")
def update_category(category_id: int, body: CategoryCreate) -> dict[str, Any]:
    try:
        calendar_category_service.update_category(category_id, body.name, body.color_hex)
        return {"updated": True, "id": category_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/categories/{category_id}")
def delete_category(category_id: int) -> dict[str, Any]:
    calendar_category_service.delete_category(category_id)
    return {"deleted": True, "id": category_id}


# --- Google Calendar OAuth ---
@router.post("/google/connect")
def connect_google_calendar() -> dict[str, Any]:
    try:
        calendar_service.connect_google_calendar()
        return calendar_service.get_calendar_connection_status()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/google/disconnect")
def disconnect_google_calendar() -> dict[str, Any]:
    calendar_service.disconnect_google_calendar()
    return calendar_service.get_calendar_connection_status()