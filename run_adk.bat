@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
adk web --session_service_uri="sqlite+aiosqlite:///data/db/adk_sessions.db" --port=8000 src\agents