@echo off
title Sales Dashboard - Change Password
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\setup.ps1" -PasswordOnly
pause
