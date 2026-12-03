# AI Workbench User Guide

## 1. First-Time Installation & Setup

1. Download and run `AI Workbench_x.x.x_x64-setup.exe`.
2. If Windows displays the *"Windows protected your PC"* SmartScreen warning (standard for open-source applications without a commercial code-signing certificate), click **More info** and then **Run anyway**.
3. On first launch, the **Onboarding Wizard** will prompt you for an API key:
   * Obtain a free **Google Gemini API Key** from Google AI Studio.
   * Paste the key into the input field and click **Save API Key & Continue**.
   * Your API key, SQLite database, and study files are stored strictly locally on your machine at `%LOCALAPPDATA%\com.hoang.aiworkbench`.

## 2. Navigating the Workspace

* **Overview:** View progress bars for every subject and project, check deadlines due within 7 days, review overdue items, and approve pending AI suggestions. Click any subject card to jump directly to its study materials.
* **AI Agents Chat:** Select an agent from the left sidebar (**Student Agent** for general planning or a **Subject Agent** for course-specific Q&A). When an agent proposes a new task or schedule block, a 1-click approval card appears at the bottom of the active session.
* **Tasks & Handoff:** Organize, filter, and complete tasks across all workspaces.
* **Schedule & Calendar:** View weekly or monthly schedules, manage study blocks, and monitor connected Google Calendar and Gmail status indicators in the sidebar footer.
* **Subjects & Notes:**
  * Click **Upload Source** to add `.pdf`, `.md`, `.txt`, `.docx`, or `.pptx` course files.
  * Click **Sync Index** to generate L0/L1 structured summaries so agents can reference your materials accurately.
  * Switch sub-tabs to inspect **Chapter Progress** and **Confirmed Notes**.
* **Profile & Memory:** Edit your personal profile (`profile.md`) and review stored long-term memories used to personalize agent responses.

## 3. Keyboard Shortcuts & Quick Actions

* **`Ctrl + K` (or `Cmd + K`):** Open **Global Search** to search across tasks, notes, workspaces, and memories. Press `Esc` to close.
* **Quick Capture:** Type a short reminder in the sidebar's **Quick Capture** input and press `Enter` to save it immediately.
* **Settings & System:** Click **Settings & System** at the bottom-left corner to switch languages (**English / Tiếng Việt**), toggle typography (**Mono / Sans**), or enable **Focus Mode** for shorter, more direct AI replies.

## 4. Installing App Updates

When a new release is published, a green update banner (**Update vX.X.X**) appears in the sidebar:
1. Click the update banner.
2. The application downloads the signed update package, installs it automatically, and restarts.
3. All existing databases, chat history, uploaded sources, and API keys remain intact.

## 5. Troubleshooting

* **Startup screen cannot connect to port 8000:** Another local service is occupying port `8000`. Close the conflicting program and relaunch AI Workbench.
* **L1 overview is unavailable for an uploaded document:** Click **Sync Index** in the top-right corner of the **Subjects & Notes** page to index newly uploaded files.