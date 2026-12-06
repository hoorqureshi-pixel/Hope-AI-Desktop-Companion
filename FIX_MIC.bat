@echo off
setlocal
cd /d "%~dp0"
title Hope - Fix microphone
echo Installing microphone audio packages into Hope's main environment...
if not exist ".venv\Scripts\python.exe" (
  echo Hope's .venv was not found. Run INSTALL_HOPE.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install sounddevice soundfile
if errorlevel 1 (
  echo Install failed. Check internet and send a screenshot of this window.
  pause
  exit /b 1
)
echo.
echo Microphone packages installed. Close Hope completely and launch START_HOPE.bat again.
pause
