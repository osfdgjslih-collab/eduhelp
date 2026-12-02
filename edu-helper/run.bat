@echo off
cd /d "%~dp0"

rem --- 1. find Python ---
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY ( where python >nul 2>nul && set PY=python )
if not defined PY goto :nopython

rem --- 2. first run: install (1-3 min, internet needed) ---
if exist ".venv\.ready" goto :launch
echo First run: installing components, please wait...
%PY% -m venv .venv
if errorlevel 1 goto :err
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul 2>nul
pip install -r requirements.txt
if errorlevel 1 goto :err
pip install pywebview >nul 2>nul
echo ok> .venv\.ready

:launch
start "" ".venv\Scripts\pythonw.exe" app.py
exit /b 0

:nopython
echo Python was not found.
echo Install it from https://www.python.org/downloads/
echo IMPORTANT: tick "Add python.exe to PATH" in the first installer window.
echo Then run run.bat again.
start https://www.python.org/downloads/
pause
exit /b 1

:err
echo.
echo INSTALL ERROR. Check your internet connection and try again.
echo If it keeps failing, delete the .venv folder and run run.bat again.
pause
exit /b 1
