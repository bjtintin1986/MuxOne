@echo off
cd /d "%~dp0"
if not exist token.key (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-teleagent-sidecar.ps1"
  if errorlevel 1 exit /b 1
)
set TA_PORT=8788
teleagent-shim.exe
