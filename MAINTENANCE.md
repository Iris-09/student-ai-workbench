# Maintenance & Release Guide

## 1. Repository Structure

* `api/`: FastAPI application entry points (`main.py`, `server_entry.py`) and REST endpoints.
* `src/`: Core AI agent orchestration, SQLite database layer (`src/db/migrations/`), Google Calendar/Gmail integrations, and L0/L1 document indexing.
* `templates/`: Default markdown templates (such as `profile.md`).
* `frontend/`: React + TypeScript + Vite + Tailwind CSS client application.
* `frontend/src-tauri/`: Tauri v2 desktop configuration (`tauri.conf.json`, `src/lib.rs`, `capabilities/default.json`).
* `.github/workflows/release.yml`: Automated CI/CD pipeline that builds the PyInstaller sidecar, compiles the Tauri installer, signs updater artifacts, and publishes GitHub Releases.

## 2. Daily Development Workflow

* **Frontend-only changes (`frontend/src/`):** Run `npx tauri dev` inside `frontend/`. Vite hot-reloads UI edits immediately without rebuilding the executable.
* **Backend changes (`api/`, `src/`, `templates/`):**
  1. Update `requirements.txt` if new Python packages were added:
```powershell
pip freeze > requirements.txt
```
  2. Rebuild the PyInstaller sidecar and copy it into `frontend/src-tauri/binaries/`:
```powershell
pyinstaller --noconfirm --onefile --clean --name workbench-backend-x86_64-pc-windows-msvc --add-data "templates;templates" --add-data "src\db\migrations;src\db\migrations" --collect-data src --collect-submodules uvicorn --collect-submodules api --collect-submodules src api\server_entry.py
copy dist\workbench-backend-x86_64-pc-windows-msvc.exe frontend\src-tauri\binaries\
```
  3. Restart `npx tauri dev` to verify the updated sidecar.

## 3. Publishing a New Release (Auto-Update Pipeline)

Releases are built and signed automatically by GitHub Actions whenever a version tag (`v*`) is pushed.

1. Bump the version number consistently (for example, `0.1.0` to `0.1.1`) in all three files:
   * `frontend/src-tauri/tauri.conf.json` (`"version"`)
   * `frontend/package.json` (`"version"`)
   * `frontend/src-tauri/Cargo.toml` (`version`)
2. Commit and push changes to `main`:
   ```powershell
   git add .
   git commit -m "release: v0.1.1"
   git push origin main
   ```
3. Create and push the matching release tag:
   ```powershell
   git tag v0.1.1
   git push origin v0.1.1
   ```
4. Monitor the **Release AI Workbench** workflow in the GitHub **Actions** tab. Once finished, the signed installer and `latest.json` manifest are published automatically under **Releases**.

## 4. Data Storage & Backup Locations

* **Development mode (`npx tauri dev`):** Uses the local `data/` directory and `.env` file at the repository root.
* **Installed release builds:** Stores SQLite databases, `.env`, and uploaded materials inside `%LOCALAPPDATA%\com.hoang.aiworkbench`. Back up this folder before migrating to a new machine.

## 5. Security & Key Management

* **Never commit secrets:** Keep `.env`, `data/`, `credentials.json`, `token*.json`, and `*.key` excluded via `.gitignore`.
* **Updater signing key:** Store a secure offline backup of `%USERPROFILE%\.tauri\ai-workbench.key` and its password. Losing the private signing key prevents existing installations from verifying future automatic updates.
* **GitHub Repository Secrets:** Ensure `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` remain configured under **Settings → Secrets and variables → Actions**.