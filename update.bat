@echo off
chcp 65001 >nul
echo ==================================================
echo   Personal Student AI Workbench - 1-Click Update
echo ==================================================
echo.

if exist .git (
    echo [1/3] Pulling latest updates from GitHub...
    git pull --ff-only
    if errorlevel 1 (
        echo [WARN] Git pull failed. Check if you have uncommitted local changes.
        pause
        exit /b 1
    )
) else (
    echo [1/3] ZIP installation detected ^(no .git folder^).
    echo       Make sure you extracted the latest ZIP files into this folder first.
)

if not exist .venv (
    echo [INFO] Virtual environment not found. Running setup.bat instead...
    call setup.bat
    exit /b 0
)

echo [2/3] Updating Python dependencies...
call .venv\Scripts\activate
pip install -r requirements.txt

echo [3/3] Running database migrations ^(safe, preserves your data^)...
python -c "from src.db.migrate import run_migrations; run_migrations(); print('Migrations OK!')"

echo.
echo ==================================================
echo   Update complete! Launch launch_workbench.vbs
echo ==================================================
pause