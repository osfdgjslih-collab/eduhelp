import io
import requests
from PIL import Image

UA = {"User-Agent": "ShkilnyiAsystent/1.0 (student helper; contact: local)"}


def _download(url):
    r = requests.get(url, headers=UA, timeout=25)
    r.raise_for_status()
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    img.thumbnail((1400, 1400))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def _pexels(q, key):
    r = requests.get("https://api.pexels.com/v1/search", params={"query": q, "per_page": 1, "orientation": "landscape"},
                     headers={"Authorization": key, **UA}, timeout=20)
    return r.json()["photos"][0]["src"]["large"]


def _unsplash(q, key):
    r = requests.get("https://api.unsplash.com/search/photos",
                     params={"query": q, "per_page": 1, "orientation": "landscape", "client_id": key}, headers=UA, timeout=20)
    return r.json()["results"][0]["urls"]["regular"]


def _wikimedia(q, _key=None):
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=20, params={
        "action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": q, "gsrlimit": 6,
        "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": 1280, "format": "json"})
    pages = sorted(r.json()["query"]["pages"].values(), key=lambda p: p.get("index", 0))
    for p in pages:
        ii = p["imageinfo"][0]
        if ii.get("mime") in ("image/jpeg", "image/png"):
            return ii.get("thumburl") or ii["url"]
    raise LookupError("no image")


def find_image(query: str, cfg: dict):
    """Pexels -> Unsplash -> Wikimedia Commons (без ключа). Возвращает JPEG-байты или None."""
    chain = []
    if cfg.get("pexels_key"):
        chain.append((_pexels, cfg["pexels_key"]))
    if cfg.get("unsplash_key"):
        chain.append((_unsplash, cfg["unsplash_key"]))
    chain.append((_wikimedia, None))
    for fn, key in chain:
        try:
            return _download(fn(query, key))
        except Exception:
            continue
    return None
