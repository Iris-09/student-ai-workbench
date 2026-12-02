# Maintenance, Backup & Git Security — Personal Student AI Workbench

Technical reference containing ready-to-run Windows Command Prompt commands for backing up data, tuning models, fixing stuck ports, maintaining Google Calendar OAuth2, and keeping sensitive files out of Git.

*(Always open Command Prompt in `<project-root>` and activate `.venv\Scripts\activate` before running the Python commands below.)*

---

## 1. Backup & Restore

All critical personal data lives in **3 local locations** (excluded from Git via `.gitignore`, so back them up regularly to an external drive or cloud storage):
1. `data\db\workbench.db` — All workspaces, tasks, schedules, study progress, quick notes, and chat history.
2. `workspaces\` — All uploaded PDF/MD study materials and `confirmed_notes/`.
3. `.env` and `data\secrets\` — Your Gemini API Key and Google Calendar credentials (`credentials.json`, `token.json`).

### Quick Backup Command (replace `<backup-dir>` with your destination folder)
```bat
mkdir "<backup-dir>" 2>nul
copy /Y data\db\workbench.db "<backup-dir>\"
xcopy /E /I /Y workspaces "<backup-dir>\workspaces"
```

### Restore on a New PC or Fresh Install
1. Download/clone the repository, open the folder, and run **`setup.bat`** (or create `.venv` and run `pip install -r requirements.txt`).
2. Copy your backed-up `.env`, `data\secrets\credentials.json`, `data\db\workbench.db`, and `workspaces\` into their original locations.
3. Launch **`launch_workbench.vbs`** (or `run_dashboard.bat`) — migrations run automatically on startup.

---

## 2. Model Configuration & API Error Handling (`.env`)

Open `.env` in `<project-root>` to customize runtime behavior:
- **API Key:** `GOOGLE_API_KEY=...`
- **Personalization & Locale:** `USER_NAME=...`, `APP_LANGUAGE=en` (or `vi`), `APP_TIMEZONE=Asia/Qatar` (or any IANA timezone).
- **Student Agent Model:** `STUDENT_AGENT_MODEL=gemini-3.5-flash-lite`
- **Subject Agent Fallback Chain:**
  ```env
  MODEL_FALLBACK_CHAIN=gemini-4-hydrogen,gemini-3.8-flash,gemini-3.5-flash-lite
  ```
  *(Built-in `503` Retry: Each model automatically retries up to 2 times with `1.5s → 3.0s` backoff on transient `503`/`UNAVAILABLE` errors before falling back to the next model.)*
- **Important:** After editing `.env`, stop the server (**⚙️ Settings & System → 🛑 Stop Server** or `Ctrl + C`) and restart the app to apply changes.

---

## 3. Troubleshooting: Port 8501 Already in Use

If you see `Port 8501 is not available` or the app is stuck on an old error screen while running in the background:

1. **Terminate the background process holding port `8501`:**
   ```bat
   for /f "tokens=5" %a in ('netstat -aon ^| findstr :8501 ^| findstr LISTENING') do taskkill /F /PID %a
   ```
2. **Restart the app** via `launch_workbench.vbs` or `run_dashboard.bat`.

---

## 4. Google Calendar Maintenance (OAuth2 Token)

If the Schedule tab or Student Agent reports `invalid_grant`, `RefreshError`, or lost calendar access:
1. Delete the expired token:
   ```bat
   del data\secrets\token.json
   ```
2. Re-run authorization:
   ```bat
   python -c "from src.services.calendar_service import _get_google_calendar_service; _get_google_calendar_service(); print('OK')"
   ```
3. Sign in via the browser window. *(See `USER_GUIDE.md` Section 5 to publish your OAuth app so tokens auto-refresh long-term.)*

---

## 5. SQLite Maintenance & Automated Tests

### Re-run All Database Migrations (Safe & Idempotent)
```bat
python -c "from src.db.migrate import run_migrations; run_migrations(); print('Migrations OK')"
```

### Clear Dashboard Chat History (Optional Cleanup)
```bat
python -c "from src.db.connection import db_session; c = db_session(); conn = c.__enter__(); conn.execute('DELETE FROM ui_chat_messages'); conn.execute('DELETE FROM ui_chat_sessions'); c.__exit__(None, None, None); print('Cleared all UI chat history!')"
```

### Run Full Automated Test Suite (Stop the Dashboard Server First)
```bat
for %f in (tests\test_*.py) do (echo === Running %~nf === & python -m tests.%~nf)
```

---

## 6. Dependencies & Streamlit Warnings

- **Update `requirements.txt` after installing new packages:**
  ```bat
  pip freeze | findstr /i "google-adk google-genai python-dotenv aiosqlite pydantic sqlalchemy greenlet pypdf google-api-python-client google-auth-oauthlib google-auth-httplib2 streamlit tzdata" | findstr /v /i "spanner" > requirements.txt
  ```
- **Silence Streamlit `use_container_width` deprecation warnings (optional):** Open `app.py`, press `Ctrl + H`, and replace `use_container_width=True` with `width="stretch"`.

---

## 7. Git Security Checklist (Verify Before Every `git push`)

Always run `git status` before `git add .` and ensure **NONE** of the following appear:

| Must NEVER Appear in `git status` | Security / Privacy Reason |
| :--- | :--- |
| `.env` | Contains your private `GOOGLE_API_KEY` |
| `data/secrets/`, `credentials.json`, `token.json` | Contains Google Calendar OAuth2 credentials & tokens |
| `data/db/*.db` (`workbench.db`, `adk_sessions.db`) | Contains personal tasks, schedules, and chat history |
| `.venv/` | Large local Python virtual environment |
| `workspaces/*/sources/*.pdf`, `data/handoff/inbox/*.json` | Private study materials and project progress reports |

### Emergency Unstage (If Accidentally Added Before `git commit`)
```bat
git reset HEAD .env
git reset HEAD data/secrets/
```
*(If `.env` or `credentials.json` is ever pushed to a public repository, **immediately revoke/delete the API Key** in Google AI Studio and regenerate your OAuth Client in Google Cloud Console.)*