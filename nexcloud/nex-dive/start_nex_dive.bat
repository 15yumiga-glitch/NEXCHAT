@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher (py) was not found. Install Python 3.11 or newer.
  pause
  exit /b 1
)
py -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (
  echo NEX DIVE requires Python 3.11 or newer.
  pause
  exit /b 1
)
py -c "import PIL" >nul 2>nul
if errorlevel 1 (
  echo Installing NEX DIVE screen preview dependency...
  py -m pip install --user -r requirements.txt
  if errorlevel 1 (
    echo Dependency installation failed. Check your internet connection and try again.
    pause
    exit /b 1
  )
)
py -c "import RealtimeSTT" >nul 2>nul
if errorlevel 1 echo Optional live voice is not installed. Run: py -m pip install -r requirements-voice.txt
powershell -NoProfile -Command "try { $health=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 1; if ($health.ok) { exit 0 } } catch {}; exit 1"
if errorlevel 1 start "NEX DIVE Agent" cmd /k py agent.py
powershell -NoProfile -Command "$deadline=(Get-Date).AddSeconds(15); do { try { $health=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 1; if ($health.ok) { exit 0 } } catch {}; Start-Sleep -Milliseconds 300 } while ((Get-Date) -lt $deadline); exit 1"
if errorlevel 1 (
  echo NEX DIVE agent did not become ready within 15 seconds.
  pause
  exit /b 1
)
py desktop.py
