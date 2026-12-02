"""Парсер «Єдиної школи» на Playwright. Селектори лежать в selectors.json."""
import hashlib, json, re, threading, time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from .config import ATT_DIR, BROWSER_DATA, DEBUG_DIR, load_config, load_selectors, save_config

LOCK = threading.Lock()
COOKIES = BROWSER_DATA / "cookies_backup.json"
MONTHS = {"січня": 1, "лютого": 2, "березня": 3, "квітня": 4, "травня": 5, "червня": 6, "липня": 7, "серпня": 8,
          "вересня": 9, "жовтня": 10, "листопада": 11, "грудня": 12}


class DiaryError(Exception):
    pass


def next_school_day(skip_weekends=True) -> date:
    d = date.today() + timedelta(days=1)
    while skip_weekends and d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def parse_date(text: str, today=None):
    today = today or date.today()
    t = (text or "").lower()
    m = re.search(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?", t)
    if m:
        d, mo, y = int(m[1]), int(m[2]), m[3]
        y = int(y) + (2000 if y and len(y) == 2 else 0) if y else today.year
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    m = re.search(r"(\d{1,2})\s+([а-яіїєґ]+)", t)
    if m and m[2] in MONTHS:
        try:
            return date(today.year, MONTHS[m[2]], int(m[1]))
        except ValueError:
            return None
    return None


def _launch(p, headless):
    last = None
    for channel in ("msedge", "chrome", None):  # системный Edge/Chrome: не нужно качать браузер
        try:
            kw = dict(user_data_dir=str(BROWSER_DATA), headless=headless, viewport={"width": 1366, "height": 860})
            if channel:
                kw["channel"] = channel
            return p.chromium.launch_persistent_context(**kw)
        except Exception as e:
            last = e
    raise DiaryError(f"Не вдалося запустити браузер (потрібен Edge або Chrome): {last}")


def _save_cookies(ctx):
    try:
        COOKIES.write_text(json.dumps(ctx.cookies()), encoding="utf-8")
    except Exception:
        pass


def _restore_cookies(ctx):
    """Сессионные cookie Chromium теряет при закрытии: делаем их постоянными на 30 дней."""
    if not COOKIES.exists():
        return
    try:
        cookies = json.loads(COOKIES.read_text(encoding="utf-8"))
        for c in cookies:
            if (c.get("expires") or -1) <= 0:
                c["expires"] = time.time() + 30 * 86400
        ctx.add_cookies(cookies)
    except Exception:
        pass


def connect(timeout=900):
    """Відкриває вікно входу. Користувач логіниться сам, відкриває сторінку щоденника і закриває вікно."""
    from playwright.sync_api import sync_playwright
    sel = load_selectors()
    last_url = ""
    with LOCK, sync_playwright() as p:
        ctx = _launch(p, headless=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(sel["login_url"])
        t0 = time.time()
        try:
            while time.time() - t0 < timeout and ctx.pages:
                _save_cookies(ctx)
                try:
                    last_url = ctx.pages[-1].url or last_url
                except Exception:
                    pass
                time.sleep(2)
        except Exception:
            pass
        try:
            ctx.close()
        except Exception:
            pass
    if last_url.startswith("http") and urlparse(last_url).path.strip("/") and last_url != sel["login_url"]:
        cfg = load_config()
        cfg["learned_diary_url"] = last_url
        save_config(cfg)
    return last_url


_JS = """(s) => {
  const out = [];
  const blocks = s.day_block ? [...document.querySelectorAll(s.day_block)] : [document];
  const seen = new Set();
  for (const b of (blocks.length ? blocks : [document])) {
    const dEl = (s.day_date && b !== document) ? b.querySelector(s.day_date) : null;
    const dateText = dEl ? dEl.innerText.trim() : "";
    for (const r of b.querySelectorAll(s.lesson_row)) {
      if (seen.has(r)) continue; seen.add(r);
      const q = (x) => x ? r.querySelector(x) : null;
      const hw = q(s.homework_text); const text = hw ? hw.innerText.trim() : "";
      if (!text) continue;
      const subj = q(s.subject); const rd = q(s.row_date);
      const att = s.attachment ? [...r.querySelectorAll(s.attachment)].map(a => ({name: (a.innerText||"").trim() || a.href, url: a.href})) : [];
      out.push({subject: subj ? subj.innerText.trim() : "", date_text: rd ? rd.innerText.trim() : dateText, text, attachments: att});
    }
  }
  return out;
}"""


def _dump(page, tag="page"):
    DEBUG_DIR.mkdir(exist_ok=True)
    (DEBUG_DIR / f"{tag}.html").write_text(page.content(), encoding="utf-8")
    try:
        page.screenshot(path=str(DEBUG_DIR / f"{tag}.png"), full_page=True)
    except Exception:
        pass


def _grab_images(ctx, atts):
    names = []
    for a in atts:
        if not re.search(r"\.(jpe?g|png|webp)(\?|$)", a["url"], re.I):
            continue
        try:
            resp = ctx.request.get(a["url"], timeout=20000)
            if resp.ok:
                ext = re.search(r"\.(jpe?g|png|webp)", a["url"], re.I)[1].lower()
                name = hashlib.md5(a["url"].encode()).hexdigest()[:12] + "." + ext
                (ATT_DIR / name).write_bytes(resp.body())
                names.append(name)
        except Exception:
            pass
        if len(names) >= 3:
            break
    return names


def fetch(target: date = None, debug=False):
    """Повертає [{subject,date,text,attachments,images}]. Якщо задано target, лишає тільки цю дату."""
    from playwright.sync_api import sync_playwright
    cfg, sel = load_config(), load_selectors()
    url = sel.get("diary_url") or cfg.get("learned_diary_url")
    if not url:
        raise DiaryError("Спочатку натисніть «Підключити щоденник» і відкрийте сторінку з ДЗ перед закриттям вікна.")
    if sel.get("date_url_template") and target:
        url = sel["date_url_template"].replace("{date}", target.isoformat()).replace("{date_dmy}", target.strftime("%d.%m.%Y"))
    with LOCK, sync_playwright() as p:
        ctx = _launch(p, headless=bool(cfg.get("headless", True)) and not debug)
        try:
            _restore_cookies(ctx)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            if debug:
                _dump(page)
            if sel.get("login_form_selector") and page.query_selector(sel["login_form_selector"]):
                raise DiaryError("Сесія закінчилась: натисніть «Підключити щоденник» і увійдіть знову.")
            try:
                page.wait_for_selector(sel["lesson_row"], timeout=12000)
            except Exception:
                pass
            raw = page.evaluate(_JS, sel)
            for r in raw:
                r["images"] = _grab_images(ctx, r["attachments"])
        finally:
            ctx.close()
    items, templ = [], bool(sel.get("date_url_template"))
    for r in raw:
        d = parse_date(r["date_text"])
        if target and d and d != target and not templ:
            continue
        items.append({"subject": r["subject"] or "Предмет", "date": (d or target or date.today()).isoformat(),
                      "text": r["text"], "attachments": r["attachments"], "images": r["images"]})
    if debug:
        (DEBUG_DIR / "parsed.json").write_text(json.dumps({"raw_count": len(raw), "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return items
