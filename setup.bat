@echo off
chcp 65001 >nul
echo ==================================================
echo   Personal Student AI Workbench - 1-Click Setup
echo ==================================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.11 or 3.12 from https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist .venv (
    echo [1/3] Creating virtual environment...
    python -m venv .venv
)

echo [2/3] Installing dependencies...
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt

echo [3/3] Checking .env configuration...
if not exist .env (
    copy .env.example .env >nul
    echo Created .env from .env.example.
)

echo.
echo ==================================================
echo   Setup complete!
echo   Next: Open .env, paste your GOOGLE_API_KEY,
echo   set USER_NAME / APP_LANGUAGE / APP_TIMEZONE,
echo   then double-click launch_workbench.vbs to start.
echo ==================================================
pause