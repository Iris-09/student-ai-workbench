# 🛠️ Maintenance & Troubleshooting Guide

## 1. Local Data & Backups
All personal data is stored locally under `data/` and `.env` (strictly excluded from Git):
- `.env` — API keys and local environment settings.
- `data/db/` — SQLite database (workspaces, tasks, schedule blocks, chat history, calendar categories).
- `data/memory/` — Personal profile (`profile.md`), long-term memories (`memories.json`), and Focus Mode preference (`prefs.json`).
- `data/workspaces/` (or `data/subjects/`) — Uploaded PDF/MD study sources and Confirmed Notes.
- `data/secrets/` — Google OAuth `credentials.json` and authorized Calendar/Gmail tokens.

> **Recommendation:** Periodically back up `.env` and `data/` to external or cloud storage. `data/subject_index/` and `data/proposals/` are regenerated automatically and do not require manual backups.

---

## 2. Verification After Code Changes
Open Command Prompt in the project root with `.venv` activated and run:

```bat
python -m py_compile app.py src\services\memory_service.py src\services\subject_index_service.py src\services\proposal_service.py src\agents\student_agent\agent.py src\agents\subject_agent\agent.py src\ui\i18n.py
python -c "from src.ui.agent_runner import AGENT_REGISTRY; print('AGENTS OK:', list(AGENT_REGISTRY.keys()))"
for %f in (tests\test_*.py) do (echo === Running %~nf === & python -m tests.%~nf)
```

---

## 3. Common Troubleshooting

### Code changes do not appear after relaunching the app
**Cause:** An older `python.exe` / `streamlit` background process is still holding port `8501` in memory.  
**Fix:** Terminate leftover Python processes, then relaunch **`launch_workbench.vbs`**:

```bat
taskkill /F /IM python.exe /IM pythonw.exe 2>nul
```

### L0 / L1 subject index is out of sync after manual file edits
Go to **📚 Subjects & Notes**, select the subject, and click **🔄 Rebuild L0/L1 Index**.

### Google Calendar or Gmail OAuth error (`invalid_grant` / expired token)
Open **⚙️ Settings & System** in the sidebar, click **✕** next to the affected account to disconnect it, then click **Connect** to re-authorize a fresh token.

### Clearing stuck pending proposals
To reset the pending proposal queue completely:

```bat
del /Q data\proposals\proposals.json 2>nul
```