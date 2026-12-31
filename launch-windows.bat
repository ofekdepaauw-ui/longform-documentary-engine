@echo off
setlocal EnableExtensions
title Documentary Studio Launcher

where wsl.exe >nul 2>nul
if errorlevel 1 (
  echo WSL2 is not installed yet on this PC.
  echo Open PowerShell as Administrator and run: wsl --install -d Ubuntu-24.04
  echo Full guide: docs\LAPTOP_STUDIO.md
  pause
  exit /b 1
)

set "WIN_ROOT=%~dp0"
if "%WIN_ROOT:~-1%"=="\" set "WIN_ROOT=%WIN_ROOT:~0,-1%"
for /f "usebackq delims=" %%I in (`wsl.exe wslpath -u "%WIN_ROOT%"`) do set "WSL_ROOT=%%I"

if "%WSL_ROOT%"=="" (
  echo Could not locate this folder inside WSL2.
  pause
  exit /b 1
)

set "STUDIO_URL=http://127.0.0.1:8765"

powershell.exe -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 '%STUDIO_URL%/api/health'; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>nul
if errorlevel 1 (
  echo Starting Documentary Studio locally inside WSL2...
  start "Documentary Studio Server" /min wsl.exe bash -lc "cd '%WSL_ROOT%' && { [ -f ~/.studio_secrets ] && . ~/.studio_secrets || true; } && exec python3 -m studio --no-browser --port 8765"
  for /L %%N in (1,1,20) do (
    powershell.exe -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 '%STUDIO_URL%/api/health'; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>nul
    if not errorlevel 1 goto :open_app
    timeout /t 1 /nobreak >nul
  )
  echo Documentary Studio did not respond on %STUDIO_URL%. Check the minimized server window for details.
  pause
  exit /b 1
)

:open_app
where msedge.exe >nul 2>nul && (
  start "" msedge.exe --app=%STUDIO_URL%
  exit /b 0
)
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" (
  start "" "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" --app=%STUDIO_URL%
  exit /b 0
)
if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" (
  start "" "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" --app=%STUDIO_URL%
  exit /b 0
)
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" (
  start "" "%ProgramFiles%\Google\Chrome\Application\chrome.exe" --app=%STUDIO_URL%
  exit /b 0
)
start "" %STUDIO_URL%
exit /b 0
