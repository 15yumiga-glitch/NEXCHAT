@echo off
setlocal
cd /d "%~dp0"
py -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] <= (3,12) else 1)"
if errorlevel 1 (
  echo Live voice recognition requires Python 3.11 or 3.12.
  pause
  exit /b 1
)
echo Installing local Korean streaming speech recognition...
py -m pip install --user --upgrade pip
if errorlevel 1 (
  echo Could not update pip. Check your Python installation and try again.
  pause
  exit /b 1
)
py -m pip install --user -r requirements-voice.txt
if errorlevel 1 (
  echo Voice engine installation failed. Check your internet connection and try again.
  pause
  exit /b 1
)
py -c "from RealtimeSTT import AudioToTextRecorder"
if errorlevel 1 (
  echo Voice engine verification failed. Review the installation output above.
  pause
  exit /b 1
)
echo.
echo NEX DIVE local voice recognition is installed.
echo Start NEX DIVE and press the 음성 입력 button to enable the microphone.
pause
