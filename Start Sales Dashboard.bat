@echo off
title Sales Dashboard (keep this window open while using the dashboard)
cd /d "%~dp0"
set PORT=8501
if not exist ".venv\Scripts\python.exe" (
  echo Setup has not been run yet. Double-click "Setup (run once).bat" first.
  pause
  exit /b 1
)
netstat -ano | findstr ":%PORT% " | findstr LISTENING >nul
if not errorlevel 1 (
  start "" http://localhost:%PORT%
  exit /b 0
)
echo Starting Sales Dashboard... the browser will open in a few seconds.
echo Close this window to stop the dashboard.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep 6; Start-Process 'http://localhost:%PORT%'"
".venv\Scripts\python.exe" -m streamlit run app.py --server.port %PORT% --server.address localhost --server.headless true
pause
