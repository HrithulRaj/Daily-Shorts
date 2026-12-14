@echo off
title AI Cowboy Studio
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Python is not installed.
  echo  1. Download it from https://www.python.org/downloads/
  echo  2. While installing, TICK the box "Add python.exe to PATH"
  echo  3. Then double-click this file again.
  echo.
  pause
  exit /b
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo  Installing ffmpeg (the free video tool^)...
  winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
  echo.
  echo  ffmpeg installed. CLOSE this window and double-click START-WINDOWS.bat again.
  echo  (If it failed: download ffmpeg from https://www.gyan.dev/ffmpeg/builds/ and add its bin folder to PATH^)
  pause
  exit /b
)

if not exist ".venv\Scripts\python.exe" (
  echo  First start: setting up, please wait 1-2 minutes...
  python -m venv .venv
)
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
".venv\Scripts\python.exe" app.py
pause
