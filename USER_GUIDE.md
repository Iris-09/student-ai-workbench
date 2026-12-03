# 📘 User Guide — Personal Student AI Workbench (v0.10.0)

## 1. Starting, Stopping & Updating
- **Launch the app:** Double-click **`launch_workbench.vbs`** to start the local server silently and open the UI in your browser.
- **Stop the app cleanly:** Open **⚙️ Settings & System** in the bottom-left sidebar and click **🛑 Stop**.
- **Update to the latest version:** Double-click **`update.bat`** to pull new code, install updated dependencies, and run database migrations while preserving all personal data.

---

## 2. Sidebar Controls
- **🔍 Global Search:** Type a keyword and press `Enter` to search across Tasks, Confirmed Notes, Quick Notes, and Handoff reports simultaneously.
- **☀️ / 🌙 Theme Toggle:** Switch instantly between Dark Mode and Light Mode.
- **📝 Quick Capture:** Jot down quick ideas or assignments, then click **✨ Triage with Agent** to let the AI turn them into proposed tasks under the right workspaces.
- **⚙️ Settings & System:**
  - Switch UI language (**Tiếng Việt / English**) and typography (**Mono / Sans**).
  - Toggle **⚡ Focus Mode (Concise)**: enforces action-first responses, max 5 bullets per list, concrete minute estimates, and zero filler.
  - Connect or disconnect **Google Calendar** and multiple **Gmail** accounts (e.g., personal + university).

---

## 3. Main Pages

### 🏠 Overview
- **✨ Daily Briefing:** Generates a concise summary of today's schedule, overdue/upcoming deadlines, and important emails from the last 48 hours.
- **📬 Gmail Triage:** Scans your Primary inbox (ignoring promotions/noise), categorizes important emails, and queues any newly detected deadlines or events as 1-click proposal cards.
- **⚡ Pending Proposals:** Mirrors all unapproved task/calendar proposals so you can click **✅ Approve** or **✕** right from the home screen.
- **Workspaces:** Track progress across Subjects and Projects. Click **Open Detail** to edit workspace metadata or read/edit `PROJECT_CONTEXT.md` (for Projects).

### 💬 AI Agents Chat
- Choose between **Student Agent** (coordination, scheduling, Gmail triage, proposals, memory) and **Subject Agent** (course materials Q&A, summaries, practice questions).
- Chat history persists in SQLite per session (**➕ New Session**, **🗑️ Delete**).
- **1-Click Approval Workflow (Human-in-the-Loop):** Student Agent never writes new tasks or calendar events directly into the database. Every suggestion appears as an interactive card beneath the active chat session:
  - Click **✅ Approve** to save it to SQLite (and sync to Google Calendar if connected).
  - Click **✕** to dismiss.
  - Deleting a chat session automatically removes any pending proposals created in that session.

### ✅ Tasks & Handoff
- **Kanban View:** Displays 3 active columns (`To Do`, `In Progress`, `Blocked`) to keep the board clean and focused.
- **✅ Completed Archive:** Finished tasks automatically collapse into a bottom expander where you can **↩️ Reopen**, **🗑️ Delete** individual items, or **🧹 Clear all completed**.
- **Table View:** Edit multiple tasks inline (includes a **Hide completed tasks** filter enabled by default).
- **📥 Handoff Inbox:** Import `.json` progress reports placed in `data/handoff/inbox/`.

### 📅 Schedule & Calendar
- Drag and drop events to reschedule, or drag the bottom edge to adjust duration (syncs 2-way with Google Calendar when connected).
- Highlight any empty time slot on the grid to quick-add a schedule block.
- Click any event to assign a **Custom Color Category** (create/edit categories via **🎨 Color Categories**).

### 📚 Subjects & Notes
- Upload lecture slides and notes (`PDF`, `MD`, `TXT`). The system automatically builds a local **L0 / L1 Context Index**:
  - **L0:** 1–2 line abstract per document.
  - **L1:** Page-by-page PDF outline or Markdown heading index.
  - When you ask **Subject Agent** a question, it inspects L0/L1 first and reads only the exact L2 pages needed, citing file names and page numbers.
- Track chapter mastery progress and read Confirmed Notes.

### 🧠 Profile & Memory
- **📄 Personal Profile (`profile.md`):** Define your major/role, peak focus hours, scheduling rules, and preferred response style.
- **🧠 Long-Term Memories:** Manually add/delete durable habits, or tell Student Agent *"Remember that..."* in chat to save them automatically.