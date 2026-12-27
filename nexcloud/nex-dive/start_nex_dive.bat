@echo off
setlocal EnableExtensions
title NEX DIVE Launcher
cd /d "%~dp0"

echo.
echo ========================================
echo             NEX DIVE
echo       Windows startup and diagnostics
echo ========================================
echo.

REM Check that the required project files are present.
for %%F in (agent.py desktop.py brain.py learning.py practice.py screen_control.py vision.py voice.py observation_memory.py speech_output.py chat.py web_search.py security.py planner.py requirements.txt requirements-voice.txt) do (
  if not exist "%%F" (
    echo [ERROR] Missing required file: %%F
    echo Extract the complete nex-dive folder from the GitHub ZIP.
    goto failed
  )
)

REM Prefer Python 3.12/3.11 so the optional local voice engine can be installed.
set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
  for %%V in (3.12 3.11) do (
    if not defined PYTHON_CMD (
      py -%%V -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
      if not errorlevel 1 set "PYTHON_CMD=py -%%V"
    )
  )
  REM Newer Python versions can run the core UI even if live voice is unavailable.
  if not defined PYTHON_CMD (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3"
  )
)

REM Fall back to the python command if the launcher is unavailable.
if not defined PYTHON_CMD (
  where python >nul 2>nul
  if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
  )
)

if not defined PYTHON_CMD (
  echo [ERROR] Python 3.11 or newer was not found.
  echo Install Python 3.11 or 3.12, enable "Add Python to PATH",
  echo then run this file again.
  goto failed
)

echo [OK] Python:
%PYTHON_CMD% --version
echo.

REM Install core dependencies only when they are missing.
%PYTHON_CMD% -c "import PIL" >nul 2>nul
if errorlevel 1 (
  echo [INFO] Installing required screen-preview dependency...
  %PYTHON_CMD% -m pip install --upgrade pip
  if errorlevel 1 goto install_failed
  %PYTHON_CMD% -m pip install -r requirements.txt
  if errorlevel 1 goto install_failed
)

%PYTHON_CMD% -c "import PIL" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Pillow is still unavailable after installation.
  goto failed
)
echo [OK] Core dependencies are ready.
echo.

REM Catch syntax errors in all modules before opening the UI.
%PYTHON_CMD% -m compileall -q agent.py desktop.py brain.py learning.py practice.py screen_control.py vision.py voice.py observation_memory.py speech_output.py chat.py web_search.py security.py planner.py
if errorlevel 1 (
  echo [ERROR] Python syntax check failed. Review the error above.
  goto failed
)
echo [OK] Python source syntax check passed.
echo.

REM Live voice is required for the always-listening overlay, but never block basic desktop startup.
%PYTHON_CMD% -c "from RealtimeSTT import AudioToTextRecorder" >nul 2>nul
if errorlevel 1 (
  echo [INFO] Optional live voice package is not installed.
  echo You can install it later by running install_voice.bat.
  echo NEX DIVE will start without live microphone recognition.
) else (
  echo [OK] Live voice package is installed.
)
echo.

REM Reuse a healthy local agent; otherwise start it in its own visible window.
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 2; if ($r.ok -and $r.version -eq '1.6.0') { exit 0 }; if ($r.ok) { exit 2 } } catch {}; exit 1" >nul 2>nul
if errorlevel 2 (
  echo [ERROR] An older NEX DIVE Agent is still running on port 8765.
  echo Close the old "NEX DIVE Agent" command window completely,
  echo then run this launcher again so the updated agent can start.
  goto failed
)
if errorlevel 1 (
  echo [INFO] Starting the updated local NEX DIVE agent...
  start "NEX DIVE Agent" /D "%~dp0" cmd /k %PYTHON_CMD% agent.py
) else (
  echo [OK] Updated local agent v1.6.0 is already responding.
)

echo [INFO] Waiting for the local agent...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$deadline=(Get-Date).AddSeconds(20); do { try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 2; if ($r.ok -and $r.version -eq '1.6.0') { exit 0 } } catch {}; Start-Sleep -Milliseconds 400 } while ((Get-Date) -lt $deadline); exit 1" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] The local agent did not respond on 127.0.0.1:8765.
  echo Check the separate "NEX DIVE Agent" window for its error message.
  goto failed
)
echo [OK] Local agent is ready.
echo.

echo [INFO] Opening NEX DIVE desktop...
%PYTHON_CMD% desktop.py
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" (
  echo.
  echo [ERROR] NEX DIVE desktop stopped with exit code %APP_EXIT%.
  echo Copy the error text above and send it for diagnosis.
) else (
  echo.
  echo NEX DIVE desktop was closed.
)
goto finish

:install_failed
echo.
echo [ERROR] Dependency installation failed.
echo Check your internet connection and the installation messages above.
goto failed

:failed
echo.
echo NEX DIVE could not start. This window will remain open.
:finish
echo.
pause
endlocal
