# User Guide — Personal Student AI Workbench (M8)

Complete operational handbook for daily usage of **Personal Student AI Workbench**, covering the **Notion-style Streamlit Dashboard**, **Student Agent**, **Subject Agent**, **Google Calendar Sync**, and **Ecosystem Integration** (Google AI Pro, NotebookLM, and Google Antigravity).

---

## 1. Daily Startup & Customization

From your project root directory (`<project-root>`):
- **Standalone App Mode (Recommended):** Double-click **`launch_workbench.vbs`** (or its Desktop shortcut). It starts the server silently in the background and opens a clean app window without browser tabs.
- **Terminal Mode:** Double-click **`run_dashboard.bat`** (or run `streamlit run app.py --server.port 8501` inside `.venv`) and open `http://localhost:8501`.
- **Google ADK Debug UI (Optional):** Double-click **`run_adk.bat`** → open `http://127.0.0.1:8000` to inspect raw agent tool calls and events.
- **Clean Shutdown:** Open **⚙️ Settings & System** at the bottom of the sidebar and click **🛑 Stop Server**.

### Interface Controls
- **Dark / Light Mode:** Click the **☀️ / 🌙** button at the top-right of the sidebar.
- **Language & Font:** Open **⚙️ Settings & System** to switch between **🇻🇳 Tiếng Việt / 🇬🇧 English** and **Notion Mono / Notion Sans**.
- **Personalization (`.env`):** Set `USER_NAME`, `APP_LANGUAGE` (`en` or `vi`), and `APP_TIMEZONE` (any standard IANA timezone such as `Asia/Qatar`, `Asia/Ho_Chi_Minh`, `Europe/London`). All displayed timestamps automatically convert to your configured timezone.

### Default Model Allocation (`.env`)
- **Student Agent:** `gemini-3.5-flash-lite` (fast and quota-efficient for workspace management, tasks, and calendar scheduling).
- **Subject Agent:** Auto-retry + Auto-fallback chain (`gemini-4-hydrogen → gemini-3.8-flash → gemini-3.5-flash-lite`). Automatically retries transient `503` overload errors up to 2 times before stepping down to the next model.

---

## 2. Workspaces & Tasks (2-Way Sync: UI ↔ AI Chat)

All UI actions and AI Agent tool calls write to the same local database (`data/db/workbench.db`).

### `🏠 Overview`
- **Add Workspace:** Click **`➕ New Workspace`** (or ask Student Agent: *"Create a subject workspace 'Digital Logic' code CS201"*). Creating a **Subject** automatically provisions `sources/` and `confirmed_notes/` folders.
- **Browse & Edit:** Use **`◀ ▶`** to paginate when you have more than 3 workspaces. Click **`Open details →`** on any card to rename, update progress, edit course info, or delete the workspace.
- **1-Click Complete:** Click **`✔️`** on any task under *Due in Next 7 Days* or *Overdue Tasks* to mark it done immediately.

### `✅ Tasks & Handoff`
- **Dual Views:** Switch freely between **🗂️ Kanban** (4 status columns) and **📋 Table** (double-click any cell to edit title, priority, status, or deadline, then click **💾 Save Table**).
- **Handoff Inbox:** When JSON progress reports arrive in `data/handoff/inbox/`, click **`Import`** to automatically update project progress, log blockers/decisions, and generate next tasks.

---

## 3. Working with AI Agents (`💬 AI Agents Chat`)

Chat sessions are stored persistently in SQLite. Use the top bar to switch between past sessions, click **`➕ New Chat`**, **`🗑️ Delete`**, or click any **Quick Prompt** button. Both agents automatically reply in the same language you type (English or Vietnamese).

- **Student Agent (Planner & Scheduler):**
  - *Workspaces:* *"Create a project workspace 'IoT Weather Station'"*, *"List all my active workspaces."*
  - *Free-Time Detection:* *"Show my free time slots tomorrow"* (cross-checks SQLite and Google Calendar).
  - *Scheduling (Human-in-the-loop):* *"Schedule 'Review midterm slides' for 19:00–21:00 tomorrow and sync to Google Calendar."* The agent always asks for confirmation before creating or canceling calendar events.
- **Subject Agent (Study & Notes):**
  1. Open **`📚 Subjects & Notes`**, pick a subject, and drag-and-drop `.pdf`, `.md`, or `.txt` files into the uploader.
  2. Ask **Subject Agent** to list documents, summarize key points, save finalized summaries into `confirmed_notes/`, and update chapter mastery progress.
  3. Revisit **`📚 Subjects & Notes`** before exams to read your clean Markdown notes and review weak points.

---

## 4. Notion-Style Power Tools

- **🔍 Global Search:** Type any keyword into the sidebar search box and press **`Enter`** to search across *Tasks*, *Quick Notes*, *Confirmed Notes*, and *Handoff History*.
- **📝 Quick Capture:** Jot down fleeting tasks or ideas in the sidebar's **Quick Capture** box and press **`Enter`**. Later, click **`🤖 Triage with Agent`** — Student Agent will automatically sort them into the right workspaces as tasks and mark the notes processed.
- **📖 Project Wiki:** On **`🏠 Overview`**, click **`Open details →`** on any **Project** workspace → open the **`📖 Project Wiki & Handoff`** tab to inspect the latest *Blockers* and *Technical Decisions*, and read or edit `PROJECT_CONTEXT.md` directly.

