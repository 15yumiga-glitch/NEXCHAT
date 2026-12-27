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
if errorlevel 1 (
  echo.
  echo Optional live Korean voice recognition is not installed.
  choice /c YN /n /m "Install it now? [Y/N] "
  if errorlevel 2 goto voice_skipped
  py -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] <= (3,12) else 1)"
  if errorlevel 1 (
    echo Live voice requires Python 3.11 or 3.12. Install a supported Python version first.
    goto voice_skipped
  )
  echo Installing local streaming voice dependencies. This may take several minutes...
  py -m pip install --user -r requirements-voice.txt
  if errorlevel 1 (
    echo Voice installation failed. You can retry with install_voice.bat.
    goto voice_skipped
  )
  py -c "from RealtimeSTT import AudioToTextRecorder"
  if errorlevel 1 (
    echo Voice engine verification failed. Retry with install_voice.bat.
    goto voice_skipped
  )
  echo Local live voice recognition is ready.
)
:voice_skipped

powershell -NoProfile -Command "try { $health=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 1; if ($health.ok) { exit 0 } } catch {}; exit 1"
if errorlevel 1 start "NEX DIVE Agent" cmd /k py agent.py
powershell -NoProfile -Command "$deadline=(Get-Date).AddSeconds(15); do { try { $health=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 1; if ($health.ok) { exit 0 } } catch {}; Start-Sleep -Milliseconds 300 } while ((Get-Date) -lt $deadline); exit 1"
if errorlevel 1 (
  echo NEX DIVE agent did not become ready within 15 seconds.
  pause
  exit /b 1
)
py desktop.py
