@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher (py) was not found. Install Python 3.11 or newer.
  pause
  exit /b 1
)
start "NEX DIVE Agent" cmd /k py agent.py
timeout /t 2 /nobreak >nul
py desktop.py
