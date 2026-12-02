import json, shutil, sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))      # ресурсы внутри сборки
DATA = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent.parent  # данные пользователя

CONFIG_PATH = DATA / "config.json"
SELECTORS_PATH = DATA / "selectors.json"
BROWSER_DATA = DATA / "browser_data"
CACHE_DIR = DATA / "cache"
OUT_DIR = DATA / "output"
DEBUG_DIR = DATA / "debug"
ATT_DIR = DATA / "attachments"
for d in (BROWSER_DATA, CACHE_DIR, OUT_DIR, DEBUG_DIR, ATT_DIR):
    d.mkdir(parents=True, exist_ok=True)
if not SELECTORS_PATH.exists() and (RES / "selectors.json").exists():
    shutil.copy(RES / "selectors.json", SELECTORS_PATH)

DEFAULTS = {
    "first_name": "", "last_name": "", "klass": "", "lang": "uk",
    "provider": "gemini",
    "gemini_key": "", "gemini_model": "gemini-2.5-flash",
    "openrouter_key": "", "openrouter_model": "meta-llama/llama-3.3-70b-instruct:free",
    "openrouter_vision_model": "google/gemma-3-27b-it:free",
    "pexels_key": "", "unsplash_key": "",
    "default_style": "minimal", "delay_sec": 4, "headless": True,
    "skip_weekends": True, "learned_diary_url": "",
}
SECRET = ("gemini_key", "openrouter_key", "pexels_key", "unsplash_key")
MASK = "••••••••"


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save_config(cfg: dict):
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def public_config(cfg: dict) -> dict:
    out = dict(cfg)
    for k in SECRET:
        out[k] = MASK if cfg.get(k) else ""
    out["configured"] = is_configured(cfg)
    return out


def merge_incoming(old: dict, new: dict) -> dict:
    merged = dict(old)
    for k, v in new.items():
        if k not in DEFAULTS:
            continue
        if k in SECRET and v == MASK:
            continue
        merged[k] = v
    return merged


def is_configured(cfg: dict) -> bool:
    key = cfg.get("gemini_key") if cfg.get("provider") == "gemini" else cfg.get("openrouter_key")
    return bool(cfg.get("first_name") and cfg.get("last_name") and cfg.get("klass") and key)


def load_selectors() -> dict:
    return json.loads(SELECTORS_PATH.read_text(encoding="utf-8"))
