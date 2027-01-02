@echo off
setlocal EnableExtensions
title NEX DIVE Launcher
cd /d "%~dp0"

echo.
echo ========================================
echo             NEX DIVE
echo       Independent local AI edition
echo ========================================
echo.

for %%F in (agent.py desktop.py model_router.py brain.py learning.py practice.py screen_control.py vision.py exploration.py voice.py observation_memory.py speech_output.py chat.py web_search.py security.py planner.py diagnostics.py requirements.txt requirements-voice.txt) do (
  if not exist "%%F" (
    echo [ERROR] Missing required file: %%F
    echo Extract the complete nex-dive folder from the GitHub ZIP.
    goto failed
  )
)

set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
  for %%V in (3.12 3.11) do (
    if not defined PYTHON_CMD (
      py -%%V -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
      if not errorlevel 1 set "PYTHON_CMD=py -%%V"
    )
  )
  if not defined PYTHON_CMD (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3"
  )
)
if not defined PYTHON_CMD (
  where python >nul 2>nul
  if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
  )
)
if not defined PYTHON_CMD (
  echo [ERROR] Python 3.11 or newer was not found.
  goto failed
)

echo [OK] Python:
%PYTHON_CMD% --version
echo.

%PYTHON_CMD% -c "import PIL" >nul 2>nul
if errorlevel 1 (
  echo [INFO] Installing core dependency...
  %PYTHON_CMD% -m pip install --upgrade pip
  if errorlevel 1 goto install_failed
  %PYTHON_CMD% -m pip install -r requirements.txt
  if errorlevel 1 goto install_failed
)
%PYTHON_CMD% -c "import PIL" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Pillow is unavailable after installation.
  goto failed
)

%PYTHON_CMD% -m compileall -q agent.py desktop.py model_router.py brain.py learning.py practice.py screen_control.py vision.py exploration.py voice.py observation_memory.py speech_output.py chat.py web_search.py security.py planner.py diagnostics.py
if errorlevel 1 (
  echo [ERROR] Python syntax check failed.
  goto failed
)
echo [OK] Python source syntax check passed.
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:8080/health' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [WARNING] Local AI model server is not running.
  echo First prepare llama-server.exe and a compatible GGUF model.
  echo Then run start_local_ai_server.ps1 in another PowerShell window.
  echo Setup guide: AI_PROVIDER_SETUP.md
) else (
  echo [OK] Local AI model server is responding.
)
echo.

%PYTHON_CMD% -c "import pyaudio, numpy, scipy, faster_whisper" >nul 2>nul
if errorlevel 1 (
  echo [INFO] Optional direct voice packages are not installed.
  echo Install them later with install_voice.bat.
) else (
  echo [OK] Direct local voice packages are installed.
)
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 2; if ($r.ok -and $r.version -eq '1.6.0') { exit 0 }; if ($r.ok) { exit 2 } } catch {}; exit 1" >nul 2>nul
if errorlevel 2 (
  echo [ERROR] An older NEX DIVE Agent is still running on port 8765.
  echo Close the old NEX DIVE Agent window and retry.
  goto failed
)
if errorlevel 1 (
  echo [INFO] Starting the local NEX DIVE agent...
  start "NEX DIVE Agent" /D "%~dp0" cmd /k %PYTHON_CMD% agent.py
) else (
  echo [OK] Local agent is already responding.
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$deadline=(Get-Date).AddSeconds(20); do { try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 2; if ($r.ok -and $r.version -eq '1.6.0') { exit 0 } } catch {}; Start-Sleep -Milliseconds 400 } while ((Get-Date) -lt $deadline); exit 1" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Local agent did not respond on 127.0.0.1:8765.
  goto failed
)

echo [INFO] Opening NEX DIVE desktop...
%PYTHON_CMD% desktop.py
if errorlevel 1 (
  echo [ERROR] NEX DIVE desktop stopped with an error.
  goto failed
)
goto finish

:install_failed
echo [ERROR] Dependency installation failed.
goto failed

:failed
echo.
echo NEX DIVE could not start. Review the messages above.
:finish
echo.
pause
endlocal
