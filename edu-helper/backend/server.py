import time
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import diary, generate, llm
from .config import OUT_DIR, RES, load_config, merge_incoming, public_config, save_config

app = FastAPI(title="Шкільний асистент")
STATE = {"last_ping": 0.0}


@app.get("/api/ping")
def ping():
    import time
    STATE["last_ping"] = time.time()
    return {"ok": True}



@app.get("/api/config")
def get_config():
    return public_config(load_config())


@app.post("/api/config")
def set_config(body: dict):
    cfg = merge_incoming(load_config(), body)
    save_config(cfg)
    return public_config(cfg)


@app.post("/api/diary/connect")
def diary_connect():
    try:
        url = diary.connect()
        return {"ok": True, "message": "Сесію збережено." + (f" Сторінка щоденника: {url}" if url else "")}
    except Exception as e:
        raise HTTPException(500, str(e))


class RefreshReq(BaseModel):
    tomorrow: bool = True
    debug: bool = False


@app.post("/api/diary/refresh")
def diary_refresh(req: RefreshReq):
    cfg = load_config()
    target = diary.next_school_day(cfg.get("skip_weekends", True)) if req.tomorrow else None
    try:
        items = diary.fetch(target, debug=req.debug)
    except diary.DiaryError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Помилка парсера: {e}")
    return {"items": items, "target": target.isoformat() if target else None,
            "message": None if items else "Завдань не знайдено. Натисніть «Діагностика» і перевірте selectors.json."}


@app.post("/api/generate")
def api_generate(subject: str = Form(...), task: str = Form(""), kind: str = Form("homework"), style: str = Form("minimal"),
                 force: bool = Form(False), pages: int = Form(4), slides: int = Form(8), with_docx: bool = Form(True),
                 attachments: str = Form(""), files: Optional[List[UploadFile]] = File(None)):
    cfg = load_config()
    if not cfg["first_name"]:
        raise HTTPException(400, "Спочатку заповніть профіль у «Налаштуваннях».")
    uploads = [(f.filename or "img.jpg", f.file.read()) for f in (files or []) if f.filename]
    imgs = generate.load_images(uploads, [a for a in attachments.split(",") if a])
    try:
        res = generate.run_task(cfg, subject, task.strip(), kind, style, imgs, force, max(1, min(pages, 20)), max(3, min(slides, 20)), with_docx)
    except (ValueError, llm.LLMError) as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Помилка генерації: {e}")
    if not res.get("cached"):
        time.sleep(float(cfg.get("delay_sec", 4)))  # пауза між запитами, щоб не впертись у безкоштовний ліміт
    return res


@app.get("/api/files/{path:path}")
def get_file(path: str):
    f = (OUT_DIR / path).resolve()
    if OUT_DIR.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, filename=f.name)


@app.post("/api/open")
def open_file(body: dict):
    """Відкрити файл (або його папку) у системі: надійніше за завантаження у вікні застосунку."""
    import os, subprocess, sys
    f = (OUT_DIR / body.get("path", "")).resolve()
    if OUT_DIR.resolve() not in f.parents or not f.exists():
        raise HTTPException(404)
    target = f.parent if body.get("folder") else f
    if sys.platform.startswith("win"):
        os.startfile(str(target))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])
    return {"ok": True}


app.mount("/", StaticFiles(directory=str(RES / "frontend"), html=True), name="ui")
