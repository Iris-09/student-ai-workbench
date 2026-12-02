# 🎓 Personal Student AI Workbench

A local-first, Notion-style AI workspace for students built with **Google ADK Multi-Agent**, **SQLite**, **Google Calendar OAuth2**, and **Streamlit** (supports Dark/Light mode, Mono/Sans fonts, and English/Vietnamese UI).

## Key Features
- **Student Agent:** Manage workspaces (courses & projects), Kanban/inline task tables, free-time slot detection, and 2-way Google Calendar scheduling (with Human-in-the-loop confirmation).
- **Subject Agent:** Study directly from local PDF/Markdown slides, save confirmed study notes, and track chapter-by-chapter mastery.
- **Notion-Style Power Tools:** Global Search, Quick Capture with AI triage, Project Wiki (`PROJECT_CONTEXT.md` editor), and persistent SQLite chat history.

---

## Quick Setup in 5 Minutes (Windows — No Git Required)

### Prerequisites
- **Python 3.11 or 3.12** ([Download here](https://www.python.org/downloads/) — remember to check **"Add Python to PATH"** during installation).
- A free **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey).

### Option A: Download ZIP (Recommended for non-Git users)
1. On this GitHub page, click the green **`<> Code`** button → **`Download ZIP`**.
2. Extract the ZIP folder anywhere on your PC (e.g. `D:\student-ai-workbench`).
3. Double-click **`setup.bat`** and wait for it to install all dependencies automatically.
4. Open the newly created **`.env`** file with Notepad and update:
   ```env
   GOOGLE_API_KEY=paste_your_api_key_here
   USER_NAME=YourName
   APP_LANGUAGE=en
   APP_TIMEZONE=Asia/Qatar
   ```
   *(Replace `Asia/Qatar` with your IANA timezone, e.g. `Asia/Ho_Chi_Minh`, `America/New_York`, `Europe/London`.)*
5. Double-click **`launch_workbench.vbs`** to open the app in a clean standalone window!
   - *Tip:* Right-click `launch_workbench.vbs` → **Send to → Desktop (create shortcut)** for 1-click access.
   - To stop the background server cleanly, click **⚙️ Settings & System → 🛑 Stop Server** in the sidebar.

### Option B: Clone with Git
```bat
git clone <YOUR_REPO_URL>
cd student-ai-workbench
setup.bat
```

---

## Optional: Connect Google Calendar
1. Create an OAuth 2.0 Client ID (**Desktop app**) in Google Cloud Console and enable **Google Calendar API**.
2. Download the JSON file, rename it to `credentials.json`, and place it in `data\secrets\credentials.json`.
3. Run once in Command Prompt (inside `.venv`):
   ```bat
   python -c "from src.services.calendar_service import _get_google_calendar_service; _get_google_calendar_service(); print('OK')"
   ```

> 📖 Detailed usage guide (Vietnamese): **`USER_GUIDE.md`** | Maintenance & backup commands: **`MAINTENANCE.md`**.