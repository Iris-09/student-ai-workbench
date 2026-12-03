# 🎓 Personal Student AI Workbench

A local-first, Notion-inspired AI Workbench for university students and technical workflows — built with **Python**, **Streamlit**, **SQLite**, and **Google ADK (Gemini)**.

## ✨ Key Features (v0.10.0 — Milestone M10)

- **Notion-Style Workspace UI:** Dark/Light mode, Mono/Sans typography, Bilingual interface (**Vietnamese / English**), Global Search, and Sidebar Quick Capture.
- **Workspaces & Project Wiki:** Manage dynamic `Subject` and `Project` workspaces, track progress, import JSON Handoff reports, and read/edit `PROJECT_CONTEXT.md`.
- **Focused Task Management:** 3-column active Kanban board (`To Do`, `In Progress`, `Blocked`), collapsible **Completed** archive with 1-click reopen/clear, and inline Table editor.
- **2-Way Notion Calendar:** Interactive weekly/daily/monthly grid with drag-and-drop rescheduling, click-to-assign custom color categories, and optional 2-way Google Calendar sync.
- **Multi-Account Gmail Triage & Daily Briefing:** Connect multiple read-only Gmail accounts (personal + school) to filter noise and generate concise morning briefings.
- **Profile, Editable Memory & Focus Mode (M10.1):**
  - Store durable preferences and study/scheduling rules in `data/memory/profile.md` and `memories.json`.
  - Both `Student Agent` and `Subject Agent` automatically load your context in every session.
  - Toggle **⚡ Focus Mode** for concise, action-first responses (max 5 bullets, concrete time estimates, no filler).
- **Tiered L0 / L1 / L2 Subject Context Index (M10.2):**
  - Automatically builds local **L0 abstracts** and **L1 page/heading outlines** for uploaded PDF/MD/TXT slides (`pypdf`, zero external servers).
  - `Subject Agent` scans L0/L1 first and opens only the exact L2 page slices needed with file + page citations.
- **1-Click Approval Proposals — Human-in-the-Loop (M10.3):**
  - `Student Agent` never writes new tasks or calendar blocks behind your back.
  - All suggested tasks/events appear as clean approval cards (`✅ Approve` / `✕`) scoped to the active chat session (and mirrored on Overview). Deleting a chat session automatically cleans up its pending proposals.

## 🗂️ Project Structure

```text
student-ai-workbench/
├── app.py                              # Main Streamlit Notion-style UI (6 pages)
├── setup.bat / update.bat              # 1-click Windows setup & Git updater
├── launch_workbench.vbs                # Silent desktop launcher
├── src/
│   ├── config.py                       # App config, timezone, Gemini models
│   ├── db/                             # SQLite schema & migrations
│   ├── handoff/                        # JSON progress handoff importer
│   ├── services/
│   │   ├── workspace_service.py        # Workspace CRUD & overview
│   │   ├── task_service.py             # Tasks, upcoming & overdue queries
│   │   ├── calendar_service.py         # Local SQLite + Google Calendar sync
│   │   ├── calendar_category_service.py# Custom color categories
│   │   ├── gmail_service.py            # Multi-account read-only Gmail OAuth
│   │   ├── chat_service.py             # Persistent SQLite chat sessions
│   │   ├── subject_service.py          # Subject sources, notes & mastery
│   │   ├── memory_service.py           # M10.1: profile.md, memories & Focus Mode
│   │   ├── subject_index_service.py    # M10.2: Local L0/L1/L2 document index
│   │   └── proposal_service.py         # M10.3: Session-scoped 1-click proposals
│   ├── agents/
│   │   ├── student_agent/              # Coordinator, scheduling, Gmail, memory, proposals
│   │   └── subject_agent/              # Study tutor with L0/L1/L2 retrieval tools
│   └── ui/                             # Theme CSS, i18n (VI/EN), agent runner
└── tests/                              # Unit tests
```

## 🚀 Quick Start (Windows)

**Prerequisites:** Python 3.11+ and Git.

```bat
git clone [https://github.com/Iris-09/student-ai-workbench.git](https://github.com/Iris-09/student-ai-workbench.git)
cd student-ai-workbench
setup.bat
```

1. Open `.env` and set your `GOOGLE_API_KEY` (from Google AI Studio).
2. Double-click **`launch_workbench.vbs`** to start the app.
3. To pull future updates without touching your personal data, double-click **`update.bat`**.

## 🔐 Optional: Google Calendar & Gmail API Setup

1. Create a project in Google Cloud Console and enable **Google Calendar API** and **Gmail API**.
2. Create an OAuth 2.0 Client ID (**Desktop app**), download the JSON file, and save it as `data/secrets/credentials.json`.
3. Open **Settings & System** in the sidebar to connect Google Calendar and one or more Gmail accounts in 1 click.

> **Privacy:** `.env`, `data/db/`, `data/secrets/`, `data/memory/`, `data/subject_index/`, and `data/proposals/` are strictly git-ignored and stay 100% local on your machine.