@echo off
setlocal
cd /d "%~dp0"
title Install Hope
 echo.
echo ======================================
echo   HOPE - CLEAN INSTALL
 echo ======================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher 'py' was not found.
  echo Install Python 3.13 from https://www.python.org/downloads/windows/
  echo During setup, tick "Add python.exe to PATH".
  start https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv 2>nul
  if errorlevel 1 py -3 -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo Could not create the Python environment.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Package installation failed. Check your internet and try again.
  pause
  exit /b 1
)
echo.
echo Hope app dependencies installed successfully.
echo Next: run SETUP_OLLAMA.bat, then START_HOPE.bat.
pause
