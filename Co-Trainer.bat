@echo off
rem Doppelklick unter Windows: oeffnet den Co-Trainer. Dieses Fenster offen lassen, solange du ihn nutzt, es schliesst sich danach von selbst.
cd /d "%~dp0server"
set "TOOLS=%~dp0..\tools"
set "UV=uv"
if exist "%TOOLS%\uv\uv.exe" (
  set "UV=%TOOLS%\uv\uv.exe"
  set "UV_CACHE_DIR=%TOOLS%\uv-cache"
  set "UV_PYTHON_INSTALL_DIR=%TOOLS%\uv-python"
)
rem Gleich nach der Installation kennt der Doppelklick den Ordner von uv oft noch nicht.
if "%UV%"=="uv" if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
"%UV%" --version >nul 2>&1
if errorlevel 1 (
  echo Es fehlt noch das Programm uv. Doppelklicke zuerst auf Installieren.bat.
  pause
  exit /b 1
)
"%UV%" run fm-cotrainer-page
if errorlevel 1 pause
