# 🎓 Personal Student AI Workbench

A local-first, Notion-style AI workspace for students built with **Google ADK Multi-Agent**, **SQLite**, **Google Calendar OAuth2**, and **Streamlit**. Supports **Dark/Light Mode**, **Mono/Sans Fonts**, **English/Vietnamese UI**, and **International Timezones**.

## Key Features
- **Student Agent:** Manage workspaces (courses & projects), Kanban/inline task tables, free-time slot detection, and 2-way Google Calendar scheduling (with Human-in-the-loop confirmation).
- **Subject Agent:** Organize local PDF/Markdown study sources, save confirmed study notes (`confirmed_notes/`), and track chapter-by-chapter mastery.
- **Notion-Style Power Tools:** Global Search, Quick Capture with AI triage, Project Wiki (`PROJECT_CONTEXT.md` editor), and persistent SQLite chat history.
- **Resilient LLM Pipeline:** Automatic retry on transient `503` server overload errors before gracefully falling back down the configured model chain.
- **Desktop App Experience:** 1-click setup (`setup.bat`) and silent standalone launcher (`launch_workbench.vbs`) with no visible terminal window.

## What's New (M9)

- **1-Click Updater (`update.bat`)**: Pulls the latest code, installs new dependencies, and runs SQLite migrations automatically without touching your `.env`, database, or OAuth tokens.
- **Notion-Style Weekly Calendar & Custom Color Categories**: Drag-and-drop to reschedule events, drag across empty slots to quick-add blocks, click any event to assign custom color categories, and connect/disconnect Google Calendar in 1 click directly from the UI.
- **Multi-Account Gmail Triage (Read-Only) & Daily Briefing**: Connect one or more Gmail accounts (e.g., School + Personal) in **Settings & System**. Use **✨ Daily Briefing** or **📬 Triage Gmail** on the Overview page to scan your Primary inboxes, filter noise, and receive proposed tasks/events for confirmation.

## Optional: Google Calendar & Gmail API Setup

1. Create a Google Cloud project and enable **Google Calendar API** and **Gmail API** under **APIs & Services → Library**.
2. Create an **OAuth Client ID** (Application type: **Desktop app**) and save the downloaded file as `data/secrets/credentials.json`.
3. *(Recommended — Avoid 7-day token expiration)* Under **Google Auth Platform → Branding**, fill in your App name, support email, and Homepage/Privacy Policy URLs (your GitHub repo URL works for free). Then go to **Audience** and click **Publish App** to switch from *Testing* to **In production** (no Google verification submission is required for personal local use; click *Advanced → Continue* on the first login).
4. Open the app → **Settings & System** to connect Google Calendar and one or more Gmail accounts (read-only `gmail.readonly` scope).

> **Note for institutional (`.edu` / Workspace) accounts:** If your organization blocks third-party OAuth apps, enable Gmail auto-forwarding to your personal Gmail account instead.

---

## Quick Setup in 5 Minutes (Windows — No Git Required)

### Prerequisites
- **Python 3.11 or 3.12** ([Download here](https://www.python.org/downloads/) — make sure to check **"Add Python to PATH"** during installation).
- A free **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey).

### Option A: Download ZIP (Recommended for non-Git users)
1. Click the green **`<> Code`** button on this repository → **`Download ZIP`**.
2. Extract the ZIP folder anywhere on your PC (e.g., `D:\student-ai-workbench`).
3. Double-click **`setup.bat`** and wait for it to create `.venv` and install all dependencies automatically.
4. Open the newly created **`.env`** file with Notepad and update your settings:
   ```env
   GOOGLE_API_KEY=paste_your_api_key_here
   USER_NAME=YourName
   APP_LANGUAGE=en
   APP_TIMEZONE=Asia/Qatar
   ```
   *(Replace `Asia/Qatar` with your IANA timezone, e.g., `Asia/Ho_Chi_Minh`, `America/New_York`, `Europe/London`.)*
5. Double-click **`launch_workbench.vbs`** to open the app in a clean standalone window.
   - *Desktop Shortcut:* Right-click `launch_workbench.vbs` → **Send to → Desktop (create shortcut)**.
   - *Clean Shutdown:* Click **⚙️ Settings & System → 🛑 Stop Server** in the sidebar when finished.

### Option B: Clone with Git
```bat
git clone <YOUR_REPO_URL>
cd student-ai-workbench
setup.bat
```

---

## Optional: Connect Google Calendar
1. Create an OAuth 2.0 Client ID (**Desktop app**) in Google Cloud Console and enable the **Google Calendar API**.
2. Download the JSON file, rename it to `credentials.json`, and place it at `data\secrets\credentials.json`.
3. Run once in Command Prompt (with `.venv` activated) to authorize:
   ```bat
   python -c "from src.services.calendar_service import _get_google_calendar_service; _get_google_calendar_service(); print('OK')"
   ```

---

## Documentation
- 📖 **`USER_GUIDE.md`** — Daily workflows, Notion tools, Google Calendar token setup, and ecosystem integration (Gemini Pro / NotebookLM / Antigravity).
- 🛠️ **`MAINTENANCE.md`** — Backup/restore commands, `.env` tuning, port conflict fixes, database cleanup, and Git security checklist.