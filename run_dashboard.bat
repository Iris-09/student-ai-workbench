@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
echo Dang khoi dong Personal Student AI Workbench Dashboard tai http://localhost:8501 ...
streamlit run app.py --server.port 8501
pause