from __future__ import annotations

from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from src.services import (
    subject_index_service,
    subject_service,
    workspace_admin_service,
)

router = APIRouter()


@router.get("/{subject_id}/context")
def get_subject_context(subject_id: str) -> dict[str, Any]:
    try:
        ctx = subject_service.get_subject_context(subject_id)
        docs = subject_service.list_source_documents(subject_id)
        idx = subject_index_service.get_l0_index(subject_id)
        return {
            "context": ctx,
            "sources": docs,
            "l0_index": idx,
        }
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{subject_id}/sources")
async def upload_source_file(subject_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    try:
        raw = await file.read()
        workspace_admin_service.save_uploaded_source_file(subject_id, file.filename, raw)
        subject_index_service.sync_subject_index(subject_id, force=False)
        return {"uploaded": True, "filename": file.filename}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{subject_id}/sources/{filename}")
def delete_source_file(subject_id: str, filename: str) -> dict[str, Any]:
    try:
        workspace_admin_service.delete_subject_file(subject_id, "sources", filename)
        subject_index_service.sync_subject_index(subject_id, force=False)
        return {"deleted": True, "filename": filename}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{subject_id}/index/sync")
def sync_subject_index(subject_id: str, force: bool = True) -> dict[str, Any]:
    subject_index_service.sync_subject_index(subject_id, force=force)
    return subject_index_service.get_l0_index(subject_id)


@router.get("/{subject_id}/index/l1/{filename}")
def get_l1_overview(subject_id: str, filename: str) -> dict[str, Any]:
    return {
        "filename": filename,
        "overview": subject_index_service.get_l1_overview(subject_id, filename),
    }


@router.get("/{subject_id}/notes/{filename}")
def read_confirmed_note(subject_id: str, filename: str) -> dict[str, Any]:
    try:
        return subject_service.read_confirmed_note(subject_id, filename)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{subject_id}/notes/{filename}")
def delete_confirmed_note(subject_id: str, filename: str) -> dict[str, Any]:
    try:
        workspace_admin_service.delete_subject_file(subject_id, "confirmed_notes", filename)
        return {"deleted": True, "filename": filename}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{subject_id}/progress/{chapter_code}")
def delete_chapter_progress(subject_id: str, chapter_code: str) -> dict[str, Any]:
    workspace_admin_service.delete_study_progress_chapter(subject_id, chapter_code)
    return {"deleted": True, "chapter_code": chapter_code}