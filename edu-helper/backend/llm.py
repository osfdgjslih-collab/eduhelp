import base64, json, re, time
import requests


class LLMError(Exception):
    pass


def _post(url, **kw):
    r = None
    for i in range(4):
        r = requests.post(url, timeout=180, **kw)
        if r.status_code in (429, 500, 502, 503):
            time.sleep(3 * (i + 1) ** 2)  # бесплатные лимиты: ждём и пробуем снова
            continue
        break
    return r


def _gemini(cfg, system, prompt, images, json_mode):
    key = cfg.get("gemini_key")
    if not key:
        raise LLMError("Не вказано ключ Gemini (Налаштування).")
    parts = [{"text": prompt}]
    for mime, data in images:
        parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}})
    body = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.8},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['gemini_model']}:generateContent"
    r = _post(url, json=body, headers={"x-goog-api-key": key})
    if r.status_code != 200:
        raise LLMError(f"Gemini {r.status_code}: {r.text[:300]}")
    try:
        return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
    except Exception:
        raise LLMError("Gemini повернув порожню відповідь: " + r.text[:300])


def _openrouter(cfg, system, prompt, images, json_mode):
    key = cfg.get("openrouter_key")
    if not key:
        raise LLMError("Не вказано ключ OpenRouter (Налаштування).")
    model = cfg["openrouter_vision_model"] if images else cfg["openrouter_model"]
    content = [{"type": "text", "text": prompt}]
    for mime, data in images:
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}})
    body = {"model": model, "messages": [{"role": "system", "content": system},
                                          {"role": "user", "content": content if images else prompt}]}
    r = _post("https://openrouter.ai/api/v1/chat/completions", json=body,
              headers={"Authorization": f"Bearer {key}", "X-Title": "Shkilnyi Asystent"})
    if r.status_code != 200:
        raise LLMError(f"OpenRouter {r.status_code}: {r.text[:300]}")
    try:
        return r.json()["choices"][0]["message"]["content"]
    except Exception:
        raise LLMError("OpenRouter повернув порожню відповідь: " + r.text[:300])


def generate(cfg, system, prompt, images=(), json_mode=False) -> str:
    fn = _gemini if cfg.get("provider") == "gemini" else _openrouter
    return fn(cfg, system, prompt, list(images), json_mode)


def extract_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except Exception:
        a, b = text.find("{"), text.rfind("}")
        if a != -1 and b > a:
            return json.loads(text[a:b + 1])
        raise
