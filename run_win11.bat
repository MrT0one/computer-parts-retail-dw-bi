@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File "%~dp0scripts\setup_postgres_win11.ps1"
if errorlevel 1 (pause & exit /b 1)
call "%~dp0scripts\run_webapp.bat"
