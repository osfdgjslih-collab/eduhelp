@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run run.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe app.py
echo.
echo Program stopped. If there is an error above, send a screenshot.
pause