---

## 5. Google Calendar & Fixing 7-Day OAuth Token Expiration

On **`📅 Schedule & Calendar`**, view upcoming schedules for **7 / 14 / 30 days** and toggle **Include Google Calendar events**. External events appear as *School / Personal* and are automatically avoided when Student Agent searches for free slots.

### Publish Your OAuth App to Prevent 7-Day Token Expiry
Google Cloud apps in **Testing** mode expire `token.json` every 7 days. To make your token refresh automatically (still **100% free**, no Google verification required for personal use):

1. Open **Google Cloud Console** and select your project.
2. Go to **Google Auth Platform → Audience** *(or **APIs & Services → OAuth consent screen**)*.
3. Under **Publishing status**, click **`PUBLISH APP`** and confirm switching to **`In production`**.
4. Delete your old local token and re-authorize once:
   ```bat
   del data\secrets\token.json
   python -c "from src.services.calendar_service import _get_google_calendar_service; _get_google_calendar_service(); print('OK')"
   ```

---

## 6. Ecosystem Role Division (Maximizing Workbench + Paid AI Tools)

Because the Workbench runs on the **Free Tier Gemini API** (which prioritizes speed and often falls back to `3.5-flash-lite`), do **not** force it to handle heavy textbook reasoning or large multi-file coding. Instead, pair it with your broader AI ecosystem:

| Tool | Best Used For | Avoid Using For |
| :--- | :--- | :--- |
| **Personal AI Workbench** *(Local)* | **Command center & long-term memory:** Workspaces, Kanban, Quick Capture, Google Calendar scheduling, `confirmed_notes/`, and Project Wiki. | Deep theoretical tutoring, hard problem solving, or large-scale code refactoring. |
| **Gemini App (AI Pro / Chat & Task Mode)** | **Deep reasoning & drafting:** Complex engineering exercises, system architecture design, and Task Mode workflows connected to Google Docs/Drive/Slides. | Tracking scattered daily tasks across multiple courses. |
| **Gemini Notebook (NotebookLM Pro)** | **Heavy textbooks & exam prep:** Uploading large PDF textbooks, listening to interactive Audio Overviews, generating flashcards and quizzes. | Calendar scheduling or local project file management. |
| **Google Antigravity** *(Coding Agent)* | **Hands-on project coding:** Multi-file editing, running terminal tests, browser testing, and maintaining `PROJECT_CONTEXT.md`. | Non-coding theory subjects or personal calendar management. |

> **Tip for `Subject Agent`:** Treat it as your **local librarian**. Learn complex topics deeply using high-tier models or NotebookLM, then ask Subject Agent to archive your finalized summary into `confirmed_notes/` and update your chapter mastery table so everything stays searchable offline.

---

## 7. Bridging Coding Projects (Google Antigravity ↔ Project Wiki)

For any coding project stored locally on your machine (e.g., `<your-project-dir>`):

1. **Link Project Path:** In Workbench → **`🏠 Overview`** → open your project → **`📖 Project Wiki & Handoff`** → paste `<your-project-dir>` and save.
2. **Start a Coding Session (Antigravity):** Open `<your-project-dir>` in Antigravity. Use `/plan` and reference `PROJECT_CONTEXT.md` so the coding agent reads your architecture and rules before editing files.
3. **End a Coding Session (Handoff to Workbench):**
   - Ask the coding agent to update `PROJECT_CONTEXT.md` with new technical decisions and export a handoff JSON report to `handoff/latest_update.json`.
   - Copy or export the JSON file into `<project-root>\data\handoff\inbox\` (e.g., via `python handoff\export_handoff.py`).
   - Open Workbench → **`✅ Tasks & Handoff`** → click **`Import`** to sync progress, blockers, decisions, and follow-up tasks in one click.

## 8. Weekly Calendar & Color Categories

- **Reschedule**: Drag any Workbench or Google Calendar event to a new time slot (or drag its bottom edge to resize).
- **Quick-Add**: Click and drag across any empty time range on the calendar grid to open the quick-add form.
- **Custom Color Categories**: Click **🎨 Color Categories** to create, rename, recolor, or delete categories. Click any event on the grid to apply a category color (synced with Google Calendar `colorId` where applicable).
- **1-Click Connection**: Connect or disconnect Google Calendar anytime from the **Schedule** toolbar or **Settings & System** in the sidebar.

## 9. Multi-Account Gmail & Daily Briefing

- **Add Accounts**: Open **Settings & System → Gmail Accounts (Read-only)**, enter a short label (e.g., `School`, `Personal`), and click **➕ Connect Gmail**. Repeat to link multiple inboxes.
- **Daily Briefing**: Click **✨ Daily Briefing** on the Overview page to generate a concise summary combining today's schedule, overdue/upcoming tasks, and important Primary inbox emails across all connected accounts.
- **Triage Gmail**: Click **📬 Triage Gmail** to scan the last 48 hours of Primary emails, skip promotional/automated noise, and review proposed tasks or calendar blocks before anything is created.

## 10. Updating the App

Run `update.bat` from the project root whenever you pull a new version. Your `.env`, SQLite database (`data/db/`), and Google OAuth tokens (`data/secrets/`) are never overwritten.