from __future__ import annotations

from typing import Any

from src.services import subject_index_service


def list_subject_index_l0_tool(workspace_id: str) -> dict[str, Any]:
    """L0: Get quick 1-2 line abstracts of all source documents in a subject workspace.
    Always call this first to see which file is relevant before reading full content.
    """
    return subject_index_service.get_l0_index(workspace_id)


def read_subject_overview_l1_tool(workspace_id: str, filename: str) -> dict[str, Any]:
    """L1: Read the structured page-by-page or heading outline of a specific document
    to pinpoint exact pages/lines before opening L2 details.
    """
    return {
        "workspace_id": workspace_id,
        "filename": filename,
        "overview_l1": subject_index_service.get_l1_overview(workspace_id, filename),
    }


def read_subject_detail_l2_tool(
    workspace_id: str,
    filename: str,
    start_unit: int = 1,
    end_unit: int = 3,
) -> dict[str, Any]:
    """L2: Read exact pages (for PDF) or lines (for MD/TXT) from the original file.
    Always cite the filename and page/line numbers in your answer.
    """
    return subject_index_service.read_l2_slice(
        workspace_id=workspace_id,
        filename=filename,
        start_unit=start_unit,
        end_unit=end_unit,
    )


def search_subject_sources_tool(workspace_id: str, query: str) -> dict[str, Any]:
    """Search for a keyword across all PDF/MD/TXT sources in a subject workspace
    and return matching snippets with exact filenames and page/line citations.
    """
    return {
        "workspace_id": workspace_id,
        "query": query,
        "hits": subject_index_service.search_subject_sources(workspace_id, query),
    }