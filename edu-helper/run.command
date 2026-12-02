#!/usr/bin/env bash
# macOS: двічі клацніть цей файл (якщо не відкривається: ПКМ → Відкрити)
cd "$(dirname "$0")"
if [ ! -f .venv/.ready ]; then
  echo "Перший запуск: встановлюю компоненти..."
  python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && (pip install pywebview || true) && touch .venv/.ready || { echo "Помилка. Встановіть Python з python.org"; read; exit 1; }
fi
source .venv/bin/activate
python app.py
