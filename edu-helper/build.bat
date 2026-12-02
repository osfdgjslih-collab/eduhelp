@echo off
cd /d "%~dp0"
echo === Build for Windows ===
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :err
pip install pywebview >nul 2>nul

pyinstaller --noconfirm --clean --onedir --windowed --name ShkilnyiAsystent ^
  --add-data "frontend;frontend" --add-data "selectors.json;." ^
  --collect-all playwright --collect-all webview --collect-submodules uvicorn ^
  app.py
if errorlevel 1 goto :err

echo.
echo DONE: dist\ShkilnyiAsystent\ShkilnyiAsystent.exe
echo To share: zip the whole folder dist\ShkilnyiAsystent
echo No browser download needed: Microsoft Edge or Chrome from the system is used.
pause
exit /b 0

:err
echo BUILD ERROR. Make sure Python 3.10+ is installed with "Add to PATH".
pause
exit /b 1
