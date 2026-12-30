@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
".venv\Scripts\python.exe" -c "import fitz,fastapi,uvicorn" >nul 2>&1
if errorlevel 1 (
  call setup.bat
  if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" launch.py %*
if errorlevel 1 pause
