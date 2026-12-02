import mimetypes, re, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from . import cache, generators, images as imgsearch, llm, prompts
from .config import ATT_DIR, OUT_DIR

KINDS = ("homework", "referat", "presentation")


def _slug(s):
    return re.sub(r"[^\w\-]+", "_", s, flags=re.U).strip("_")[:40] or "work"


def _split_checklist(text):
    if prompts.DELIM in text:
        body, tail = text.split(prompts.DELIM, 1)
        items = [re.sub(r"^[-*•\d.)\s]+", "", l).strip() for l in tail.splitlines() if l.strip()]
        return body.strip(), [i for i in items if i]
    return text.strip(), []


def _outfile(subject, topic, ext, key):
    d = OUT_DIR / date.today().isoformat() / _slug(subject)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{_slug(topic)}_{key[:6]}.{ext}"
    return p, str(p.relative_to(OUT_DIR)).replace("\\", "/")


def _file_entry(path_rel, label):
    return {"name": label, "path": path_rel, "url": "/api/files/" + path_rel}


def load_images(uploads, attachment_names):
    imgs = []
    for fname, data in uploads:
        mime = mimetypes.guess_type(fname)[0] or "image/jpeg"
        imgs.append((mime, data))
    for n in attachment_names:
        f = ATT_DIR / n
        if f.exists() and f.parent == ATT_DIR:
            imgs.append((mimetypes.guess_type(n)[0] or "image/jpeg", f.read_bytes()))
    return imgs


def run_task(cfg, subject, task, kind, style="minimal", imgs=(), force=False, pages=4, slides_n=8, with_docx=True):
    if kind not in KINDS:
        raise ValueError("Невідомий тип роботи")
    if not task and not imgs:
        raise ValueError("Вкажіть тему/завдання або додайте фото.")
    key = cache.make_key(kind, subject, task, style, cfg["lang"], cfg["first_name"], cfg["last_name"], cfg["klass"],
                         pages, slides_n, with_docx, *[b for _, b in imgs])
    if not force:
        hit = cache.get(key)
        if hit:
            return dict(hit, cached=True)

    system = prompts.system_prompt(cfg, style)
    res = {"kind": kind, "subject": subject, "topic": task, "cached": False, "files": [], "checklist": []}

    if kind == "homework":
        text = llm.generate(cfg, system, prompts.homework_prompt(subject, task, bool(imgs)), imgs)
        res["text"], res["checklist"] = _split_checklist(text)

    elif kind == "referat":
        text = llm.generate(cfg, system, prompts.referat_prompt(subject, task, pages), imgs)
        body, res["checklist"] = _split_checklist(text)
        res["text"] = body
        path, rel = _outfile(subject, task, "docx", key)
        generators.make_referat_docx(path, cfg, subject, task, body, style)
        res["files"].append(_file_entry(rel, "Реферат .docx"))
        words = len(body.split())
        res["checklist"].append(f"Титульний лист: автор {cfg['first_name']} {cfg['last_name']}, клас {cfg['klass']}: підставлено автоматично.")
        res["checklist"].append(f"Обсяг: ≈{words} слів (запитували ≈{int(pages) * 300}). Перечитайте й додайте свої слова.")

    else:
        raw = llm.generate(cfg, system, prompts.presentation_prompt(subject, task, slides_n), imgs, json_mode=True)
        try:
            data = llm.extract_json(raw)
        except Exception:  # одна спроба відновити JSON
            fix = llm.generate(cfg, "Ти виправляєш JSON. Поверни лише валідний JSON.", "Виправ до валідного JSON:\n" + raw, json_mode=True)
            data = llm.extract_json(fix)
        slides = [s for s in data.get("slides", []) if isinstance(s, dict) and s.get("title")]
        if not slides:
            raise llm.LLMError("Модель не повернула слайди. Спробуйте ще раз.")
        for s in slides:
            s["bullets"] = [str(b) for b in (s.get("bullets") or [])][:6]
            s["speaker_notes"] = str(s.get("speaker_notes") or "")
        with ThreadPoolExecutor(4) as ex:
            pics = list(ex.map(lambda s: imgsearch.find_image(s.get("image_query") or s["title"], cfg) if s.get("image_query") or s["title"] else None, slides))
        path, rel = _outfile(subject, task, "pptx", key)
        generators.make_pptx(path, cfg, task, slides, pics, style)
        res["files"].append(_file_entry(rel, "Презентація .pptx"))
        if with_docx:
            p2, rel2 = _outfile(subject, task + "_тези", "docx", key)
            generators.make_theses_docx(p2, cfg, subject, task, slides, style)
            res["files"].append(_file_entry(rel2, "Тези й текст виступу .docx"))
        res["slides"] = [{"title": s["title"], "bullets": s["bullets"], "speaker_notes": s["speaker_notes"]} for s in slides]
        res["checklist"] = [str(c) for c in data.get("checklist", [])][:5]
        got = sum(1 for x in pics if x)
        res["checklist"].append(f"Слайдів: {len(slides)}; картинки знайдено для {got} з {len(slides)}. Без картинки лишився простий текстовий слайд.")
        res["checklist"].append(f"Титульний слайд: {cfg['first_name']} {cfg['last_name']}, {cfg['klass']}: підставлено автоматично.")
        res["text"] = ""

    if not res["checklist"]:
        res["checklist"] = ["Усі питання й вправи з умови виконані?", "Відповідь виділена окремо?", "Дані автора й класу вказані правильно?"]
    cache.put(key, res, subject)
    return res
