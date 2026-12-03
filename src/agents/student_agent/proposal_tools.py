from __future__ import annotations

from typing import Any

from src.services import proposal_service


def propose_task_tool(
    workspace_id: str,
    title: str,
    priority: str = "medium",
    deadline: str | None = None,
    reason: str = "",
) -> dict[str, Any]:
    """Queue a proposed task card in the UI for 1-click user approval.
    Use this during Daily Briefing, Gmail Triage, or planning when suggesting new tasks
    instead of creating them without confirmation.

    Args:
        workspace_id: Target workspace ID (e.g. 'course_...').
        title: Concise task title.
        priority: One of 'low', 'medium', 'high', 'urgent'.
        deadline: Optional due date in 'YYYY-MM-DD' format.
        reason: Short context (e.g. 'From UIT email about Lab 3 submission').
    """
    prop = proposal_service.create_task_proposal(
        workspace_id=workspace_id,
        title=title,
        priority=priority,
        deadline=deadline,
        reason=reason,
    )
    return {"status": "queued_for_approval", "proposal": prop}


def propose_schedule_block_tool(
    workspace_id: str,
    title: str,
    start_time: str,
    end_time: str,
    reason: str = "",
) -> dict[str, Any]:
    """Queue a proposed calendar block card in the UI for 1-click user approval.
    Use this when suggesting a study session, meeting, or exam block from emails or planning.

    Args:
        workspace_id: Target workspace ID.
        title: Concise event title.
        start_time: ISO datetime string (e.g. '2026-12-04T09:00:00+07:00').
        end_time: ISO datetime string (e.g. '2026-12-04T11:00:00+07:00').
        reason: Short context (e.g. 'Rescheduled class from lecturer email').
    """
    prop = proposal_service.create_schedule_proposal(
        workspace_id=workspace_id,
        title=title,
        start_time=start_time,
        end_time=end_time,
        reason=reason,
    )
    return {"status": "queued_for_approval", "proposal": prop}


def list_pending_proposals_tool() -> dict[str, Any]:
    """List all currently pending task and calendar proposals waiting for user approval."""
    items = proposal_service.list_pending_proposals()
    return {"count": len(items), "proposals": items}