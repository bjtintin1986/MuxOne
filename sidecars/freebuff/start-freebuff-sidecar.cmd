@echo off
cd /d "%~dp0"
if not exist freebuff-token.txt (
  node setup-freebuff-token.mjs
  if errorlevel 1 exit /b 1
)
set FREEBUFF_PORT=18081
set FREEBUFF_TOKEN_FILE=%~dp0freebuff-token.txt
node freebuff_sidecar.mjs
