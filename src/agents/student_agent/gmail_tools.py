from __future__ import annotations

from typing import Any

from src.services import gmail_service


def check_gmail_status_tool() -> dict[str, Any]:
    """Check connected Gmail accounts (read-only) and their labels/emails for the current user."""
    return gmail_service.get_gmail_connection_status()


def list_recent_emails_tool(
    days: int = 2,
    max_results: int = 15,
    unread_only: bool = False,
    primary_only: bool = True,
    query: str = "",
    account: str = "",
) -> dict[str, Any]:
    """
    Fetch recent inbox emails (read-only) across all connected Gmail accounts (or filter by `account` label/email).
    Each email includes `account_label` and `account_email` so you can tell which inbox it came from.
    """
    status = gmail_service.get_gmail_connection_status()
    if not status["gmail_token_authorized"]:
        return {
            "status": "not_connected",
            "message": (
                "No Gmail account is connected yet. The user can add one or more Gmail accounts "
                "under Settings & System in the sidebar."
            ),
            "emails": [],
        }

    try:
        emails = gmail_service.list_recent_emails(
            days=days,
            max_results=max_results,
            unread_only=unread_only,
            exclude_noise=primary_only,
            query=query.strip() or None,
            account=account.strip() or None,
        )
        return {
            "status": "ok",
            "connected_accounts": status["accounts"],
            "count": len(emails),
            "emails": emails,
        }
    except Exception as exc:
        return {
            "status": "error",
            "message": str(exc),
            "emails": [],
        }


def read_email_detail_tool(message_id: str, account: str = "") -> dict[str, Any]:
    """Read the full plain-text body of a specific email by its message_id (optionally specifying `account`)."""
    status = gmail_service.get_gmail_connection_status()
    if not status["gmail_token_authorized"]:
        return {
            "status": "not_connected",
            "message": "No Gmail account is connected yet.",
        }

    try:
        detail = gmail_service.get_email_detail(
            message_id=message_id,
            account=account.strip() or None,
        )
        return {"status": "ok", "email": detail}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


GMAIL_TOOLS = [
    check_gmail_status_tool,
    list_recent_emails_tool,
    read_email_detail_tool,
]