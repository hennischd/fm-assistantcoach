@echo off
rem Doppelklick unter Windows: richtet den Co-Trainer ein oder aktualisiert ihn. Die Arbeit macht scripts\install_windows.ps1.
rem Double-click on Windows: sets up or updates the co-trainer.
setlocal
set "SCRIPT=%~dp0scripts\install_windows.ps1"
rem Opened straight from the ZIP, Windows unpacks only this file. Then the script comes from GitHub.
if not exist "%SCRIPT%" (
  set "SCRIPT=%TEMP%\cotrainer_install_windows.ps1"
  curl.exe -fsSL -o "%TEMP%\cotrainer_install_windows.ps1" https://raw.githubusercontent.com/hennischd/fm-assistantcoach/HEAD/scripts/install_windows.ps1
  if errorlevel 1 (
    echo Keine Verbindung zu GitHub. / No connection to GitHub.
    pause
    exit /b 1
  )
)
rem One block, because an update replaces this file while it runs: cmd has already read the block to its end.
(
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %*
  if errorlevel 1 (
    pause
    exit /b 1
  )
  pause
  exit /b 0
)
