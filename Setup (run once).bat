@echo off
title Sales Dashboard - Setup
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\setup.ps1"
if errorlevel 1 (
  echo.
  echo Setup did not finish. Read the message above, then run Setup again.
)
echo.
pause
