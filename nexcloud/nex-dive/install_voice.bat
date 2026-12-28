@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title NEX DIVE Voice Installer

echo.
echo ========================================
echo       NEX DIVE Voice Installer
echo ========================================
echo.

REM Direct PyAudio + faster-whisper uses the supported Python 3.11/3.12 range.
set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
  for %%V in (3.12 3.11) do (
    if not defined PYTHON_CMD (
      py -%%V -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>nul
      if not errorlevel 1 set "PYTHON_CMD=py -%%V"
    )
  )
)

REM Also support installations that expose only the python command.
if not defined PYTHON_CMD (
  where python >nul 2>nul
  if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
  )
)

if not defined PYTHON_CMD (
  echo [ERROR] Live voice recognition requires Python 3.11 or 3.12.
  echo Install one of those versions, then run this installer again.
  goto failed
)

echo [OK] Using:
%PYTHON_CMD% --version
echo.
echo Installing direct local Korean speech recognition...
%PYTHON_CMD% -m pip install --user --upgrade pip
if errorlevel 1 (
  echo [ERROR] Could not update pip. Check your Python installation and try again.
  goto failed
)
%PYTHON_CMD% -m pip install --user -r requirements-voice.txt
if errorlevel 1 (
  echo [ERROR] Voice engine installation failed. Check your internet connection.
  goto failed
)
%PYTHON_CMD% -c "import pyaudio, numpy, scipy; from faster_whisper import WhisperModel"
if errorlevel 1 (
  echo [ERROR] Voice engine verification failed. Review the installation output above.
  goto failed
)
echo.
echo [OK] NEX DIVE direct local voice recognition is installed.
echo Restart NEX DIVE. The microphone will start automatically; use the mic button to mute it.
goto finish

:failed
echo.
echo Voice installation could not be completed. This window will remain open.
:finish
echo.
pause
endlocal
