@echo off
rem Doppelklick unter Windows: oeffnet die Seite des Co-Trainers. Das Fenster offen lassen, solange du sie nutzt.
cd /d "%~dp0server"
set "TOOLS=%~dp0..\tools"
set "UV=uv"
if exist "%TOOLS%\uv\uv.exe" (
  set "UV=%TOOLS%\uv\uv.exe"
  set "UV_CACHE_DIR=%TOOLS%\uv-cache"
  set "UV_PYTHON_INSTALL_DIR=%TOOLS%\uv-python"
)
"%UV%" --version >nul 2>&1
if errorlevel 1 (
  echo Es fehlt noch das Programm uv: https://docs.astral.sh/uv/
  pause
  exit /b 1
)
"%UV%" run fm-cotrainer-page
if errorlevel 1 pause
