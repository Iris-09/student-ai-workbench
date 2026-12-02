from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dotenv import load_dotenv

# Thu muc goc cua du an: C:\Users\Hoang\dev\student-ai-workbench
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Nap cac bien moi truong tu file .env o thu muc goc
load_dotenv(PROJECT_ROOT / ".env")

# Duong dan luu tru du lieu cuc bo
DATA_DIR = PROJECT_ROOT / "data"
DB_DIR = DATA_DIR / "db"
WORKBENCH_DB_PATH = DB_DIR / "workbench.db"
ADK_SESSION_DB_PATH = DB_DIR / "adk_sessions.db"

# Duong dan he thong Handoff (M2)
HANDOFF_DIR = DATA_DIR / "handoff"
HANDOFF_INBOX_DIR = HANDOFF_DIR / "inbox"
HANDOFF_PROCESSED_DIR = HANDOFF_DIR / "processed"
HANDOFF_REJECTED_DIR = HANDOFF_DIR / "rejected"

# Duong dan Workspace & Template cho Subject Agent (M3)
# Duong dan bao mat OAuth Google Calendar (M5)
SECRETS_DIR = DATA_DIR / "secrets"
GOOGLE_CREDENTIALS_PATH = SECRETS_DIR / "credentials.json"
GOOGLE_TOKEN_PATH = SECRETS_DIR / "token.json"
GOOGLE_GMAIL_TOKEN_PATH = SECRETS_DIR / "gmail_token.json"
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "primary").strip()
WORKSPACES_DIR = PROJECT_ROOT / "workspaces"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
SUBJECT_TEMPLATE_DIR = TEMPLATES_DIR / "subject_workspace_template"
CODING_TEMPLATE_DIR = TEMPLATES_DIR / "coding_workspace_template"

# Cau hinh model & mui gio
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
STUDENT_AGENT_MODEL = os.getenv("STUDENT_AGENT_MODEL", GEMINI_MODEL).strip()
SUBJECT_AGENT_MODEL = os.getenv("SUBJECT_AGENT_MODEL", "gemini-3.8-flash").strip()
_DEFAULT_FALLBACK_CHAIN = "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.5-flash-lite"


def _parse_model_chain(raw_value: str) -> list[str]:
    models = [m.strip() for m in raw_value.split(",") if m.strip()]
    return models or ["gemini-3.5-flash-lite"]


MODEL_FALLBACK_CHAIN = _parse_model_chain(
    os.getenv("MODEL_FALLBACK_CHAIN", _DEFAULT_FALLBACK_CHAIN)
)
APP_TIMEZONE_NAME = os.getenv("APP_TIMEZONE", "Asia/Ho_Chi_Minh").strip()


def _load_timezone():
    """Lay mui gio Asia/Ho_Chi_Minh; du phong UTC+07:00 neu Windows chua cai goi tzdata."""
    try:
        return ZoneInfo(APP_TIMEZONE_NAME)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=7))


APP_TZ = _load_timezone()
USER_NAME = os.getenv("USER_NAME", "Student").strip() or "Student"
APP_LANGUAGE = os.getenv("APP_LANGUAGE", "vi").strip().lower()
if APP_LANGUAGE not in ("vi", "en"):
    APP_LANGUAGE = "vi"


def now_iso() -> str:
    """Tra ve thoi gian hien tai theo chuan ISO-8601 kem mui gio +07:00."""
    return datetime.now(APP_TZ).isoformat(timespec="seconds")


def ensure_data_dirs() -> None:
    """Tu dong tao cac thu muc du lieu can thiet neu chua ton tai."""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    (DB_DIR / "backups").mkdir(parents=True, exist_ok=True)
    HANDOFF_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    HANDOFF_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    HANDOFF_REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)