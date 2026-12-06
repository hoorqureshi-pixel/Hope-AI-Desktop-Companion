@echo off
setlocal
cd /d "%~dp0"
title Hope - Local cloned voice setup
 echo.
echo ======================================
echo   HOPE - VOICE SETUP (OPTIONAL)
echo ======================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.13 first.
  pause
  exit /b 1
)
if not exist ".voice-env\Scripts\python.exe" (
  py -3.13 -m venv .voice-env 2>nul
  if errorlevel 1 py -3 -m venv .voice-env
)
if not exist ".voice-env\Scripts\python.exe" (
  echo Could not create the voice environment.
  pause
  exit /b 1
)
call .voice-env\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 (
  echo PyTorch install failed. Check internet and available disk space.
  pause
  exit /b 1
)
python -m pip install -r requirements-voice.txt
if errorlevel 1 (
  echo Voice packages failed to install.
  pause
  exit /b 1
)
echo.
echo Voice packages installed.
echo First voice use downloads the local Qwen voice model and Whisper recognizer.
echo This needs several GB of free disk space and may take a while.
echo Then open Hope and enable "Speak replies in Hope's voice".
pause
