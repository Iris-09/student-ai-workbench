from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services import (
    project_wiki_service,
    workspace_admin_service,
    workspace_service,
)

router = APIRouter()


class WorkspaceCreate(BaseModel):
    name: str
    type: str = "subject"  # "subject" | "project"
    course_code: str = ""
    semester: str = ""


class WorkspaceUpdate(BaseModel):
    name: str
    description: str = ""
    progress_percent: int | None = None
    course_code: str | None = None
    semester: str | None = None


class WikiRootPathUpdate(BaseModel):
    root_path: str


class WikiContentUpdate(BaseModel):
    content: str


@router.get("")
def list_workspaces() -> list[dict[str, Any]]:
    return workspace_service.list_workspaces()


@router.get("/overview")
def get_workspaces_overview() -> list[dict[str, Any]]:
    return workspace_service.get_all_workspaces_overview()


@router.post("")
def create_workspace(body: WorkspaceCreate) -> dict[str, Any]:
    try:
        return workspace_admin_service.create_workspace(
            name=body.name,
            ws_type=body.type,
            course_code=body.course_code,
            semester=body.semester,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{workspace_id}")
def get_workspace_detail(workspace_id: str) -> dict[str, Any]:
    try:
        return workspace_admin_service.get_workspace_detail(workspace_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{workspace_id}")
def update_workspace(workspace_id: str, body: WorkspaceUpdate) -> dict[str, Any]:
    try:
        workspace_admin_service.update_workspace_info(
            workspace_id=workspace_id,
            name=body.name,
            description=body.description,
            progress_percent=body.progress_percent,
            course_code=body.course_code,
            semester=body.semester,
        )
        return workspace_admin_service.get_workspace_detail(workspace_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{workspace_id}")
def delete_workspace(workspace_id: str) -> dict[str, Any]:
    try:
        workspace_admin_service.delete_workspace(workspace_id)
        return {"deleted": True, "workspace_id": workspace_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Project Wiki & Handoff Insights ---
@router.get("/{workspace_id}/wiki")
def get_project_wiki(workspace_id: str) -> dict[str, Any]:
    return {
        "insights": project_wiki_service.get_latest_handoff_insights(workspace_id),
        "context": project_wiki_service.read_project_context(workspace_id),
    }


@router.put("/{workspace_id}/wiki/root-path")
def set_wiki_root_path(workspace_id: str, body: WikiRootPathUpdate) -> dict[str, Any]:
    try:
        project_wiki_service.save_project_root_path(workspace_id, body.root_path)
        return project_wiki_service.read_project_context(workspace_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/{workspace_id}/wiki/content")
def save_wiki_content(workspace_id: str, body: WikiContentUpdate) -> dict[str, Any]:
    try:
        saved_path = project_wiki_service.save_project_context(workspace_id, body.content)
        return {"saved": True, "path": str(saved_path)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc