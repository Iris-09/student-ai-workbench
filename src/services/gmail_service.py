from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from src.config import (
    APP_TZ,
    GOOGLE_CREDENTIALS_PATH,
    GOOGLE_GMAIL_TOKEN_PATH,
    SECRETS_DIR,
    ensure_data_dirs,
)
from src.services.workspace_service import ServiceError, ValidationError

GMAIL_READONLY_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
GMAIL_ACCOUNTS_INDEX_PATH = SECRETS_DIR / "gmail_accounts.json"


def is_gmail_configured(credentials_path: Path | None = None) -> bool:
    """Kiem tra xem file OAuth credentials.json da ton tai chua."""
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH
    return cred_file.exists() and cred_file.is_file()


def _slugify_account_id(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", (label or "").strip().lower()).strip("_")
    return slug or f"acc_{int(datetime.now(APP_TZ).timestamp())}"


def _save_accounts_index(accounts: list[dict[str, Any]]) -> None:
    ensure_data_dirs()
    GMAIL_ACCOUNTS_INDEX_PATH.write_text(
        json.dumps(accounts, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _load_accounts_index() -> list[dict[str, Any]]:
    """Doc danh sach tai khoan Gmail da ket noi va tu dong dong bo file gmail_token.json cu neu co."""
    ensure_data_dirs()
    accounts: list[dict[str, Any]] = []
    if GMAIL_ACCOUNTS_INDEX_PATH.exists():
        try:
            raw = json.loads(GMAIL_ACCOUNTS_INDEX_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                accounts = [a for a in raw if isinstance(a, dict)]
        except Exception:
            accounts = []

    # Loc bo cac muc ma file token khong con ton tai
    valid_accounts: list[dict[str, Any]] = []
    changed = False
    for acc in accounts:
        tok_name = acc.get("token_file")
        if tok_name and (SECRETS_DIR / tok_name).exists():
            valid_accounts.append(acc)
        else:
            changed = True

    # Tu dong nhan dien file gmail_token.json don le tu ban M9.2
    if GOOGLE_GMAIL_TOKEN_PATH.exists() and not any(
        a.get("token_file") == GOOGLE_GMAIL_TOKEN_PATH.name for a in valid_accounts
    ):
        email_addr = ""
        try:
            svc = _build_gmail_client_from_token(GOOGLE_GMAIL_TOKEN_PATH)
            prof = svc.users().getProfile(userId="me").execute()
            email_addr = prof.get("emailAddress", "")
        except Exception:
            pass
        valid_accounts.insert(
            0,
            {
                "id": "primary",
                "label": "Primary",
                "email": email_addr,
                "token_file": GOOGLE_GMAIL_TOKEN_PATH.name,
            },
        )
        changed = True

    if changed:
        _save_accounts_index(valid_accounts)

    return valid_accounts


def _build_gmail_client_from_token(
    tok_file: Path,
    credentials_path: Path | None = None,
    allow_interactive: bool = False,
):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    ensure_data_dirs()
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH

    creds = None
    if tok_file.exists():
        creds = Credentials.from_authorized_user_file(str(tok_file), GMAIL_READONLY_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            tok_file.write_text(creds.to_json(), encoding="utf-8")
        elif allow_interactive:
            if not cred_file.exists():
                raise ValidationError(
                    f"OAuth credentials file not found at '{cred_file}'. "
                    "Place credentials.json in data/secrets/ first."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(cred_file), GMAIL_READONLY_SCOPES
            )
            creds = flow.run_local_server(port=0)
            tok_file.write_text(creds.to_json(), encoding="utf-8")
        else:
            raise ValidationError(
                f"Gmail token '{tok_file.name}' is missing or expired. Reconnect in Settings."
            )

    return build("gmail", "v1", credentials=creds)


def list_connected_accounts() -> list[dict[str, Any]]:
    """Tra ve danh sach cac tai khoan Gmail dang hoat dong."""
    return _load_accounts_index()


def connect_gmail_account(
    label: str = "Personal",
    credentials_path: Path | None = None,
) -> dict[str, Any]:
    """Mo trinh duyet cap quyen doc Gmail (read-only) va luu them tai khoan moi."""
    clean_label = (label or "").strip() or "Personal"
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH
    if not cred_file.exists():
        raise ValidationError(
            f"OAuth credentials file not found at '{cred_file}'. "
            "Place credentials.json in data/secrets/ first."
        )

    accounts = _load_accounts_index()
    base_id = _slugify_account_id(clean_label)
    acc_id = base_id
    counter = 2
    existing_ids = {a["id"] for a in accounts}
    while acc_id in existing_ids:
        acc_id = f"{base_id}_{counter}"
        counter += 1

    tok_file = SECRETS_DIR / f"gmail_token_{acc_id}.json"
    service = _build_gmail_client_from_token(
        tok_file, credentials_path=cred_file, allow_interactive=True
    )
    profile = service.users().getProfile(userId="me").execute()
    email_addr = (profile.get("emailAddress") or "").strip()

    # Neu dia chi email nay da ton tai thi cap nhat nhan & token thay vi tao trung
    for acc in accounts:
        if email_addr and acc.get("email", "").lower() == email_addr.lower():
            old_tok = SECRETS_DIR / acc["token_file"]
            if old_tok.exists() and old_tok != tok_file:
                old_tok.unlink(missing_ok=True)
            acc["label"] = clean_label
            acc["token_file"] = tok_file.name
            _save_accounts_index(accounts)
            return acc

    new_entry = {
        "id": acc_id,
        "label": clean_label,
        "email": email_addr,
        "token_file": tok_file.name,
    }
    accounts.append(new_entry)
    _save_accounts_index(accounts)
    return new_entry


def disconnect_gmail_account(account_id: str) -> bool:
    """Ngat ket noi va xoa file token cua 1 tai khoan Gmail."""
    accounts = _load_accounts_index()
    kept: list[dict[str, Any]] = []
    removed = False
    for acc in accounts:
        if acc.get("id") == account_id:
            tok_path = SECRETS_DIR / acc.get("token_file", "")
            if tok_path.exists():
                tok_path.unlink(missing_ok=True)
            removed = True
        else:
            kept.append(acc)
    if removed:
        _save_accounts_index(kept)
    return removed


def get_gmail_connection_status(
    credentials_path: Path | None = None,
    token_path: Path | None = None,
) -> dict[str, Any]:
    """Tra ve trang thai ket noi Gmail API (ho tro da tai khoan)."""
    cred_file = credentials_path or GOOGLE_CREDENTIALS_PATH
    if token_path is not None:
        authorized = token_path.exists()
        accounts = (
            [{"id": "custom", "label": "Primary", "email": "", "token_file": token_path.name}]
            if authorized
            else []
        )
    else:
        accounts = _load_accounts_index()
        authorized = len(accounts) > 0

    return {
        "google_credentials_found": cred_file.exists(),
        "gmail_token_authorized": authorized,
        "account_count": len(accounts),
        "accounts": [
            {"id": a["id"], "label": a["label"], "email": a.get("email", "")}
            for a in accounts
        ],
        "credentials_expected_path": str(cred_file),
        "mode": (
            "gmail_connected"
            if authorized
            else ("gmail_ready_to_authorize" if cred_file.exists() else "disabled")
        ),
    }


def _parse_email_dt(raw_date: str | None) -> tuple[float, str]:
    """Tra ve (timestamp de sap xep, chuoi YYYY-MM-DD HH:MM theo APP_TZ)."""
    if not raw_date:
        return 0.0, ""
    try:
        dt = parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=APP_TZ)
        local_dt = dt.astimezone(APP_TZ)
        return local_dt.timestamp(), local_dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return 0.0, raw_date[:25]


def _extract_header(headers: list[dict[str, str]], name: str) -> str:
    target = name.lower()
    for h in headers:
        if h.get("name", "").lower() == target:
            return h.get("value", "").strip()
    return ""


def _decode_b64url(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_plain_text(payload: dict[str, Any]) -> str:
    """Trich xuat noi dung van ban thuan tu payload Gmail."""
    mime = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data")
    if mime == "text/plain" and body_data:
        return _decode_b64url(body_data).strip()

    parts = payload.get("parts") or []
    plain_chunks: list[str] = []
    html_chunks: list[str] = []

    for part in parts:
        p_mime = part.get("mimeType", "")
        if p_mime.startswith("multipart/"):
            nested = _extract_plain_text(part)
            if nested:
                plain_chunks.append(nested)
        elif p_mime == "text/plain":
            raw = part.get("body", {}).get("data")
            if raw:
                plain_chunks.append(_decode_b64url(raw).strip())
        elif p_mime == "text/html":
            raw = part.get("body", {}).get("data")
            if raw:
                html_chunks.append(_decode_b64url(raw))

    if plain_chunks:
        return "\n".join(plain_chunks).strip()
    if html_chunks:
        text = re.sub(r"<style.*?>.*?</style>", " ", " ".join(html_chunks), flags=re.S | re.I)
        text = re.sub(r"<script.*?>.*?</script>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()
    if body_data:
        return _decode_b64url(body_data).strip()
    return ""


def _resolve_target_accounts(
    account: str | None = None,
    token_path: Path | None = None,
) -> list[dict[str, Any]]:
    if token_path is not None:
        if not token_path.exists():
            raise ValidationError(f"Gmail token not found at '{token_path}'.")
        return [{"id": "custom", "label": "Primary", "email": "", "token_path": token_path}]

    accounts = _load_accounts_index()
    if not accounts:
        raise ValidationError("No Gmail accounts connected yet.")

    if account and account.strip():
        needle = account.strip().lower()
        matched = [
            a
            for a in accounts
            if needle in a.get("id", "").lower()
            or needle in a.get("label", "").lower()
            or needle in a.get("email", "").lower()
        ]
        if not matched:
            avail = ", ".join(f"{a['label']} ({a.get('email') or a['id']})" for a in accounts)
            raise ValidationError(f"No connected Gmail account matching '{account}'. Available: {avail}")
        accounts = matched

    return [{**a, "token_path": SECRETS_DIR / a["token_file"]} for a in accounts]


def list_recent_emails(
    days: int = 2,
    max_results: int = 15,
    unread_only: bool = False,
    exclude_noise: bool = True,
    query: str | None = None,
    account: str | None = None,
    credentials_path: Path | None = None,
    token_path: Path | None = None,
) -> list[dict[str, Any]]:
    """
    Lay danh sach email gan day tu 1 hoac tat ca tai khoan Gmail da ket noi.
    """
    days = max(1, min(int(days), 30))
    max_results = max(1, min(int(max_results), 30))

    q_parts = ["in:inbox", f"newer_than:{days}d"]
    if unread_only:
        q_parts.append("is:unread")
    if exclude_noise:
        q_parts.append("category:primary")
    if query and query.strip():
        q_parts.append(query.strip())

    full_query = " ".join(q_parts)
    targets = _resolve_target_accounts(account=account, token_path=token_path)

    merged: list[tuple[float, dict[str, Any]]] = []
    errors: list[str] = []

    for acc in targets:
        try:
            service = _build_gmail_client_from_token(
                acc["token_path"], credentials_path=credentials_path, allow_interactive=False
            )
            resp = (
                service.users()
                .messages()
                .list(userId="me", q=full_query, maxResults=max_results)
                .execute()
            )
            msg_refs = resp.get("messages") or []
            auth_user = acc.get("email") or "0"

            for ref in msg_refs:
                mid = ref["id"]
                msg = (
                    service.users()
                    .messages()
                    .get(
                        userId="me",
                        id=mid,
                        format="metadata",
                        metadataHeaders=["From", "Subject", "Date"],
                    )
                    .execute()
                )
                headers = msg.get("payload", {}).get("headers", [])
                label_ids = msg.get("labelIds") or []
                ts, fmt_date = _parse_email_dt(_extract_header(headers, "Date"))
                merged.append(
                    (
                        ts,
                        {
                            "id": mid,
                            "thread_id": msg.get("threadId", ""),
                            "account_id": acc["id"],
                            "account_label": acc["label"],
                            "account_email": acc.get("email", ""),
                            "from": _extract_header(headers, "From") or "(Unknown sender)",
                            "subject": _extract_header(headers, "Subject") or "(No subject)",
                            "date": fmt_date,
                            "snippet": (msg.get("snippet") or "").strip(),
                            "is_unread": "UNREAD" in label_ids,
                            "gmail_url": f"https://mail.google.com/mail/?authuser={auth_user}#inbox/{mid}",
                        },
                    )
                )
        except Exception as exc:
            errors.append(f"{acc['label']}: {exc}")

    if not merged and errors:
        raise ServiceError("Failed to fetch Gmail messages: " + "; ".join(errors))

    merged.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in merged[:max_results]]


def get_email_detail(
    message_id: str,
    max_chars: int = 3000,
    account: str | None = None,
    credentials_path: Path | None = None,
    token_path: Path | None = None,
) -> dict[str, Any]:
    """Doc chi tiet noi dung 1 email cu the (tu dong do qua cac tai khoan da ket noi)."""
    cleaned_id = (message_id or "").strip()
    if not cleaned_id:
        raise ValidationError("message_id cannot be empty.")

    targets = _resolve_target_accounts(account=account, token_path=token_path)
    last_err: Exception | None = None

    for acc in targets:
        try:
            service = _build_gmail_client_from_token(
                acc["token_path"], credentials_path=credentials_path, allow_interactive=False
            )
            msg = (
                service.users()
                .messages()
                .get(userId="me", id=cleaned_id, format="full")
                .execute()
            )
            payload = msg.get("payload") or {}
            headers = payload.get("headers") or []
            body_text = _extract_plain_text(payload)
            if len(body_text) > max_chars:
                body_text = body_text[:max_chars].rstrip() + "\n...[truncated]"

            _, fmt_date = _parse_email_dt(_extract_header(headers, "Date"))
            auth_user = acc.get("email") or "0"

            return {
                "id": cleaned_id,
                "account_id": acc["id"],
                "account_label": acc["label"],
                "account_email": acc.get("email", ""),
                "from": _extract_header(headers, "From") or "(Unknown sender)",
                "to": _extract_header(headers, "To"),
                "subject": _extract_header(headers, "Subject") or "(No subject)",
                "date": fmt_date,
                "snippet": (msg.get("snippet") or "").strip(),
                "body": body_text,
                "gmail_url": f"https://mail.google.com/mail/?authuser={auth_user}#inbox/{cleaned_id}",
            }
        except Exception as exc:
            last_err = exc
            continue

    raise ServiceError(f"Failed to read email '{cleaned_id}': {last_err}")