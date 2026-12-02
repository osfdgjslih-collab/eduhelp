import hashlib, json
from datetime import date
from .config import CACHE_DIR, OUT_DIR


def make_key(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else str(p).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:24]


def get(key):
    f = CACHE_DIR / f"{key}.json"
    if not f.exists():
        return None
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return None
    for fl in data.get("files", []):  # если файл удалили, кэш считаем недействительным
        if not (OUT_DIR / fl["path"]).exists():
            return None
    return data


def put(key, data: dict, subject: str):
    data = dict(data, _date=date.today().isoformat(), _subject=subject)
    (CACHE_DIR / f"{key}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
