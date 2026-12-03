# AI Workbench (Desktop v2)

A local-first desktop study and productivity workspace for students, built with a minimalist Notion-inspired interface, bilingual support (**English / Vietnamese**), and native Windows packaging.

## Key Features

* **Overview Dashboard:** Track progress across subjects and personal projects, monitor upcoming 7-day deadlines, review overdue tasks, and approve AI-generated proposals in one click.
* **AI Agents Chat:** Interact with the general **Student Agent** or dedicated **Subject Agents** with session-scoped, 1-click approval cards for creating tasks and schedule blocks.
* **Tasks & Handoff:** Manage workspace tasks, filter by status, and mark items complete.
* **Schedule & Calendar:** Plan weekly/monthly study blocks with Google Calendar synchronization and Gmail awareness.
* **Subjects & Study Notes:** Upload course materials (`.pdf`, `.md`, `.txt`, `.docx`, `.pptx`), sync L0/L1 hierarchical document indexes, track chapter progress, and read confirmed study notes.
* **Profile & Memory:** Manage `profile.md`, persistent AI memory, and **Focus Mode** for concise responses.
* **Global Search (`Ctrl + K`):** Search instantly across tasks, notes, workspaces, and memories.
* **Built-in Auto-Updater:** Automatically checks for and installs signed releases from GitHub Releases via `tauri-plugin-updater`.

## Architecture

* **Frontend:** React, TypeScript, Vite, and Tailwind CSS (`frontend/`)
* **Backend:** Python FastAPI and local SQLite (`api/`, `src/`), bundled as a standalone sidecar executable (`workbench-backend-x86_64-pc-windows-msvc.exe`) using PyInstaller
* **Desktop Wrapper:** Tauri v2 (`frontend/src-tauri/`), managing the local sidecar lifecycle (`taskkill /F /T` on exit) and signed over-the-air updates

## Installation (Windows 10 / 11 64-bit)

1. Download the latest `AI Workbench_x.x.x_x64-setup.exe` installer from the [GitHub Releases](https://github.com/Iris-09/student-ai-workbench/releases) page.
2. Run the installer. If Windows SmartScreen displays a prompt, click **More info** and select **Run anyway**.
3. Launch **AI Workbench** from the Desktop or Start Menu and enter your free **Google Gemini API Key** in the onboarding dialog.

For detailed usage instructions, see [USER_GUIDE.md](USER_GUIDE.md).

## Local Development Setup

### Prerequisites

* Python 3.11 or higher
* Node.js 20 or higher
* Rust toolchain (`rustup`) and Microsoft C++ Build Tools (required for Tauri compilation)

### Running from Source

```powershell
# 1. Set up the Python virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# 2. Bundle the FastAPI backend sidecar (required initially and after backend changes)
pip install pyinstaller
pyinstaller --noconfirm --onefile --clean --name workbench-backend-x86_64-pc-windows-msvc --add-data "templates;templates" --add-data "src\db\migrations;src\db\migrations" --collect-data src --collect-submodules uvicorn --collect-submodules api --collect-submodules src api\server_entry.py
if not exist frontend\src-tauri\binaries mkdir frontend\src-tauri\binaries
copy dist\workbench-backend-x86_64-pc-windows-msvc.exe frontend\src-tauri\binaries\

# 3. Launch the Tauri desktop app in development mode (with frontend hot-reload)
cd frontend
npm install
npx tauri dev
```

For build, release, and maintenance workflows, see [MAINTENANCE.md](MAINTENANCE.md).