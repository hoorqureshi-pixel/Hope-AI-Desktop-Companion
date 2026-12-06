@echo off
setlocal
cd /d "%~dp0"
title Hope
if not exist ".venv\Scripts\python.exe" (
  echo Hope has not been installed yet.
  echo Please double-click INSTALL_HOPE.bat first.
  pause
  exit /b 1
)
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama is missing. Run SETUP_OLLAMA.bat first.
  pause
  exit /b 1
)
rem Start Ollama only if its local API is not already responding.
curl -s http://127.0.0.1:11434/api/tags >nul 2>nul
if errorlevel 1 start "Ollama" /B ollama serve
set /a tries=0
:waitollama
curl -s http://127.0.0.1:11434/api/tags >nul 2>nul
if not errorlevel 1 goto launch
set /a tries+=1
if %tries% GEQ 20 (
  echo Ollama did not start. Open Ollama from the Start menu and try again.
  pause
  exit /b 1
)
timeout /t 1 /nobreak >nul
goto waitollama
:launch
.venv\Scripts\python.exe main.py
if errorlevel 1 (
  echo Hope closed with an error. Please send a screenshot of this window.
  pause
)
