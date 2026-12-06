@echo off
setlocal
cd /d "%~dp0"
title Hope - Local AI setup
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama is not installed.
  echo Please install Ollama for Windows from its official website:
  start https://ollama.com/download/windows
  echo After installation, close this window and run SETUP_OLLAMA.bat again.
  pause
  exit /b 1
)
curl -s http://127.0.0.1:11434/api/tags >nul 2>nul
if errorlevel 1 (
  start "Ollama" /B ollama serve
  timeout /t 8 /nobreak >nul
)
echo Downloading Hope's local chat model qwen2.5:3b.
echo This is a one-time download and may take a few minutes.
ollama pull qwen2.5:3b
if errorlevel 1 (
  echo Model download failed. Check internet, then rerun this file.
  pause
  exit /b 1
)
echo Model is ready. Run START_HOPE.bat.
pause
