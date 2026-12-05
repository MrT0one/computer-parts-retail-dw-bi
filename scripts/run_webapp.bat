@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" python -m venv .venv
.venv\Scripts\python.exe -c "import flask, psycopg2, werkzeug" >nul 2>&1 || .venv\Scripts\python.exe -m pip install -q -r requirements.txt
start "" http://127.0.0.1:8000
.venv\Scripts\python.exe webapp\app.py
pause
