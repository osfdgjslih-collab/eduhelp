#!/usr/bin/env bash
# Збірка для macOS: ./build.sh  ->  dist/ShkilnyiAsystent.app
set -e
cd "$(dirname "$0")"
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --windowed --name ShkilnyiAsystent \
  --add-data "frontend:frontend" --add-data "selectors.json:." \
  --collect-all playwright --collect-all webview --collect-submodules uvicorn app.py
echo "Готово: dist/ShkilnyiAsystent.app"
